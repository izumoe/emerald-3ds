"""Real threaded C/Mbed TLS profiles, persisted restart and remote appearance.

Build the Go relay and set EMERALD_GO_RELAY to its executable before running.
Temporary TLS keys/profile directories are removed on exit; no ROM is needed.
"""
from pathlib import Path
import asyncio
import importlib.util
import json
import os
import subprocess
import ssl
import struct
import sys
import unittest

ROOT=Path(__file__).resolve().parents[2]
def module(name,path):
    spec=importlib.util.spec_from_file_location(name,path);obj=importlib.util.module_from_spec(spec);sys.modules[name]=obj;spec.loader.exec_module(obj);return obj
support=module('cosmetics_native_support',ROOT/'3ds_port/tests/online_client_test.py')
wire=module('cosmetics_go_support',ROOT/'tools/online_relay_go/test_wire.py')

class CosmeticClient(support.Client):
    @classmethod
    async def start(cls,exe,port,cert,root,hostname='localhost',insecure=False):
        process=await asyncio.create_subprocess_exec(str(exe),'127.0.0.1',str(port),hostname,str(cert),str(root),str(int(insecure)),
            stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.PIPE)
        obj=cls(process);assert await asyncio.wait_for(process.stdout.readline(),3)==b'READY\n';return obj
    async def profile(self,status=2,palette=None):
        return (await self.wait(lambda s:s.startswith('STATE ') and int(s.split()[1])==status
            and (palette is None or int(s.split()[2])==palette),timeout=8)).split()

@unittest.skipUnless(wire.BINARY.is_file(),'Build Go relay and set EMERALD_GO_RELAY to run verified TLS profile integration')
class CosmeticsClientTests(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        support.OnlineClientTests.setUpClass.__func__(cls)
        tls=ROOT/'3ds_port/third_party/mbedtls';cls.cosmetic_exe=cls.work/'cosmetics-client'
        subprocess.run(['cc','-std=c99','-O2','-Wall','-Wextra','-Werror','-pthread',
            '-DMBEDTLS_CONFIG_FILE="emerald_config.h"','-I'+str(ROOT/'3ds_port/include'),'-I'+str(tls),'-I'+str(tls/'include'),
            str(ROOT/'3ds_port/tests/cosmetics_client_fixture.c'),str(ROOT/'3ds_port/src/3ds_online.c'),
            str(ROOT/'3ds_port/src/3ds_cosmetics.c'),str(ROOT/'3ds_port/src/3ds_online_config.c'),
            str(cls.work/'mbedtls/libmbedtls.a'),'-o',str(cls.cosmetic_exe)],check=True)
    @classmethod
    def tearDownClass(cls):support.OnlineClientTests.tearDownClass.__func__(cls)
    async def asyncSetUp(self):
        self.clients=[];self.extra_servers=[];self.store=self.work/self._testMethodName;self.store.mkdir()
        self.server=wire.GoRelay(profiles_dir=self.store/'server')
        self.address=await self.server.start(ssl_context=(self.cert,self.key))
    async def asyncTearDown(self):
        for client in self.clients:await client.close()
        for server in self.extra_servers:server.close();await server.wait_closed()
        await self.server.stop()
    async def client(self,name,insecure=False):
        root=self.store/name;root.mkdir(exist_ok=True)
        (root/'online.ini').write_text(f'server=127.0.0.1\nport={self.address[1]}\nserver_name=localhost\nca_file={self.cert}\ninsecure_loopback={int(insecure)}\n')
        c=await CosmeticClient.start(self.cosmetic_exe,self.address[1],self.cert,root,insecure=insecure);self.clients.append(c);return c
    async def fake(self,handler,insecure=False):
        await self.server.stop()
        context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);context.load_cert_chain(self.cert,self.key)
        context.minimum_version=context.maximum_version=ssl.TLSVersion.TLSv1_2
        server=await asyncio.start_server(handler,'127.0.0.1',0,ssl=None if insecure else context)
        self.extra_servers.append(server);self.address=server.sockets[0].getsockname()[:2]
    async def test_disabled_caps_never_send_auth(self):
        captured=[]
        async def handler(reader,writer):
            try:
                kind,data=await wire.r.read_frame(reader);self.assertEqual((kind,data[0],data[2]),(1,2,7))
                writer.write(wire.r.frame(2,struct.pack('!HH8s',1,1,b'ABCD2345'))+wire.r.frame(13,b'\1\0'))
                await writer.drain()
                while True:
                    kind,data=await wire.r.read_frame(reader);captured.append(kind)
                    if kind==8:writer.write(wire.r.frame(9));await writer.drain()
            except (asyncio.IncompleteReadError,ConnectionError):pass
            finally:writer.close()
        await self.fake(handler);c=await self.client('disabled');await c.cmd('create');await c.profile(status=4)
        self.assertEqual(await c.cmd('equip 1'),'EQUIP 0 0');await c.close();self.assertNotIn(14,captured)
    async def test_plaintext_cannot_send_credentials_even_if_caps_claim_enabled(self):
        captured=[]
        async def handler(reader,writer):
            try:
                await wire.r.read_frame(reader)
                writer.write(wire.r.frame(2,struct.pack('!HH8s',1,1,b'ABCD2345'))+wire.r.frame(13,b'\1\1'));await writer.drain()
                while True:
                    kind,data=await wire.r.read_frame(reader);captured.append(kind)
                    if kind==8:writer.write(wire.r.frame(9));await writer.drain()
            except (asyncio.IncompleteReadError,ConnectionError):pass
            finally:writer.close()
        await self.fake(handler,insecure=True);c=await self.client('plain',insecure=True);await c.cmd('create')
        await c.wait(lambda s:s.startswith('STATE ') and s.split()[5]=='2' and s.split()[6]=='1')
        self.assertEqual(await c.cmd('authprobe'),'AUTH 0');self.assertFalse((self.store/'plain/profiles').exists())
        await c.close();self.assertNotIn(14,captured)
    async def test_zero_revision_state_is_not_cached(self):
        async def handler(reader,writer):
            try:
                await wire.r.read_frame(reader)
                writer.write(wire.r.frame(2,struct.pack('!HH8s',1,1,b'ABCD2345'))+wire.r.frame(13,b'\1\1'));await writer.drain()
                kind,data=await wire.r.read_frame(reader);self.assertEqual((kind,len(data),data[:2]),(14,50,b'\1\0'))
                writer.write(wire.r.frame(15,struct.pack('!BBIIIBI',1,0,0,0,15,0,0)));await writer.drain();await reader.read()
            except (asyncio.IncompleteReadError,ConnectionError):pass
            finally:writer.close()
        await self.fake(handler);c=await self.client('revision');await c.cmd('create');await c.profile(status=5)
        self.assertEqual(await c.cmd('equip 1'),'EQUIP 0 0')
    async def test_unknown_catalog_falls_back_and_unknown_source_is_rejected(self):
        invalid=asyncio.Event()
        async def handler(reader,writer):
            try:
                await wire.r.read_frame(reader)
                out=wire.r.frame(2,struct.pack('!HH8s',1,1,b'ABCD2345'))+wire.r.frame(13,b'\1\0')
                out+=wire.r.frame(3,b'\0\2')+wire.r.frame(17,b'\1\0\2\x63\xff')
                out+=wire.r.frame(12,b'\1\0\2'+support.OnlineClientTests.snapshot())
                writer.write(out);await writer.drain();await invalid.wait()
                writer.write(wire.r.frame(17,b'\1\0\3\1\2'));await writer.drain();await reader.read()
            except (asyncio.IncompleteReadError,ConnectionError):pass
            finally:writer.close()
        await self.fake(handler);c=await self.client('appearance');await c.cmd('create')
        await c.wait(lambda s:s=='PEERS 1 2:0','peers');invalid.set()
        await c.wait(lambda s:s.startswith('STATE ') and s.split()[5]=='3')
    async def test_profile_restart_pending_replay_and_remote_palette(self):
        a=await self.client('a');self.assertEqual(await a.cmd('create'),'OK');state=await a.profile();code=state[7]
        self.assertEqual(state[3],'15');b=await self.client('b');await b.cmd('join '+code);await b.profile()
        await a.cmd('presence 1');await b.cmd('presence 1')
        await b.wait(lambda s:s=='PEERS 1 1:0','peers',timeout=5)
        self.assertEqual(await a.cmd('equip 2'),'EQUIP 1 0');await a.profile(palette=2)
        await b.wait(lambda s:s=='PEERS 1 1:2','peers',timeout=5)
        await a.close();a=await self.client('a');await a.profile(status=0,palette=2)
        self.assertEqual(await a.cmd('preview 3'),'DISPLAY 3');self.assertEqual(await a.cmd('clear'),'DISPLAY 2')
        await a.cmd('create');await a.profile(palette=2)
        # The request is flushed by Equip but not transmitted until another
        # main-thread frame. Kill at this boundary, then resume its exact ID.
        self.assertEqual(await a.cmd('equip 3'),'EQUIP 1 2');a.process.kill();await a.process.wait()
        a=await self.client('a');await a.profile(status=0,palette=2);await a.cmd('create');await a.profile(palette=3)
        records=[json.loads(p.read_text()) for p in (self.store/'server').glob('*.json')]
        changed=[r for r in records if r.get('equipped')==3];self.assertEqual(len(changed),1)
        self.assertEqual(changed[0]['revision'],3);self.assertEqual(changed[0]['last_request'],2)
        # Restore an older SD cache: AUTH must raise the next local counter
        # from the server's durable last_request before allowing another equip.
        root=self.store/'a';old=[p.read_bytes() for p in sorted((root/'profiles').iterdir())]
        await a.close();old_port=self.address[1];await b.close();await self.server.stop()
        self.server=wire.GoRelay(profiles_dir=self.store/'server');self.address=await self.server.start(port=old_port,ssl_context=(self.cert,self.key))
        a=await self.client('a');await a.profile(status=0,palette=3);await a.cmd('create');await a.profile(palette=3)
        self.assertEqual(await a.cmd('equip 1'),'EQUIP 1 3');await a.profile(palette=1);await a.close()
        for path,data in zip(sorted((root/'profiles').iterdir()),old):path.write_bytes(data)
        a=await self.client('a');await a.cmd('create');await a.profile(palette=1)
        self.assertEqual(await a.cmd('equip 2'),'EQUIP 1 1');await a.profile(palette=2)
        records=[json.loads(p.read_text()) for p in (self.store/'server').glob('*.json')]
        changed=[r for r in records if r.get('equipped')==2];self.assertEqual(changed[0]['last_request'],4)

if __name__=='__main__':unittest.main()
