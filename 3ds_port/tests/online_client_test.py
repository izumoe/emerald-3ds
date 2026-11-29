"""Exercise the real threaded C client and its native Mbed TLS configuration.

Runs against the Python relay, with real sockets and certificate verification.
No ROM, save, emulator or 3DS SDK is required. Run from any working directory.
"""
from __future__ import annotations
import asyncio
import importlib.util
import pathlib
import ssl
import struct
import subprocess
import tempfile
import time
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
PORT = ROOT / '3ds_port'
SPEC = importlib.util.spec_from_file_location('emerald_test_relay', ROOT / 'tools/online_relay/relay.py')
import sys
relay_module = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = relay_module
SPEC.loader.exec_module(relay_module)


class Client:
    def __init__(self, process):
        self.process = process

    @classmethod
    async def start(cls, exe, port, ca='-', hostname='localhost', insecure=True, build=1, rules=0, host='127.0.0.1', activity=2):
        process = await asyncio.create_subprocess_exec(str(exe), host, str(port), hostname, str(ca),
            str(int(insecure)), str(build), str(rules), str(activity), stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        obj = cls(process)
        assert await asyncio.wait_for(process.stdout.readline(), 2) == b'READY\n'
        return obj

    async def cmd(self, command):
        self.process.stdin.write((command + '\n').encode())
        await self.process.stdin.drain()
        return (await asyncio.wait_for(self.process.stdout.readline(), 3)).decode().strip()

    async def wait(self, predicate, command='state', timeout=7):
        deadline = time.monotonic() + timeout
        result = ''
        while time.monotonic() < deadline:
            result = await self.cmd(command)
            if predicate(result):
                return result
            await asyncio.sleep(.01)
        raise AssertionError(f'timed out: {command}, last response {result}')

    async def state(self, value):
        return (await self.wait(lambda line: line.split()[1] == str(value))).split()

    async def close(self):
        if self.process.returncode is None:
            try:
                assert await self.cmd('quit') == 'BYE'
                assert await asyncio.wait_for(self.process.wait(), 3) == 0
            finally:
                if self.process.returncode is None:
                    self.process.kill()
                    await self.process.wait()


class OnlineClientTests(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='emerald-online-client-')
        cls.work = pathlib.Path(cls.temp.name)
        tls = PORT / 'third_party/mbedtls'
        lib = cls.work / 'mbedtls'
        subprocess.run(['make', '-s', '-f', str(tls / 'Makefile.emerald'), 'CC=cc', 'AR=ar',
                        'ARCH=', f'OUT={lib}', '-j4'], cwd=tls, check=True)
        cls.exe = cls.work / 'client'
        subprocess.run(['cc', '-std=c99', '-O2', '-Wall', '-Wextra', '-Werror', '-pthread',
            '-DMBEDTLS_CONFIG_FILE="emerald_config.h"', '-I' + str(PORT / 'include'),
            '-I' + str(tls), '-I' + str(tls / 'include'),
            str(PORT / 'tests/online_client_fixture.c'), str(PORT / 'src/3ds_online.c'),
            str(lib / 'libmbedtls.a'), '-o', str(cls.exe)], check=True)
        cls.cert, cls.key = cls.work / 'cert.pem', cls.work / 'key.pem'
        subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '1',
            '-keyout', str(cls.key), '-out', str(cls.cert), '-subj', '/CN=localhost',
            '-addext', 'subjectAltName=DNS:localhost', '-addext', 'basicConstraints=critical,CA:TRUE'],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        cls.der = cls.work / 'cert.der'
        subprocess.run(['openssl', 'x509', '-in', str(cls.cert), '-outform', 'der', '-out', str(cls.der)], check=True)
        cls.wrong_cert = cls.work / 'wrong.pem'
        subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '1',
            '-keyout', str(cls.work / 'wrong.key'), '-out', str(cls.wrong_cert), '-subj', '/CN=unrelated'],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    async def asyncSetUp(self):
        self.clients, self.extra_servers = [], []
        self.relay = relay_module.Relay()
        self.address = await self.relay.start('127.0.0.1', 0)

    async def asyncTearDown(self):
        for client in self.clients:
            await client.close()
        for server in self.extra_servers:
            server.close()
            await server.wait_closed()
        await self.relay.stop()

    async def client(self, **kwargs):
        c = await Client.start(self.exe, kwargs.pop('port', self.address[1]), **kwargs)
        self.clients.append(c)
        return c

    async def pair(self, **kwargs):
        a = await self.client(**kwargs)
        self.assertEqual(await a.cmd('create'), 'OK')
        state = await a.state(2)
        code = state[4]
        b = await self.client(**kwargs)
        self.assertEqual(await b.cmd('join ' + code), 'OK')
        await b.state(2)
        await a.wait(lambda s: s.startswith('PEERS 1'), 'peers')
        await b.wait(lambda s: s.startswith('PEERS 1'), 'peers')
        return a, b, code

    async def test_adverts_ordered_data_and_rejoin(self):
        a, b, code = await self.pair()
        await a.cmd('advert 73 255')
        await b.wait(lambda s: s.endswith(':1:255:1:73'), 'peers')
        for i in range(32):
            await a.cmd(f'send 2 {i} 160')
        for i in range(32):
            event = await b.wait(lambda s: s != 'EMPTY', 'event')
            self.assertEqual(event, f'EVENT 0 1 160 {i}')
        await b.cmd('leave')
        await b.state(4)
        event = await a.wait(lambda s: s != 'EMPTY', 'event')
        self.assertEqual(event, 'EVENT 1 2 0 0')
        await b.cmd('join ' + code)
        self.assertEqual((await b.state(2))[3], '3')
        await a.wait(lambda s: s.startswith('PEERS 1 3:'), 'peers')
        await a.cmd('send 3 99 1')
        self.assertEqual(await b.wait(lambda s: s != 'EMPTY', 'event'), 'EVENT 0 1 1 99')
        await a.cmd('leave')
        await a.state(4)
        state = await b.state(3)
        self.assertEqual(state[2], '6')
        await a.cmd('create')
        new_code = (await a.state(2))[4]
        self.assertNotEqual(new_code, code)
        await b.cmd('join ' + code)
        self.assertEqual((await b.state(3))[2], '9')

    async def test_build_rules_and_unsupported_activity(self):
        a = await self.client()
        await a.cmd('create')
        code = (await a.state(2))[4]
        for values, state, error in [({'build': 2}, 5, 8), ({'rules': 1}, 3, 10)]:
            b = await self.client(**values)
            await b.cmd('join ' + code)
            self.assertEqual((await b.state(state))[2], str(error))
        c = await self.client()
        self.assertEqual(await c.cmd('unsupported'), 'UNSUPPORTED 3 1')
        public = await self.client(host='8.8.8.8')
        self.assertEqual(await public.cmd('create'), 'CONFIG 1')
        unidentified = await self.client(build=0)
        self.assertEqual(await unidentified.cmd('create'), 'CONFIG 1')

    async def test_departure_during_queued_sends_preserves_room(self):
        a, b, code = await self.pair()
        await asyncio.gather(a.cmd('burst 2 64'), b.cmd('leave'))
        await b.state(4)
        await a.wait(lambda s: s == 'PEERS 0', 'peers')
        self.assertEqual((await a.state(2))[3], '1')
        # A game-thread send made before it consumes LEFT is benign too.
        self.assertEqual(await a.cmd('send 2 42 160'), 'OK')
        await asyncio.sleep(.05)
        self.assertEqual((await a.state(2))[3], '1')
        await b.cmd('join ' + code)
        await b.state(2)
        await a.wait(lambda s: s.startswith('PEERS 1 3:'), 'peers')
        await a.cmd('send 3 99 1')
        self.assertEqual(await b.wait(lambda s: s != 'EMPTY', 'event'), 'EVENT 0 1 1 99')

    async def test_verified_tls_data_pem_and_der(self):
        secure_relay = relay_module.Relay()
        addr = await secure_relay.start('127.0.0.1', 0,
            ssl_context=relay_module.tls_context(self.cert, self.key))
        try:
            a = await self.client(port=addr[1], insecure=False, ca=self.cert)
            await a.cmd('create')
            code = (await a.state(2))[4]
            b = await self.client(port=addr[1], insecure=False, ca=self.der)
            await b.cmd('join ' + code)
            await b.state(2)
            await a.wait(lambda s: s.startswith('PEERS 1'), 'peers')
            await a.cmd('send 2 201 160')
            self.assertEqual(await b.wait(lambda s: s != 'EMPTY', 'event'), 'EVENT 0 1 160 201')
            for ca, hostname in [(self.cert, 'wrong.invalid'), (self.wrong_cert, 'localhost')]:
                bad = await self.client(port=addr[1], insecure=False, ca=ca, hostname=hostname)
                await bad.cmd('create')
                self.assertEqual((await bad.state(3))[2], '3')
        finally:
            await secure_relay.stop()

    async def fake_server(self, handler):
        server = await asyncio.start_server(handler, '127.0.0.1', 0)
        self.extra_servers.append(server)
        return server.sockets[0].getsockname()[1]

    async def test_quit_interrupts_stalled_tls_handshake(self):
        closed = asyncio.Event()
        async def stall(reader, writer):
            try:
                await reader.read()
            finally:
                writer.close()
                await writer.wait_closed()
                closed.set()
        port = await self.fake_server(stall)
        c = await self.client(port=port, insecure=False, ca=self.cert)
        await c.cmd('create')
        await asyncio.sleep(.1)
        start = time.monotonic()
        await c.close()
        self.assertLess(time.monotonic() - start, 1.0)
        await asyncio.wait_for(closed.wait(), 1)

    async def test_malformed_frames_and_event_overflow_fail_closed(self):
        async def malicious(reader, writer, payload):
            try:
                await relay_module.read_frame(reader)
                welcome = relay_module.frame(relay_module.WELCOME, struct.pack('!HH8s', 1, 1, b'ABCDEFGH'))
                # Deliberately split a frame header and coalesce later frames.
                writer.write(welcome[:1]); await writer.drain(); await asyncio.sleep(.01)
                writer.write(welcome[1:] + payload); await writer.drain()
                await reader.read()
            finally:
                writer.close()
                await writer.wait_closed()
        for payload, error in [(b'\x01\x01', '5'), (b'\x00\x00', '5'),
            (relay_module.frame(relay_module.PING, b'x'), '5'),
            (relay_module.frame(relay_module.PEER_JOIN, b'\x00\x02') +
             relay_module.frame(relay_module.DATA, b'\x00\x02x') * 129, '7')]:
            async def handler(reader, writer, payload=payload):
                await malicious(reader, writer, payload)
            c = await self.client(port=await self.fake_server(handler))
            await c.cmd('create')
            self.assertEqual((await c.state(3))[2], error)

    async def test_partial_frame_has_a_deadline(self):
        async def partial(reader, writer):
            try:
                await relay_module.read_frame(reader)
                writer.write(relay_module.frame(relay_module.WELCOME,
                    struct.pack('!HH8s', 1, 1, b'ABCDEFGH')) + b'\x00')
                await writer.drain()
                await reader.read()
            finally:
                writer.close()
                await writer.wait_closed()
        c = await self.client(port=await self.fake_server(partial))
        await c.cmd('create')
        self.assertEqual((await c.state(3))[2], '4')

    @staticmethod
    def snapshot(seq=1, x=256, y=256, visible=1, mapnum=1, elevation=0,
                 facing=1, avatar=0, motion=0, reserved=0):
        return struct.pack('!IBBBBiiBBBB', seq, 0, mapnum, elevation, facing,
                           x, y, avatar, motion, visible, reserved)

    @staticmethod
    def presence_values(line):
        parts = line.split()
        if parts[0] != 'PRESENCES':
            raise AssertionError(line)
        values = {}
        now = int(parts[2])
        for part in parts[3:]:
            peer, data, received = part.split(':')
            values[int(peer)] = (bytes.fromhex(data), int(received))
        assert len(values) == int(parts[1])
        return now, values

    async def test_overworld_four_clients_tls_latest_and_interest_reentry(self):
        relay = relay_module.Relay()
        addr = await relay.start('127.0.0.1', 0,
            ssl_context=relay_module.tls_context(self.cert, self.key))
        try:
            clients = []
            code = None
            for i in range(4):
                c = await self.client(port=addr[1], insecure=False, ca=self.cert, activity=7)
                clients.append(c)
                self.assertEqual(await c.cmd('create' if code is None else 'join ' + code), 'OK')
                state = await c.state(2)
                code = state[4]
                self.assertEqual(await c.cmd('presence ' + self.snapshot(x=(i + 1) * 256).hex()), 'PRESENCE 1')
            for c in clients:
                line = await c.wait(lambda s: len(self.presence_values(s)[1]) == 3, 'presences')
                now, values = self.presence_values(line)
                for data, received in values.values():
                    self.assertLess((now - received) & 0xffffffff, 2000)
                    self.assertEqual(struct.unpack('!IBBBBiiBBBB', data)[0], 1)
                self.assertEqual(await c.cmd('event'), 'EMPTY')
                self.assertEqual(await c.cmd('peers'), 'PEERS 0')
            a, b, c, d = clients
            # A thousand captures must collapse to current state, not consume
            # the reliable RFU event/outgoing queues or replay old positions.
            self.assertEqual(await a.cmd('presenceburst 100 1000'), 'OK')
            await b.wait(lambda s: 1 in self.presence_values(s)[1]
                and struct.unpack('!I', self.presence_values(s)[1][1][0][:4])[0] == 1099, 'presences')
            self.assertEqual(await b.cmd('event'), 'EMPTY')
            self.assertEqual(await a.cmd('presence ' + self.snapshot(seq=1098).hex()), 'PRESENCE 0')
            for invalid in [self.snapshot(seq=1100, elevation=16), self.snapshot(seq=1100, facing=0),
                self.snapshot(seq=1100, avatar=2), self.snapshot(seq=1100, motion=5),
                self.snapshot(seq=1100, visible=2), self.snapshot(seq=1100, reserved=1),
                self.snapshot(seq=1100, x=16776961), self.snapshot(seq=1100, y=-16776961)]:
                self.assertEqual(await a.cmd('presence ' + invalid.hex()), 'PRESENCE 0')
            # RFU methods cannot leak party/link payloads through presence.
            await a.cmd('advert 77 255')
            await a.cmd('send 2 44 160')
            self.assertEqual((await a.state(2))[2], '0')
            await a.cmd('presence ' + self.snapshot(seq=1100, mapnum=2).hex())
            await a.wait(lambda s: not self.presence_values(s)[1], 'presences')
            await b.wait(lambda s: 1 not in self.presence_values(s)[1], 'presences')
            await a.cmd('presence ' + self.snapshot(seq=1101).hex())
            # Same remote IDs re-enter interest, with their cached sequence 1;
            # they must not be mistaken for stale disconnected-room identities.
            await a.wait(lambda s: set(self.presence_values(s)[1]) == {2, 3, 4}, 'presences')
            await b.wait(lambda s: 1 in self.presence_values(s)[1], 'presences')
            mismatch = await self.client(port=addr[1], insecure=False, ca=self.cert, activity=2)
            await mismatch.cmd('join ' + code)
            self.assertEqual((await mismatch.state(3))[2], '9')
            await d.cmd('leave')
            self.assertEqual(self.presence_values(await d.cmd('presences'))[1], {})
            await d.state(4)
            await a.wait(lambda s: 4 not in self.presence_values(s)[1], 'presences')
            # A shared world stays populated when its original creator exits.
            await a.cmd('leave')
            await a.state(4)
            await b.wait(lambda s: set(self.presence_values(s)[1]) == {3}, 'presences')
            self.assertEqual((await c.state(2))[2], '0')
            e = await self.client(port=addr[1], insecure=False, ca=self.cert, activity=7)
            await e.cmd('join ' + code)
            self.assertEqual((await e.state(2))[3], '5')
            await e.cmd('presence ' + self.snapshot().hex())
            await b.wait(lambda s: set(self.presence_values(s)[1]) == {3, 5}, 'presences')
            await e.wait(lambda s: set(self.presence_values(s)[1]) == {2, 3}, 'presences')
        finally:
            await relay.stop()

    async def test_overworld_sequence_wrap_and_invalid_batches(self):
        async def snapshots_server(reader, writer):
            try:
                await relay_module.read_frame(reader)
                out = relay_module.frame(relay_module.WELCOME, struct.pack('!HH8s', 1, 1, b'ABCDEFGH'))
                for peer in range(2, 42):
                    out += relay_module.frame(relay_module.PEER_JOIN, struct.pack('!H', peer))
                # Forty dedicated presence slots, with bounded batches of 11.
                for start in range(2, 42, 11):
                    peers = list(range(start, min(start + 11, 42)))
                    payload = bytes([len(peers)]) + b''.join(struct.pack('!H', peer)
                        + self.snapshot(seq=0xfffffffe if peer == 2 else peer) for peer in peers)
                    out += relay_module.frame(relay_module.PRESENCE_BATCH, payload)
                # Server snapshots can cross u32 wrap. Old or duplicate states
                # must not replace a newer latch or refresh its receipt time.
                for seq in (0xffffffff, 0, 0xfffffffe, 0, 1):
                    out += relay_module.frame(relay_module.PRESENCE_BATCH,
                        b'\x01\x00\x02' + self.snapshot(seq=seq))
                writer.write(out); await writer.drain()
                await reader.read()
            finally:
                writer.close(); await writer.wait_closed()
        c = await self.client(port=await self.fake_server(snapshots_server), activity=7)
        await c.cmd('create')
        line = await c.wait(lambda s: len(self.presence_values(s)[1]) == 40, 'presences')
        self.assertEqual(set(self.presence_values(line)[1]), set(range(2, 42)))
        await c.wait(lambda s: struct.unpack('!I', self.presence_values(s)[1][2][0][:4])[0] == 1, 'presences')
        await c.close()

        async def malformed(reader, writer, payload):
            try:
                await relay_module.read_frame(reader)
                prefix = relay_module.frame(relay_module.WELCOME, struct.pack('!HH8s', 1, 1, b'ABCDEFGH'))
                prefix += relay_module.frame(relay_module.PEER_JOIN, b'\x00\x02')
                writer.write(prefix + payload); await writer.drain(); await reader.read()
            finally:
                writer.close(); await writer.wait_closed()
        good = b'\x00\x02' + self.snapshot()
        invalid = b'\x00\x02' + self.snapshot(seq=2, facing=0)
        for payload in [relay_module.frame(relay_module.PRESENCE_BATCH, b'\x00'),
            relay_module.frame(relay_module.PRESENCE_BATCH, b'\x02' + good),
            relay_module.frame(relay_module.PRESENCE_BATCH, b'\x02' + good + good),
            relay_module.frame(relay_module.PRESENCE_BATCH, b'\x01' + invalid),
            relay_module.frame(relay_module.PRESENCE_BATCH, b'\x01\x00\x03' + self.snapshot()),
            relay_module.frame(relay_module.PRESENCE, good)]:
            async def handler(reader, writer, payload=payload):
                await malformed(reader, writer, payload)
            bad = await self.client(port=await self.fake_server(handler), activity=7)
            await bad.cmd('create')
            self.assertEqual((await bad.state(3))[2], '5')
            self.assertEqual(self.presence_values(await bad.cmd('presences'))[1], {})


if __name__ == '__main__':
    unittest.main()
