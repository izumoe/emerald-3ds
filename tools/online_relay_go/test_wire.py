"""External verified-TLS and native C client tests for the Go relay.

Build the relay first, then run:
  EMERALD_GO_RELAY=/path/to/online-relay python3 tools/online_relay_go/test_wire.py

Uses loopback sockets and temporary certificates. No ROM or emulator required.
The Python relay supplies only shared wire encoding helpers, never the server.
"""
from __future__ import annotations

import asyncio
import importlib.util
import json
import os
from pathlib import Path
import ssl
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
BINARY = Path(os.environ.get('EMERALD_GO_RELAY', Path(__file__).parent / 'online-relay'))


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


r = load_module('emerald_go_wire_reference', ROOT / 'tools/online_relay/relay.py')
native = load_module('emerald_go_native_fixture', ROOT / '3ds_port/tests/online_client_test.py')


class GoRelay:
    """Small process adapter; stdin commands exist only on the local process."""

    def __init__(self, **limits):
        self.limits = limits
        self.process = None
        self.stderr = None

    async def start(self, host='127.0.0.1', port=0, ssl_context=None):
        if not BINARY.is_file():
            raise RuntimeError(f'Build the Go relay and set EMERALD_GO_RELAY: {BINARY}')
        args = [str(BINARY), '--host', host, '--port', str(port), '--control-stdin',
                '--max-connections-per-ip', str(self.limits.get('max_connections_per_ip', 128)),
                '--attempts-per-minute', str(self.limits.get('attempts_per_minute', 1000))]
        if ssl_context is None:
            args.append('--insecure-loopback')
        else:
            cert, key = ssl_context
            args += ['--cert', str(cert), '--key', str(key)]
        for key, value in self.limits.items():
            if key not in ('max_connections_per_ip', 'attempts_per_minute'):
                args += ['--' + key.replace('_', '-'), str(value)]
        self.stderr = tempfile.TemporaryFile()
        self.process = await asyncio.create_subprocess_exec(*args,
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            stderr=self.stderr)
        ready = await self.response()
        if ready.get('type') != 'listening':
            raise AssertionError(ready)
        self.address = (host, ready['port'])
        return self.address

    async def response(self):
        line = await asyncio.wait_for(self.process.stdout.readline(), 10)
        if not line:
            self.stderr.seek(0)
            raise RuntimeError('Go relay exited: ' + self.stderr.read().decode(errors='replace')[-4000:])
        return json.loads(line)

    async def command(self, command):
        self.process.stdin.write((json.dumps({'command': command}) + '\n').encode())
        await self.process.stdin.drain()
        return await self.response()

    async def stop(self):
        if self.process is None:
            return
        try:
            if self.process.returncode is None:
                await self.command('stop')
                await asyncio.wait_for(self.process.wait(), 5)
        finally:
            if self.process.returncode is None:
                self.process.kill()
                await self.process.wait()
            self.stderr.close()
            self.process = None


def hello(action=0, kind=2, capacity=2, build=b'B' * 32, rules=0, code=bytes(8), version=1):
    return bytes([version, action, kind, capacity]) + build + struct.pack('!I', rules) + code


def snapshot(seq=1, group=0, number=1, elevation=0, facing=1, x=2560, y=2560,
             avatar=0, motion=1, visible=1, reserved=0):
    return struct.pack('!IBBBBiiBBBB', seq, group, number, elevation, facing,
                       x, y, avatar, motion, visible, reserved)


class WireClient:
    def __init__(self, reader, writer):
        self.reader, self.writer = reader, writer
        self.members = set()
        self.states = {}

    async def send(self, kind, payload=b''):
        self.writer.write(r.frame(kind, payload))
        await self.writer.drain()

    async def recv(self, expected=None):
        while True:
            kind, payload = await asyncio.wait_for(r.read_frame(self.reader), 3)
            if kind == r.PING:
                await self.send(r.PONG)
                continue
            if expected is not None:
                if kind != expected:
                    raise AssertionError((kind, payload, expected))
                return payload
            return kind, payload

    async def receive_state(self):
        kind, payload = await self.recv()
        if kind in (r.PEER_JOIN, r.PEER_LEFT):
            assert len(payload) == 2
            peer = struct.unpack('!H', payload)[0]
            if kind == r.PEER_JOIN:
                assert peer not in self.members and peer != self.id
                self.members.add(peer)
                assert len(self.members) <= 40
            else:
                assert peer in self.members
                self.members.remove(peer)
                self.states.pop(peer, None)
        elif kind == r.PRESENCE_BATCH:
            assert payload and 1 <= payload[0] <= 11 and len(payload) == 1 + payload[0] * 22
            seen = set()
            for offset in range(1, len(payload), 22):
                peer = struct.unpack_from('!H', payload, offset)[0]
                assert peer in self.members and peer not in seen
                seen.add(peer)
                self.states[peer] = payload[offset + 2:offset + 22]
            assert len(self.states) <= 40
        else:
            raise AssertionError((kind, payload))

    async def until(self, predicate, timeout=5):
        async def loop():
            while not predicate():
                await self.receive_state()
        await asyncio.wait_for(loop(), timeout)

    async def close(self):
        self.writer.close()
        try:
            await self.writer.wait_closed()
        except (OSError, ConnectionError):
            pass


class GoWireTests(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='emerald-go-wire-')
        cls.work = Path(cls.temp.name)
        cls.cert, cls.key = cls.work / 'cert.pem', cls.work / 'key.pem'
        subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '1',
            '-keyout', str(cls.key), '-out', str(cls.cert), '-subj', '/CN=localhost',
            '-addext', 'subjectAltName=DNS:localhost', '-addext', 'basicConstraints=critical,CA:TRUE'],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        cls.other = cls.work / 'other.pem'
        subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '1',
            '-keyout', str(cls.work / 'other.key'), '-out', str(cls.other), '-subj', '/CN=other'],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    async def asyncSetUp(self):
        self.server = GoRelay()
        self.address = await self.server.start(ssl_context=(self.cert, self.key))
        self.clients = []

    async def asyncTearDown(self):
        await asyncio.gather(*(client.close() for client in self.clients))
        await self.server.stop()

    async def client(self, ca=None, hostname='localhost'):
        context = ssl.create_default_context(cafile=str(ca or self.cert))
        context.minimum_version = context.maximum_version = ssl.TLSVersion.TLSv1_2
        client = WireClient(*await asyncio.wait_for(asyncio.open_connection(*self.address,
            ssl=context, server_hostname=hostname), 5))
        self.clients.append(client)
        return client

    async def host(self, kind=2, capacity=2, **kwargs):
        client = await self.client()
        await client.send(r.HELLO, hello(kind=kind, capacity=capacity, **kwargs))
        welcome = await client.recv(r.WELCOME)
        self.assertEqual(welcome[:4], b'\0\1\0\1')
        self.assertEqual(len(welcome), 12)
        self.assertTrue(all(byte in r.CODE_ALPHABET.encode() for byte in welcome[4:]))
        client.id = 1
        return client, welcome[4:]

    async def join(self, code, kind=2, capacity=2, **kwargs):
        client = await self.client()
        await client.send(r.HELLO, hello(action=1, kind=kind, capacity=capacity, code=code, **kwargs))
        welcome = await client.recv(r.WELCOME)
        self.assertEqual(len(welcome), 12)
        self.assertEqual(welcome[2:4], b'\0\1')
        self.assertEqual(welcome[4:], code)
        client.id = struct.unpack('!H', welcome[:2])[0]
        return client

    async def test_tls_rejects_wrong_hostname_and_untrusted_ca(self):
        for values in ({'hostname': 'wrong.invalid'}, {'ca': self.other}):
            with self.assertRaises(ssl.SSLCertVerificationError):
                await self.client(**values)
        host, _ = await self.host()
        await host.send(r.PING)
        self.assertEqual(await host.recv(r.PONG), b'')

    async def test_fragmented_hello_coalesced_frames_and_battle_payloads(self):
        host = await self.client()
        raw = r.frame(r.HELLO, hello())
        for start, stop in ((0, 1), (1, 3), (3, 19), (19, len(raw))):
            host.writer.write(raw[start:stop])
            await host.writer.drain()
            await asyncio.sleep(.003)
        code = (await host.recv(r.WELCOME))[4:]
        guest = await self.join(code)
        self.assertEqual(await host.recv(r.PEER_JOIN), b'\0\2')
        self.assertEqual(await guest.recv(r.PEER_JOIN), b'\0\1')
        advert = b'\1\xff\1' + bytes(range(24))
        host.writer.write(r.frame(r.PING) + r.frame(r.ADVERT, advert) + r.frame(r.DATA, b'\0\2' + bytes(160)))
        await host.writer.drain()
        self.assertEqual(await host.recv(r.PONG), b'')
        self.assertEqual(await guest.recv(r.ADVERT), b'\0\1' + advert)
        self.assertEqual(await guest.recv(r.DATA), b'\0\1' + bytes(160))

    async def test_negotiation_mismatch_and_unknown_room(self):
        _, code = await self.host()
        for values, expected in [({'build': b'C' * 32}, r.BUILD),
                ({'rules': 1}, r.RULES), ({'kind': 7, 'capacity': 40}, r.ACTIVITY)]:
            client = await self.client()
            await client.send(r.HELLO, hello(action=1, code=code, **values))
            self.assertEqual(await client.recv(r.ERROR), bytes([expected]))
        client = await self.client()
        await client.send(r.HELLO, hello(action=1, code=b'ZZZZZZZZ'))
        self.assertEqual(await client.recv(r.ERROR), bytes([r.NO_ROOM]))

    async def test_world_interest_reentry_sequence_wrap_and_creator_leave(self):
        host, code = await self.host(7, 40)
        guest = await self.join(code, 7, 40)
        await host.send(r.PRESENCE, snapshot(seq=0xfffffffe, x=-256))
        await guest.send(r.PRESENCE, snapshot(x=-256))
        await asyncio.gather(host.until(lambda: 2 in host.states), guest.until(lambda: 1 in guest.states))
        for seq in (0xffffffff, 0, 1, 0xfffffffe):
            await host.send(r.PRESENCE, snapshot(seq=seq, x=-256))
        await guest.until(lambda: struct.unpack_from('!I', guest.states[1])[0] == 1)
        await host.send(r.PRESENCE, snapshot(seq=2, number=2))
        await asyncio.gather(host.until(lambda: not host.members), guest.until(lambda: not guest.members))
        await host.send(r.PRESENCE, snapshot(seq=3, x=-256))
        await asyncio.gather(host.until(lambda: 2 in host.states), guest.until(lambda: 1 in guest.states))
        self.assertEqual(struct.unpack_from('!I', host.states[2])[0], 1)
        await host.send(r.LEAVE)
        await guest.until(lambda: not guest.members)
        again = await self.join(code, 7, 40)
        self.assertEqual(again.id, 3)
        await again.send(r.PRESENCE, snapshot(x=-256))
        await asyncio.gather(guest.until(lambda: 3 in guest.states), again.until(lambda: 2 in again.states))

    async def test_world_has_at_most_forty_neighbors_and_batches_eleven(self):
        host, code = await self.host(7, 40)
        peers = [host] + [await self.join(code, 7, 40) for _ in range(44)]
        for client in peers:
            await client.send(r.PRESENCE, snapshot(x=2560 + client.id))
        await asyncio.gather(*(client.until(lambda client=client: len(client.states) == 40) for client in peers))
        stats = await self.server.command('stats')
        self.assertEqual(stats['peers'], 45)
        self.assertLessEqual(stats['max_interest'], 40)

    async def test_world_rejects_rfu_and_invalid_presence(self):
        for kind, payload, expected in [(r.ADVERT, b'\0\xff\0' + bytes(24), r.ACTIVITY),
                (r.DATA, b'\0\2x', r.ACTIVITY), (r.PRESENCE_BATCH, b'\1\0\2' + snapshot(), r.MALFORMED),
                (r.PRESENCE, snapshot(elevation=16), r.MALFORMED), (r.PRESENCE, snapshot(facing=0), r.MALFORMED),
                (r.PRESENCE, snapshot(x=16776961), r.MALFORMED), (r.PRESENCE, snapshot(y=-16776961), r.MALFORMED),
                (r.PRESENCE, snapshot(avatar=2), r.MALFORMED), (r.PRESENCE, snapshot(motion=5), r.MALFORMED),
                (r.PRESENCE, snapshot(visible=2), r.MALFORMED), (r.PRESENCE, snapshot(reserved=1), r.MALFORMED)]:
            client, _ = await self.host(7, 40)
            await client.send(kind, payload)
            self.assertEqual(await client.recv(r.ERROR), bytes([expected]))

    async def test_battle_rejects_presence_and_malformed_frames(self):
        for raw, expected in ((b'\0\0', r.MALFORMED), (b'\1\1', r.MALFORMED),
                    (r.frame(r.PRESENCE, snapshot()), r.ACTIVITY),
                    (r.frame(r.PING, b'x'), r.MALFORMED), (r.frame(r.DATA, b'\0\2'), r.MALFORMED)):
            client, _ = await self.host()
            client.writer.write(raw)
            await client.writer.drain()
            self.assertEqual(await client.recv(r.ERROR), bytes([expected]))

    async def test_rate_limit_is_enforced_over_tls(self):
        await self.server.stop()
        self.server = GoRelay(messages_per_second=1, message_burst=4)
        self.address = await self.server.start(ssl_context=(self.cert, self.key))
        client, _ = await self.host()
        client.writer.write(r.frame(r.PING) * 12)
        await client.writer.drain()
        for _ in range(6):
            kind, payload = await client.recv()
            if kind == r.ERROR:
                self.assertEqual(payload, bytes([r.RATE]))
                break
            self.assertEqual((kind, payload), (r.PONG, b''))
        else:
            self.fail('message budget did not reject the burst')


class NativeGoClientTests(native.OnlineClientTests):
    """Run all nine real threaded C/Mbed TLS client tests against Go."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.original_relay = native.relay_module.Relay
        cls.original_context = native.relay_module.tls_context
        native.relay_module.Relay = GoRelay
        native.relay_module.tls_context = lambda cert, key: (cert, key)

    @classmethod
    def tearDownClass(cls):
        native.relay_module.Relay = cls.original_relay
        native.relay_module.tls_context = cls.original_context
        super().tearDownClass()


if __name__ == '__main__':
    unittest.main()
