#!/usr/bin/env python3
"""Loopback-only TLS presence load experiment; not a shipping service.

Examples: --clients 100 --duration 10; --clients 1000 --duration 15;
--clients 5000 --duration 20 --workers 4. All TLS certificates are verified;
bots publish changing presence at 10 Hz by default (5 Hz baseline optional) and
enforce the 40-peer interest bound. Server
and bots use separate processes. Admission limits are raised for this single
loopback source; protocol, view, queue, frame and message limits remain intact.
"""
from __future__ import annotations
import argparse, asyncio, collections, importlib.util, json, math, multiprocessing as mp
import os, pathlib, resource, ssl, statistics, struct, subprocess, sys, tempfile, time, traceback
import hashlib, select

ROOT = pathlib.Path(__file__).resolve().parents[2]
RELAY = ROOT / 'tools/online_relay/relay.py'
RING = 64
SAMPLES = 100000
FRAME_MAX = 256
VIEW_MAX = 40


def go_server_process(pipe, cert, key, count, binary):
    """Bridge the Go relay's local stdin admin protocol to the same load API."""
    process = None
    binary_sha = hashlib.sha256(pathlib.Path(binary).read_bytes()).hexdigest()
    source_digest = hashlib.sha256()
    for file in sorted((ROOT / 'tools/online_relay_go').glob('*.go')):
        if not file.name.endswith('_test.go'):
            source_digest.update(file.name.encode()); source_digest.update(file.read_bytes())
    with tempfile.TemporaryFile(mode='w+t') as errors:
        try:
            command = [binary, '--host', '127.0.0.1', '--port', '0',
                '--cert', cert, '--key', key, '--control-stdin',
                '--max-connections', str(max(5000, count)),
                '--world-capacity', str(max(5000, count)),
                '--max-connections-per-ip', str(count + 8),
                '--attempts-per-minute', str(count + 64)]
            process = subprocess.Popen(command, stdin=subprocess.PIPE,
                stdout=subprocess.PIPE, stderr=errors, text=True, bufsize=1)
            def response(timeout=30):
                if not select.select([process.stdout], [], [], timeout)[0]:
                    raise TimeoutError('Go control response timed out')
                line = process.stdout.readline()
                if not line:
                    errors.seek(0)
                    raise RuntimeError('Go relay exited: ' + errors.read()[-4000:])
                value = json.loads(line)
                if value.get('type') == 'server_stats':
                    value['backend_binary_sha256'] = binary_sha
                    value['relay_sha256'] = source_digest.hexdigest()
                return value
            ready = response()
            if ready.get('type') != 'listening':
                raise RuntimeError(f'Go relay did not announce listening: {ready}')
            pipe.send(ready)
            while True:
                command = pipe.recv()
                process.stdin.write(json.dumps({'command': command}) + '\n')
                process.stdin.flush()
                pipe.send(response())
                if command == 'stop':
                    process.wait(timeout=30)
                    break
        except BaseException:
            pipe.send({'type': 'fatal', 'trace': traceback.format_exc()})
            raise
        finally:
            if process is not None and process.poll() is None:
                process.kill(); process.wait(timeout=5)


def go_worker_process(pipe, port, cert, count, stopping, binary, layout, publish_hz):
    """One separately measured Go bot process; no Python parsing hot path."""
    process = None
    binary_sha = hashlib.sha256(pathlib.Path(binary).read_bytes()).hexdigest()
    source_sha = hashlib.sha256((ROOT/'tools/online_relay_go/cmd/load/main.go').read_bytes()).hexdigest()
    with tempfile.TemporaryFile(mode='w+t') as errors:
        try:
            process = subprocess.Popen([binary, '--address', f'127.0.0.1:{port}',
                '--ca', cert, '--server-name', 'localhost', '--clients', str(count),
                '--layout', layout, '--groups', '16', '--publish-hz',str(publish_hz),'--control-stdin'],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=errors,
                text=True, bufsize=1)
            def response(timeout=30):
                if not select.select([process.stdout], [], [], timeout)[0]:
                    raise TimeoutError('Go generator control response timed out')
                line = process.stdout.readline()
                if not line:
                    errors.seek(0)
                    raise RuntimeError('Go generator exited: ' + errors.read()[-4000:])
                result=json.loads(line)
                result['generator_binary_sha256']=binary_sha
                result['generator_source_sha256']=source_sha
                return result
            def command(value):
                process.stdin.write(json.dumps({'command': value}) + '\n')
                process.stdin.flush()
                return response()
            ready = response(180)
            if ready.get('type') != 'connected':
                raise RuntimeError(f'Go generator did not connect: {ready}')
            pipe.send(ready)
            while not stopping.is_set():
                if pipe.poll(.01):
                    value = pipe.recv()
                    pipe.send(command(value))
            pipe.send(command('stop'))
            process.wait(timeout=10)
        except BaseException:
            pipe.send({'type': 'fatal', 'trace': traceback.format_exc()})
            raise
        finally:
            if process is not None and process.poll() is None:
                process.kill(); process.wait(timeout=5)


def module():
    spec = importlib.util.spec_from_file_location('emerald_load_relay', RELAY)
    m = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = m
    spec.loader.exec_module(m)
    return m


def q(values, p):
    if not values:
        return None
    data = sorted(values)
    return data[min(len(data)-1, max(0, math.ceil(len(data)*p)-1))]


def quantiles(values, factor=1):
    return {name: None if (v := q(values, p)) is None else round(v*factor, 3)
            for name,p in [('p50',.5),('p95',.95),('max',1)]}


def rss():
    try:
        for line in pathlib.Path('/proc/self/status').read_text().splitlines():
            if line.startswith('VmRSS:'):
                return int(line.split()[1])
    except OSError:
        pass
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss


def server_process(pipe, cert, key, count, profile_path=None, event_loop="stdlib"):
    try:
        if event_loop=="uvloop":
            import uvloop
            uvloop.run(server_main(pipe, cert, key, count, profile_path))
        else:
            asyncio.run(server_main(pipe, cert, key, count, profile_path))
    except BaseException:
        pipe.send({'type':'fatal','trace':traceback.format_exc()})
        raise


async def server_main(pipe, cert, key, count, profile_path):
    m = module()
    import cProfile, hashlib
    relay_sha=hashlib.sha256(RELAY.read_bytes()).hexdigest()
    profiler=cProfile.Profile() if profile_path else None
    # This is a load-test admission profile for one loopback IP. Do not change
    # the relay's normal per-IP defaults, bounded queues, views or frame limits.
    limits = m.Limits(max_connections=max(5000,count), world_capacity=max(5000,count),
        max_connections_per_ip=count+8, attempts_per_minute=count+64)
    relay = m.Relay(limits)
    context = m.tls_context(cert,key)
    context.maximum_version = ssl.TLSVersion.TLSv1_2
    address = await relay.start('127.0.0.1',0,ssl_context=context)
    durations, starts, lags = [],[],[]
    counters = {'max_queue_frames':0,'max_pending_presence':0,'max_interest':0,
                'max_peers':0,'max_rss_kib':rss(),'max_queue_bytes_per_peer_sampled':0,'max_total_queue_bytes_sampled':0}
    original = relay.update_interest
    def measured(*args,**kwargs):
        started = time.monotonic()
        starts.append(started)
        try:
            return original(*args,**kwargs)
        finally:
            durations.append(time.monotonic()-started)
    relay.update_interest = measured
    async def lag_sampler():
        while True:
            target = time.monotonic()+.02
            await asyncio.sleep(.02)
            lags.append(max(0,time.monotonic()-target))
    async def sample_state():
        while True:
            peers = list(relay.peers)
            counters['max_peers'] = max(counters['max_peers'],len(peers))
            counters['max_rss_kib'] = max(counters['max_rss_kib'],rss())
            total_queue_bytes=0
            for peer in peers:
                queued_bytes=0
                for item in peer.out._queue:
                    queued_bytes+=len(item) if isinstance(item,bytes) else len(item)*22+math.ceil(len(item)/11)*4
                total_queue_bytes+=queued_bytes
                counters['max_queue_bytes_per_peer_sampled']=max(counters['max_queue_bytes_per_peer_sampled'],queued_bytes)
                counters['max_queue_frames'] = max(counters['max_queue_frames'],peer.out.qsize())
                counters['max_pending_presence'] = max(counters['max_pending_presence'],len(peer.pending_presence))
                counters['max_interest'] = max(counters['max_interest'],len(peer.interest))
            counters['max_total_queue_bytes_sampled']=max(counters['max_total_queue_bytes_sampled'],total_queue_bytes)
            await asyncio.sleep(.1)
    tasks = [asyncio.create_task(lag_sampler()),asyncio.create_task(sample_state())]
    start = time.monotonic()
    cpu_start = time.process_time()
    candidate_start = relay.interest_candidate_checks
    def report():
        intervals = [b-a for a,b in zip(starts,starts[1:])]
        return dict(counters, type='server_stats', pid=os.getpid(), relay_sha256=relay_sha, peers=len(relay.peers),
            rooms=len(relay.rooms), elapsed=round(time.monotonic()-start,3),
            rss_kib=rss(), peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, cpu_seconds=round(time.process_time()-cpu_start,3),
            interest_cpu_ms=quantiles(durations,1000), loop_lag_ms=quantiles(lags,1000),
            interest_tick_interval_ms=quantiles(intervals,1000),
            observed_interest_hz=None if not intervals else round(1/statistics.mean(intervals),3),
            interest_candidate_checks=relay.interest_candidate_checks-candidate_start,
            limits={'max_connections':limits.max_connections,'world_capacity':limits.world_capacity,
                'max_connections_per_ip':limits.max_connections_per_ip,
                'attempts_per_minute':limits.attempts_per_minute,'queue_frames':limits.queue_frames,
                'messages_per_second':limits.messages_per_second,'message_burst':limits.message_burst,
                'interest_hz':limits.interest_hz,'membership_hz':limits.membership_hz})
    pipe.send({'type':'listening','port':address[1],'pid':os.getpid()})
    try:
        while True:
            if pipe.poll():
                command = pipe.recv()
                if command == 'reset':
                    durations.clear();starts.clear();lags.clear()
                    for k in counters: counters[k]=0
                    counters['max_rss_kib']=rss()
                    start=time.monotonic();cpu_start=time.process_time();candidate_start=relay.interest_candidate_checks
                    if profiler: profiler.enable()
                    pipe.send({'type':'reset'})
                elif command == 'stats': pipe.send(report())
                elif command == 'stop':
                    pipe.send(report());break
            await asyncio.sleep(.01)
    finally:
        if profiler:
            profiler.disable();profiler.dump_stats(profile_path)
        for task in tasks: task.cancel()
        await asyncio.gather(*tasks,return_exceptions=True)
        await relay.stop()


def worker_process(pipe, port, cert, number, count, offset, world_count, code,
                   publish, stopping, seq_slots, when_slots, layout, concurrency, publish_hz):
    try:
        asyncio.run(worker_main(pipe,port,cert,number,count,offset,world_count,code,
            publish,stopping,seq_slots,when_slots,layout,concurrency,publish_hz))
    except BaseException:
        pipe.send({'type':'fatal','worker':number,'trace':traceback.format_exc()})
        raise


async def worker_main(pipe,port,cert,number,count,offset,world_count,code,
                      publish,stopping,seq_slots,when_slots,layout,concurrency,publish_hz):
    m=module()
    tls=ssl.create_default_context(cafile=cert)
    tls.minimum_version=tls.maximum_version=ssl.TLSVersion.TLSv1_2
    ages=collections.deque(maxlen=SAMPLES)
    intervals=collections.deque(maxlen=SAMPLES)
    lags=[]
    stats=collections.Counter()
    errors=[]
    bots=[]
    ending=False
    def error(message):
        stats['failures']+=1
        if len(errors)<20: errors.append(message)
    async def read_frame(reader):
        size,=struct.unpack('!H',await reader.readexactly(2))
        if not 1<=size<=FRAME_MAX: raise AssertionError(f'frame length {size}')
        body=await reader.readexactly(size)
        return body[0],body[1:]
    class Bot:
        def __init__(self,index,reader,writer,peer):
            self.index,self.reader,self.writer,self.id=index,reader,writer,peer
            self.seq=0;self.members=set();self.sequences={};self.last_times={}
            self.updates=0;self.reader_task=None
        async def read(self):
            try:
                while True:
                    kind,data=await read_frame(self.reader)
                    now=time.monotonic()
                    if kind==m.PEER_JOIN:
                        if len(data)!=2: raise AssertionError('JOIN length')
                        peer,=struct.unpack('!H',data)
                        if peer==self.id or not peer or peer in self.members: raise AssertionError('invalid duplicate/self JOIN')
                        self.members.add(peer)
                        if len(self.members)>VIEW_MAX: raise AssertionError('interest above40')
                        stats['max_membership']=max(stats['max_membership'],len(self.members))
                        stats['joins']+=1
                    elif kind==m.PEER_LEFT:
                        if len(data)!=2: raise AssertionError('LEFT length')
                        peer,=struct.unpack('!H',data)
                        if peer not in self.members: raise AssertionError('LEFT not in membership')
                        self.members.remove(peer);self.sequences.pop(peer,None);self.last_times.pop(peer,None)
                        stats['leaves']+=1
                    elif kind==m.PRESENCE_BATCH:
                        if not data or not 1<=data[0]<=11 or len(data)!=1+22*data[0]: raise AssertionError('BATCH shape')
                        stats['batches']+=1;seen=set()
                        sample=(stats['batches']%8)==0
                        for i in range(data[0]):
                            peer,seq=struct.unpack_from('!HI',data,1+22*i)
                            if peer not in self.members or peer in seen: raise AssertionError('BATCH nonmember/duplicate')
                            seen.add(peer)
                            previous=self.sequences.get(peer)
                            if previous is not None and not 0<(seq-previous)&0xffffffff<0x80000000:
                                raise AssertionError('stale/duplicate snapshot')
                            self.sequences[peer]=seq
                            if (self.id*31+peer)%128==0:
                                previous_time=self.last_times.get(peer)
                                if previous_time is not None: intervals.append(now-previous_time)
                                self.last_times[peer]=now
                            if sample and i==0:
                                slot=peer*RING+(seq%RING)
                                if peer<=world_count and seq_slots[slot]==seq:
                                    sent=when_slots[slot]
                                    if seq_slots[slot]==seq and sent<=now:
                                        ages.append(now-sent);stats['age_samples']+=1
                                    else: stats['age_missing']+=1
                                else: stats['age_missing']+=1
                        if len(self.sequences)>VIEW_MAX: raise AssertionError('snapshot latches above40')
                        stats['updates']+=data[0];self.updates+=data[0]
                    elif kind==m.PING:
                        if data: raise AssertionError('PING payload')
                        self.writer.write(m.frame(m.PONG));await self.writer.drain()
                    elif kind==m.PONG:
                        if data: raise AssertionError('PONG payload')
                    elif kind==m.ERROR: raise AssertionError(f'relay ERROR {data.hex()}')
                    else: raise AssertionError(f'unexpected type {kind}')
            except (asyncio.IncompleteReadError,ConnectionError,OSError,AssertionError) as exc:
                if not ending and not stopping.is_set(): error(f'peer{self.id}: {exc}')
        def send_presence(self,tick):
            self.seq=(self.seq+1)&0xffffffff
            if layout=='dense':
                x=8*256+((self.index*73+tick*26)%(8*256))
                y=8*256+((self.index*127+tick*11)%(8*256));mapnum=1
            elif layout=='spread':
                x=(self.index%100)*8*256+(tick*26)%256
                y=(self.index//100)*8*256+(tick*11)%256;mapnum=1
            else:
                x=8*256+((self.index*73+tick*26)%(8*256))
                y=8*256+((self.index*127+tick*11)%(8*256));mapnum=1+(self.index%100)
            payload=struct.pack('!IBBBBiiBBBB',self.seq,0,mapnum,0,1+tick%4,x,y,self.index%2,1,1,0)
            slot=self.id*RING+(self.seq%RING)
            seq_slots[slot]=0;when_slots[slot]=time.monotonic();seq_slots[slot]=self.seq
            self.writer.write(m.frame(m.PRESENCE,payload))
            stats['published']+=1
    semaphore=asyncio.Semaphore(concurrency)
    async def connect(index,join_code):
        async with semaphore:
            reader,writer=await asyncio.wait_for(asyncio.open_connection('127.0.0.1',port,
                ssl=tls,server_hostname='localhost',ssl_handshake_timeout=15,limit=FRAME_MAX*2),20)
            if writer.get_extra_info('ssl_object').version()!='TLSv1.2': raise AssertionError('TLS version')
            payload=bytes([1,0 if join_code is None else 1,7,VIEW_MAX])+bytes([1])*32+struct.pack('!I',0)+(bytes(8) if join_code is None else join_code.encode())
            writer.write(m.frame(m.HELLO,payload));await writer.drain()
            kind,data=await asyncio.wait_for(read_frame(reader),10)
            if kind!=m.WELCOME or len(data)!=12: raise AssertionError(f'join failed {kind}:{data.hex()}')
            peer,host,room=struct.unpack('!HH8s',data)
            if not 1<=peer<=world_count or host!=1: raise AssertionError('unexpected peer allocation')
            bot=Bot(index,reader,writer,peer);bots.append(bot)
            bot.reader_task=asyncio.create_task(bot.read())
            return room.decode()
    if code is None:
        code=await connect(offset,None)
        pipe.send({'type':'room','code':code})
        indices=range(offset+1,offset+count)
    else: indices=range(offset,offset+count)
    await asyncio.gather(*(connect(index,code) for index in indices))
    pipe.send({'type':'connected','worker':number,'clients':len(bots),'rss_kib':rss()})
    start=time.monotonic();last_stats_time=start;last_cpu=time.process_time()
    async def publisher():
        while not publish.is_set() and not stopping.is_set(): await asyncio.sleep(.01)
        target=time.monotonic();tick=0
        while not stopping.is_set():
            tick+=1
            for index,bot in enumerate(bots):
                bot.send_presence(tick)
                if index%64==63: await asyncio.sleep(0)
            await asyncio.gather(*(bot.writer.drain() for bot in bots))
            target+=1/publish_hz
            now=time.monotonic()
            if target<now-1/publish_hz: target=now
            await asyncio.sleep(max(0,target-now))
    async def lag_sampler():
        while True:
            target=time.monotonic()+.02;await asyncio.sleep(.02)
            lags.append(max(0,time.monotonic()-target))
    publishing=asyncio.create_task(publisher());lag_task=asyncio.create_task(lag_sampler())
    def report():
        return {'type':'worker_stats','worker':number,'clients':len(bots),'elapsed':time.monotonic()-last_stats_time,
            'rss_kib':rss(),'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'cpu_seconds':time.process_time()-last_cpu,'stats':dict(stats),'errors':list(errors),'age_ms':quantiles(ages,1000),
            'state_interval_ms':quantiles(intervals,1000),'loop_lag_ms':quantiles(lags,1000),
            'age_samples_raw':list(ages),'state_intervals_raw':list(intervals)}
    try:
        while not stopping.is_set():
            if publishing.done():
                exc=publishing.exception()
                if exc: error(f'publisher: {exc}');break
            if pipe.poll():
                command=pipe.recv()
                if command=='reset':
                    previous_failures=stats['failures'];stats.clear();stats['failures']=previous_failures
                    stats['max_membership']=max((len(bot.members) for bot in bots),default=0)
                    ages.clear();intervals.clear();lags.clear()
                    last_stats_time=time.monotonic();last_cpu=time.process_time()
                    for bot in bots: bot.updates=0;bot.last_times.clear()
                    pipe.send({'type':'reset'})
                elif command=='stats': pipe.send(report())
            await asyncio.sleep(.01)
    finally:
        ending=True
        publishing.cancel();lag_task.cancel()
        await asyncio.gather(publishing,lag_task,return_exceptions=True)
        result=report();result['type']='finished';pipe.send(result)
        for bot in bots: bot.writer.close()
        await asyncio.gather(*(bot.writer.wait_closed() for bot in bots),return_exceptions=True)
        for bot in bots: bot.reader_task.cancel()
        await asyncio.gather(*(bot.reader_task for bot in bots),return_exceptions=True)


def receive(pipe,timeout=30):
    if not pipe.poll(timeout): raise TimeoutError('child did not answer')
    result=pipe.recv()
    if result.get('type')=='fatal': raise RuntimeError(result['trace'])
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--clients',type=int,default=100)
    parser.add_argument('--duration',type=float,default=10)
    parser.add_argument('--warmup',type=float,default=3)
    parser.add_argument('--layout',choices=['dense','spread','maps'],default='dense')
    parser.add_argument('--workers',type=int,default=0)
    parser.add_argument('--connect-concurrency',type=int,default=8)
    parser.add_argument('--publish-hz',type=float,default=10,help='Changing snapshots per client per second; native default 10, baseline 5')
    parser.add_argument('--output',type=pathlib.Path)
    parser.add_argument('--backend',choices=['python','go'],default='python')
    parser.add_argument('--go-binary',type=pathlib.Path,default=ROOT/'tools/online_relay_go/online-relay')
    parser.add_argument('--generator',choices=['python','go'],default='python')
    parser.add_argument('--go-load-binary',type=pathlib.Path,default=ROOT/'tools/online_relay_go/online-load')
    parser.add_argument('--event-loop',choices=['stdlib','uvloop'],default='stdlib',help='Python server event loop only; Python bot workers retain stdlib')
    parser.add_argument('--profile-server',type=pathlib.Path,help='Diagnostic cProfile output; materially slows the server, not a performance validation')
    args=parser.parse_args()
    if not math.isfinite(args.publish_hz) or not 5<=args.publish_hz<=20: parser.error('publish-hz must be 5..20')
    if args.backend=='go' and (not args.go_binary.is_file() or not os.access(args.go_binary,os.X_OK)):
        parser.error('--go-binary must name a compiled executable')
    if args.backend=='go' and args.profile_server:
        parser.error('--profile-server is only available for the Python reference')
    if args.generator=='go' and (not args.go_load_binary.is_file() or not os.access(args.go_load_binary,os.X_OK)):
        parser.error('--go-load-binary must name a compiled executable')
    if not 2<=args.clients<=5000 or not 1<=args.duration<=120: parser.error('clients2..5000,duration1..120')
    workers=args.workers or (1 if args.generator=='go' or args.clients<=100 else 4)
    if args.generator=='go' and workers!=1: parser.error('Go generator uses one separately measured process')
    if not 1<=workers<=16 or workers>args.clients: parser.error('invalid worker count')
    # One FD per client in each process; server needs all client FDs.
    soft,hard=resource.getrlimit(resource.RLIMIT_NOFILE)
    required=args.clients+256
    if soft<required: resource.setrlimit(resource.RLIMIT_NOFILE,(min(required,hard),hard))
    ctx=mp.get_context('spawn')
    publish,stopping=ctx.Event(),ctx.Event()
    seq_slots=ctx.RawArray('I',(args.clients+1)*RING)
    when_slots=ctx.RawArray('d',(args.clients+1)*RING)
    processes=[];worker_pipes=[];server=None;server_pipe=None
    report={'requested_clients':args.clients,'layout':args.layout,'workers':workers,
        'requested_duration_seconds':args.duration,'warmup_seconds':args.warmup,
        'cadence_target_hz':5,'cadence_minimum_pass_hz':4.5,'minimum_publish_pass_hz':args.publish_hz*.9,'dense_expected_view':min(args.clients-1,VIEW_MAX),
        'age_calculation':'receive monotonic time minus exact source-id/sequence capture/send timestamp, checked twice against bounded64-slot ring; ages reported in milliseconds',
        'backend':args.backend,'generator':args.generator,'publish_target_hz':args.publish_hz,'server_event_loop':args.event_loop if args.backend=='python' else 'Go goroutines','bot_event_loop':'stdlib' if args.generator=='python' else 'Go goroutines','view_limit':VIEW_MAX,'tls':'TLSv1.2 certificate and localhost hostname verified',
        'measurement':'real loopback sockets; server and bot workers in separate processes; bounded per-source/seq send-time mapping',
        'relay_source':str(RELAY if args.backend=='python' else ROOT/'tools/online_relay_go'),'notes':['Loopback/IP admission budgets raised explicitly for load; queue/frame/message bounds remain enabled.',
            'Snapshot age samples retain at most 100000 observations per worker; samples are distributed over incoming batches.',
            ('Server queue/pending maxima are sampled every 100 ms; the hard 256-frame queue and 40-peer limits remain active.' if args.backend=='python' else
             'Go server queue/pending/view maxima are atomic high-water counters; hard 256-control-frame and 40-presence bounds remain active.'),
            ('Python loop_lag_ms measures a 20 ms event-loop timer.' if args.backend=='python' else
             'Go loop_lag_ms measures scheduled state-ticker lateness, not Python event-loop lag; CPU seconds span all Go threads.')]}
    if args.generator=='go':
        report['notes'].append(f'One Go bot process; 16 persistent publisher groups at {args.publish_hz:g} Hz, phases evenly spread across {1000/args.publish_hz:g} ms; one receiver per connection; full membership/sequence/field validation; atomic 64-slot send-time ring per source.')
    try:
        with tempfile.TemporaryDirectory(prefix='emerald-presence-scale-') as tmp:
            tmp=pathlib.Path(tmp);cert,key=tmp/'cert.pem',tmp/'key.pem'
            subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1',
                '-keyout',str(key),'-out',str(cert),'-subj','/CN=localhost','-addext','subjectAltName=DNS:localhost',
                '-addext','basicConstraints=critical,CA:TRUE'],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            server_pipe,child=ctx.Pipe()
            if args.backend=='go':
                server=ctx.Process(target=go_server_process,args=(child,str(cert),str(key),args.clients,str(args.go_binary)))
            else:
                server=ctx.Process(target=server_process,args=(child,str(cert),str(key),args.clients,str(args.profile_server) if args.profile_server else None,args.event_loop))
            server.start()
            listening=receive(server_pipe);port=listening['port']
            counts=[args.clients//workers+(i<args.clients%workers) for i in range(workers)]
            offset=0;code=None;connected=0;connection_start=time.monotonic()
            for number,count in enumerate(counts):
                pipe,child=ctx.Pipe();worker_pipes.append(pipe)
                if args.generator=='go':
                    process=ctx.Process(target=go_worker_process,args=(child,port,str(cert),count,stopping,str(args.go_load_binary),args.layout,args.publish_hz))
                else:
                    process=ctx.Process(target=worker_process,args=(child,port,str(cert),number,count,offset,
                        args.clients,code,publish,stopping,seq_slots,when_slots,args.layout,args.connect_concurrency,args.publish_hz))
                processes.append(process);process.start();offset+=count
                if number==0 and args.generator=='python':
                    room=receive(pipe);assert room['type']=='room';code=room['code']
            for pipe in worker_pipes:
                result=receive(pipe,180)
                if result['type']!='connected': raise AssertionError(result)
                connected+=result['clients']
            report['connected_clients']=connected;report['connection_seconds']=round(time.monotonic()-connection_start,3)
            print(json.dumps({'stage':'connected','clients':connected,'seconds':report['connection_seconds']}),flush=True)
            publish.set();time.sleep(args.warmup)
            for pipe in worker_pipes: pipe.send('reset')
            for pipe in worker_pipes: assert receive(pipe)['type']=='reset'
            server_pipe.send('reset');assert receive(server_pipe)['type']=='reset'
            start=time.monotonic();samples=[]
            while time.monotonic()-start<args.duration:
                time.sleep(min(1,max(0,args.duration-(time.monotonic()-start))))
                server_pipe.send('stats');sample=receive(server_pipe,20);samples.append(sample)
                print(json.dumps({'stage':'steady','elapsed':round(time.monotonic()-start,2),'server_peers':sample['peers'],
                    'interest_cpu_ms':sample['interest_cpu_ms'],'loop_lag_ms':sample['loop_lag_ms'],
                    'queue_max':sample['max_queue_frames'],'interest_max':sample['max_interest']}),flush=True)
            server_pipe.send('stats');report['server']=receive(server_pipe,20)
            for pipe in worker_pipes: pipe.send('stats')
            results=[receive(pipe,30) for pipe in worker_pipes]
            stopping.set()
            ages=[];intervals=[];totals=collections.Counter();errors=[]
            report['bot_workers']=[]
            for result in results:
                ages.extend(result.pop('age_samples_raw'));intervals.extend(result.pop('state_intervals_raw'))
                errors.extend(result['errors']);totals.update({k:v for k,v in result['stats'].items() if not k.startswith('max_')})
                report['bot_workers'].append(result)
            elapsed=time.monotonic()-start
            report['steady_seconds']=round(elapsed,3)
            report['client_totals']=dict(totals);report['snapshot_age_ms']=quantiles(ages,1000)
            report['state_interval_ms']=quantiles(intervals,1000)
            report['published_hz_per_client']=round(sum(r['stats'].get('published',0)/r['elapsed'] for r in results)/args.clients,3)
            report['rate_calculation']='sum(per-worker published/per-worker elapsed)/requested clients'
            report['sampled_state_hz']=None if not intervals else round(1/statistics.mean(intervals),3)
            report['errors']=errors
            report['connectivity_safety_passed']=connected==args.clients and report['server']['peers']==args.clients and not totals['failures'] \
                and report['server']['max_interest']<=VIEW_MAX and report['server']['max_pending_presence']<=VIEW_MAX \
                and all(r['stats'].get('max_membership',0)<=VIEW_MAX for r in results) and bool(ages) and not totals['age_missing']
            # Target cadence is reported independently from safety/connectivity;
            # a safe run with slow cadence is not a5Hz performance success.
            report['cadence_target_met']=report['published_hz_per_client']>=args.publish_hz*.9 and (report['server']['observed_interest_hz'] or 0)>=4.5 and (report['sampled_state_hz'] or 0)>=4.5
            report['passed']=report['connectivity_safety_passed'] and report['cadence_target_met']
            report['profiled_run']=bool(args.profile_server)
            if args.profile_server: report['notes'].append('Profiling enabled: cadence and CPU values are diagnostic only.')
            if args.output:
                args.output.parent.mkdir(parents=True,exist_ok=True)
                args.output.write_text(json.dumps(report,indent=2)+'\n')
            print(json.dumps({k:v for k,v in report.items() if k!='bot_workers'},indent=2),flush=True)
            for pipe in worker_pipes:
                # Each worker sends one final pre-close report after stop.
                receive(pipe,30)
            for process in processes: process.join(30)
            server_pipe.send('stop');receive(server_pipe,30);server.join(30)
            return 0 if report['passed'] and report['cadence_target_met'] else 1
    finally:
        stopping.set()
        for process in processes+([server] if server else []):
            if process.is_alive(): process.terminate();process.join(5)


if __name__=='__main__':
    raise SystemExit(main())
