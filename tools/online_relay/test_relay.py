"""Exercise the v1 relay over actual loopback streams, including verified TLS."""
import asyncio
from dataclasses import replace
from pathlib import Path
import shutil
import re
import ssl
import struct
import subprocess
import sys
import tempfile
import unittest

import relay as r


def hello(*, action=0, kind=2, capacity=2, build=b"B" * 32, rules=0, code=bytes(8), version=1):
    return bytes([version, action, kind, capacity]) + build + struct.pack("!I", rules) + code


class Client:
    def __init__(self, reader, writer):
        self.reader, self.writer = reader, writer

    async def send(self, kind, payload=b""):
        self.writer.write(r.frame(kind, payload))
        await self.writer.drain()

    async def recv(self, expected=None, *, auto_ping=True):
        while True:
            kind, payload = await asyncio.wait_for(r.read_frame(self.reader), 2)
            if kind == r.PING and auto_ping:
                await self.send(r.PONG)
                continue
            if expected is not None:
                assert kind == expected, (kind, payload, expected)
            return payload if expected is not None else (kind, payload)

    async def close(self):
        self.writer.close()
        try:
            await self.writer.wait_closed()
        except (OSError, ConnectionError):
            pass


class RelayTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.relay = r.Relay()
        self.addr = await self.relay.start()
        self.clients = []

    async def asyncTearDown(self):
        await asyncio.gather(*(c.close() for c in self.clients))
        await self.relay.stop()

    async def restart(self, **changes):
        await self.relay.stop()
        self.relay = r.Relay(replace(r.Limits(), **changes))
        self.addr = await self.relay.start()

    async def client(self, **kwargs):
        c = Client(*await asyncio.open_connection(self.addr[0], self.addr[1], **kwargs))
        self.clients.append(c)
        return c

    async def host(self, **kwargs):
        c = await self.client()
        await c.send(r.HELLO, hello(**kwargs))
        welcome = await c.recv(r.WELCOME)
        self.assertEqual(welcome[:4], b"\0\1\0\1")
        self.assertEqual(len(welcome), 12)
        self.assertTrue(all(x in r.CODE_ALPHABET.encode() for x in welcome[4:]))
        return c, welcome[4:]

    async def join(self, code, **kwargs):
        c = await self.client()
        await c.send(r.HELLO, hello(action=1, code=code, **kwargs))
        welcome = await c.recv(r.WELCOME)
        self.assertEqual(welcome[2:4], b"\0\1")
        self.assertEqual(welcome[4:], code)
        return c, struct.unpack("!H", welcome[:2])[0]

    async def error(self, payload, expected):
        c = await self.client()
        await c.send(r.HELLO, payload)
        self.assertEqual(await c.recv(r.ERROR), bytes([expected]))
        self.assertEqual(await asyncio.wait_for(c.reader.read(), 2), b"")

    async def test_fragmented_hello_and_coalesced_messages(self):
        host = await self.client()
        raw = r.frame(r.HELLO, hello())
        for a, b in ((0, 1), (1, 3), (3, 17), (17, len(raw))):
            host.writer.write(raw[a:b])
            await host.writer.drain()
            await asyncio.sleep(0.005)
        welcome = await host.recv(r.WELCOME)
        other, peer_id = await self.join(welcome[4:])
        self.assertEqual(peer_id, 2)
        self.assertEqual(await other.recv(r.PEER_JOIN), b"\0\1")
        self.assertEqual(await host.recv(r.PEER_JOIN), b"\0\2")
        advert = bytes([1, 0, 1]) + bytes(range(24))
        host.writer.write(r.frame(r.PING) + r.frame(r.ADVERT, advert) + r.frame(r.DATA, b"\0\2hello"))
        await host.writer.drain()
        self.assertEqual(await host.recv(r.PONG), b"")
        self.assertEqual(await other.recv(r.ADVERT), b"\0\1" + advert)
        self.assertEqual(await other.recv(r.DATA), b"\0\1hello")
        await other.send(r.DATA, b"\0\1" + bytes(160))
        self.assertEqual(await host.recv(r.DATA), b"\0\2" + bytes(160))

    async def test_cached_advert_and_fresh_ids_on_rejoin(self):
        host, code = await self.host()
        advert = b"\1\2\1" + b"A" * 24
        await host.send(r.ADVERT, advert)
        other, _ = await self.join(code)
        self.assertEqual(await other.recv(r.PEER_JOIN), b"\0\1")
        self.assertEqual(await other.recv(r.ADVERT), b"\0\1" + advert)
        self.assertEqual(await host.recv(r.PEER_JOIN), b"\0\2")
        await other.send(r.LEAVE)
        self.assertEqual(await host.recv(r.PEER_LEFT), b"\0\2")
        again, peer_id = await self.join(code)
        self.assertEqual(peer_id, 3)
        self.assertEqual(await again.recv(r.PEER_JOIN), b"\0\1")
        self.assertEqual(await host.recv(r.PEER_JOIN), b"\0\3")

    async def test_full_adapter_advert_is_valid(self):
        host, code = await self.host()
        guest, _ = await self.join(code)
        await guest.recv(r.PEER_JOIN)
        await host.recv(r.PEER_JOIN)
        # The actual RFU adapter uses 0xFF when no child slot is available.
        advert = b"\0\xff\1" + b"A" * 24
        await host.send(r.ADVERT, advert)
        self.assertEqual(await guest.recv(r.ADVERT), b"\0\1" + advert)

    async def test_departure_raced_data_keeps_host_and_new_joiner(self):
        host, code = await self.host()
        guest, _ = await self.join(code)
        await guest.recv(r.PEER_JOIN)
        await host.recv(r.PEER_JOIN)
        # The host may already be sending its next RFU frame as a guest
        # leaves. Either ordering at the relay must preserve the host room.
        await asyncio.gather(guest.send(r.LEAVE),
                             host.send(r.DATA, b"\0\2in flight before notice"))
        self.assertEqual(await host.recv(r.PEER_LEFT), b"\0\2")
        # Exercise the stale-destination branch deterministically too.
        await host.send(r.DATA, b"\0\2in flight after departure")
        await host.send(r.PING)
        self.assertEqual(await host.recv(r.PONG), b"")
        again, peer_id = await self.join(code)
        self.assertEqual(peer_id, 3)
        self.assertEqual(await again.recv(r.PEER_JOIN), b"\0\1")
        self.assertEqual(await host.recv(r.PEER_JOIN), b"\0\3")
        await host.send(r.DATA, b"\0\3fresh frame")
        self.assertEqual(await again.recv(r.DATA), b"\0\1fresh frame")
        # A never-issued ID remains a protocol error, not a stale frame.
        await again.send(r.DATA, b"\0\4never issued")
        self.assertEqual(await again.recv(r.ERROR), bytes([r.MALFORMED]))
        self.assertEqual(await host.recv(r.PEER_LEFT), b"\0\3")

    async def test_capacity_five_roster_and_full_rejection(self):
        host, code = await self.host(capacity=5)
        guests = []
        for index in range(4):
            guest, peer_id = await self.join(code, capacity=5)
            guests.append(guest)
            self.assertEqual(peer_id, index + 2)
            for existing in range(1, peer_id):
                self.assertEqual(await guest.recv(r.PEER_JOIN), struct.pack("!H", existing))
            self.assertEqual(await host.recv(r.PEER_JOIN), struct.pack("!H", peer_id))
        await self.error(hello(action=1, code=code, capacity=5), r.FULL)
        await host.send(r.DATA, b"\0\5last peer")
        self.assertEqual(await guests[-1].recv(r.DATA), b"\0\1last peer")

    async def test_compatibility_capacity_and_full_room(self):
        host, code = await self.host(rules=7)
        variants = [(dict(build=b"X" * 32, rules=7), r.BUILD),
                    (dict(rules=8), r.RULES),
                    (dict(kind=3, rules=7), r.ACTIVITY),
                    (dict(capacity=3, rules=7), r.CAPACITY)]
        for args, reason in variants:
            await self.error(hello(action=1, code=code, **args), reason)
        await self.join(code, rules=7)
        await self.error(hello(action=1, code=code, rules=7), r.FULL)
        self.assertEqual(len(self.relay.rooms[code].peers), 2)

    async def test_bad_hello_and_unknown_room(self):
        await self.error(hello(version=2), r.VERSION_ERROR)
        await self.error(hello()[:-1], r.MALFORMED)
        await self.error(hello(action=2), r.MALFORMED)
        await self.error(hello(kind=7), r.MALFORMED)
        await self.error(hello(capacity=1), r.MALFORMED)
        await self.error(hello(code=b"ABCDEFGH"), r.MALFORMED)
        await self.error(hello(action=1, code=b"abcdefgh"), r.MALFORMED)
        await self.error(hello(action=1, code=b"ABCDEFGH"), r.NO_ROOM)
        self.assertEqual(self.relay.rooms, {})

    async def test_bad_frame_bounds_before_handshake(self):
        for raw in (b"\0\0", struct.pack("!H", 257)):
            c = await self.client()
            c.writer.write(raw)
            await c.writer.drain()
            self.assertEqual(await c.recv(r.ERROR), bytes([r.MALFORMED]))
            self.assertEqual(await asyncio.wait_for(c.reader.read(), 2), b"")

    async def test_invalid_adverts_and_forged_sender_messages(self):
        for kind, payload in ((r.ADVERT, bytes([2, 0, 1]) + bytes(24)),
                              (r.ADVERT, bytes([1, 4, 1]) + bytes(24)),
                              (r.ADVERT, bytes([1, 0, 2]) + bytes(24)),
                              (r.ADVERT, bytes(26)),
                              (r.DATA, b"\0\1"),
                              (r.DATA, b"\0\1" + bytes(161)),
                              (r.PEER_JOIN, b"\0\1"),
                              (r.HELLO, hello()), (r.PING, b"x")):
            host, code = await self.host()
            other, _ = await self.join(code)
            await other.recv(r.PEER_JOIN)
            await host.recv(r.PEER_JOIN)
            await other.send(kind, payload)
            self.assertEqual(await other.recv(r.ERROR), bytes([r.MALFORMED]))
            self.assertEqual(await host.recv(r.PEER_LEFT), b"\0\2")
            await host.close()

    async def test_isolation_and_destinations(self):
        a, code_a = await self.host()
        b, code_b = await self.host(capacity=3)
        self.assertNotEqual(code_a, code_b)
        guest_a, _ = await self.join(code_a)
        guest_b, _ = await self.join(code_b, capacity=3)
        for c in (guest_a, guest_b):
            await c.recv(r.PEER_JOIN)
        for c in (a, b):
            await c.recv(r.PEER_JOIN)
        await a.send(r.DATA, b"\0\2room A")
        self.assertEqual(await guest_a.recv(r.DATA), b"\0\1room A")
        await b.send(r.PING)
        self.assertEqual(await b.recv(r.PONG), b"")
        # Destination 3 is not a member of A; data must not escape its room.
        await guest_a.send(r.DATA, b"\0\3forged")
        self.assertEqual(await guest_a.recv(r.ERROR), bytes([r.MALFORMED]))
        self.assertEqual(await a.recv(r.PEER_LEFT), b"\0\2")
        await guest_b.send(r.DATA, b"\0\1room B")
        self.assertEqual(await b.recv(r.DATA), b"\0\2room B")

    async def test_host_departure_closes_room(self):
        host, code = await self.host()
        guest, _ = await self.join(code)
        await guest.recv(r.PEER_JOIN)
        await host.recv(r.PEER_JOIN)
        await host.send(r.LEAVE)
        self.assertEqual(await guest.recv(r.ERROR), bytes([r.HOST_LEFT]))
        self.assertEqual(await asyncio.wait_for(guest.reader.read(), 2), b"")
        self.assertNotIn(code, self.relay.rooms)
        await self.error(hello(action=1, code=code), r.NO_ROOM)

    async def test_expired_code_does_not_kill_existing_session(self):
        await self.restart(code_ttl=0.02)
        host, code = await self.host()
        await asyncio.sleep(0.03)
        await self.error(hello(action=1, code=code), r.EXPIRED)
        await host.send(r.PING)
        self.assertEqual(await host.recv(r.PONG), b"")

    async def test_heartbeats_and_idle_timeout(self):
        await self.restart(heartbeat_interval=0.03, idle_timeout=0.12)
        host, _ = await self.host()
        for _ in range(6):
            self.assertEqual(await host.recv(r.PING, auto_ping=False), b"")
            await host.send(r.PONG)
        # Read without replying: host eventually times out despite outgoing pings.
        while True:
            kind, payload = await host.recv(auto_ping=False)
            if kind == r.ERROR:
                self.assertEqual(payload, bytes([r.TIMEOUT]))
                break

    async def test_incomplete_handshake_times_out(self):
        await self.restart(hello_timeout=0.04)
        c = await self.client()
        c.writer.write(r.frame(r.HELLO, hello())[:8])
        await c.writer.drain()
        self.assertEqual(await c.recv(r.ERROR), bytes([r.TIMEOUT]))
        self.assertEqual(self.relay.rooms, {})

    async def test_message_flood_is_bounded(self):
        await self.restart(messages_per_second=1, message_burst=3)
        host, _ = await self.host()
        host.writer.write(r.frame(r.PONG) * 20)
        await host.writer.drain()
        self.assertEqual(await host.recv(r.ERROR), bytes([r.RATE]))

    async def test_room_and_connection_limits(self):
        await self.restart(max_rooms=1, max_connections_per_ip=2)
        host, code = await self.host()
        await self.error(hello(), r.BUSY)
        # The rejected creator is gone, leaving one slot for a legitimate join.
        guest, _ = await self.join(code)
        await guest.recv(r.PEER_JOIN)
        await host.recv(r.PEER_JOIN)
        await self.error(hello(action=1, code=code), r.BUSY)

    async def test_handshake_attempt_rate_limit(self):
        await self.restart(attempts_per_minute=2)
        await self.error(hello(version=2), r.VERSION_ERROR)
        await self.error(hello(version=2), r.VERSION_ERROR)
        await self.error(hello(version=2), r.RATE)

    async def test_slow_writer_and_cancelled_close_do_not_leak(self):
        await self.restart(drain_timeout=0.03)
        slow, code = await self.host()
        healthy, _ = await self.host()
        peer = self.relay.rooms[code].peers[1]
        entered = asyncio.Event()

        async def blocked_drain():
            entered.set()
            await asyncio.Event().wait()

        peer.writer.drain = blocked_drain
        peer.send(r.PING)
        await asyncio.wait_for(entered.wait(), 1)
        await healthy.send(r.PING)
        self.assertEqual(await healthy.recv(r.PONG), b"")
        # This is the heartbeat/receiver race: one caller starts a close and
        # is cancelled while another caller must finish the same cleanup.
        caller = asyncio.create_task(peer.close(r.TIMEOUT))
        await asyncio.sleep(0)
        caller.cancel()
        await asyncio.gather(caller, return_exceptions=True)
        await asyncio.wait_for(self.relay.stop(), 2)
        self.assertTrue(peer.writer_task.done())
        self.assertTrue(peer.close_task.done())
        self.assertEqual(self.relay.peers, set())
        self.assertEqual(self.relay.rooms, {})

    async def test_overflowed_peer_does_not_stall_other_room(self):
        await self.restart(queue_frames=2, drain_timeout=0.03)
        slow, code = await self.host()
        healthy, _ = await self.host()
        peer = self.relay.rooms[code].peers[1]
        entered = asyncio.Event()

        async def blocked_drain():
            entered.set()
            await asyncio.Event().wait()

        peer.writer.drain = blocked_drain
        peer.send(r.PING)
        await asyncio.wait_for(entered.wait(), 1)
        self.assertTrue(peer.send(r.PING))
        self.assertTrue(peer.send(r.PING))
        self.assertFalse(peer.send(r.PING))
        self.assertLessEqual(peer.out.qsize(), 2)
        await healthy.send(r.PING)
        self.assertEqual(await healthy.recv(r.PONG), b"")

    @unittest.skipUnless(shutil.which("openssl"), "openssl required for local TLS fixture")
    async def test_verified_tls_and_wrong_hostname(self):
        await self.relay.stop()
        with tempfile.TemporaryDirectory(prefix="emerald-relay-tls-") as d:
            root = Path(d)
            cert, key = root / "cert.pem", root / "key.pem"
            subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
                            "-keyout", str(key), "-out", str(cert), "-days", "1",
                            "-subj", "/CN=localhost", "-addext", "subjectAltName=DNS:localhost"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
            self.relay = r.Relay()
            self.addr = await self.relay.start(ssl_context=r.tls_context(cert, key))
            context = ssl.create_default_context(cafile=str(cert))
            c = await self.client(ssl=context, server_hostname="localhost")
            await c.send(r.HELLO, hello())
            self.assertEqual(len(await c.recv(r.WELCOME)), 12)
            with self.assertRaises(ssl.SSLCertVerificationError):
                await self.client(ssl=context, server_hostname="wrong-host.example")
            with self.assertRaises(ssl.SSLCertVerificationError):
                await self.client(ssl=ssl.create_default_context(), server_hostname="localhost")

    @unittest.skipUnless(shutil.which("openssl"), "openssl required for local TLS fixture")
    async def test_pending_tls_handshakes_obey_connection_limits(self):
        await self.relay.stop()
        with tempfile.TemporaryDirectory(prefix="emerald-relay-tls-limit-") as d:
            root = Path(d)
            cert, key = root / "cert.pem", root / "key.pem"
            subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
                            "-keyout", str(key), "-out", str(cert), "-days", "1",
                            "-subj", "/CN=localhost", "-addext", "subjectAltName=DNS:localhost"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
            self.relay = r.Relay(r.Limits(max_connections=1))
            self.addr = await self.relay.start(ssl_context=r.tls_context(cert, key))
            pending = await self.client()  # Accepts TCP, never sends TLS hello.
            await asyncio.sleep(0.01)
            self.assertEqual(len(self.relay.peers), 1)
            with self.assertRaises((ConnectionError, OSError)):
                await self.client(ssl=ssl.create_default_context(cafile=str(cert)), server_hostname="localhost")


class ProtocolHeaderTests(unittest.TestCase):
    def test_cli_requires_tls_or_explicit_loopback(self):
        script = str(Path(r.__file__).resolve())
        for args, expected in (([], "--cert and --key are required"),
                               (["--cert", "missing.pem"], "--cert and --key are required"),
                               (["--insecure-loopback", "--host", "0.0.0.0"], "requires a loopback IP"),
                               (["--insecure-loopback", "--host", "localhost"], "requires a loopback IP"),
                               (["--insecure-loopback", "--port", "65536"], "port must be")):
            result = subprocess.run([sys.executable, script] + args, text=True, capture_output=True)
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertIn(expected, result.stderr)

    def test_shared_c_constants_match_wire_values(self):
        header = (Path(__file__).resolve().parents[2] / "3ds_port/include/3ds_online_protocol.h").read_text()
        values = {"ONLINE_PROTOCOL_VERSION": r.VERSION, "ONLINE_BODY_MAX": r.BODY_MAX,
                  "ONLINE_HELLO_SIZE": 48, "ONLINE_WELCOME_SIZE": 12,
                  "ONLINE_ADVERT_CLIENT_SIZE": 27, "ONLINE_ADVERT_SERVER_SIZE": 29,
                  "ONLINE_DATA_MAX": 160, "ONLINE_NEXT_SLOT_NONE": 255,
                  "ONLINE_MSG_HELLO": r.HELLO, "ONLINE_MSG_WELCOME": r.WELCOME,
                  "ONLINE_MSG_PEER_JOIN": r.PEER_JOIN, "ONLINE_MSG_ADVERT": r.ADVERT,
                  "ONLINE_MSG_DATA": r.DATA, "ONLINE_MSG_PEER_LEFT": r.PEER_LEFT,
                  "ONLINE_MSG_ERROR": r.ERROR, "ONLINE_MSG_PING": r.PING,
                  "ONLINE_MSG_PONG": r.PONG, "ONLINE_MSG_LEAVE": r.LEAVE,
                  "ONLINE_ERROR_MALFORMED": r.MALFORMED, "ONLINE_ERROR_BUILD": r.BUILD,
                  "ONLINE_ERROR_RULES": r.RULES, "ONLINE_ERROR_ACTIVITY": r.ACTIVITY,
                  "ONLINE_ERROR_HOST_LEFT": r.HOST_LEFT, "ONLINE_ERROR_CAPACITY": r.CAPACITY}
        for name, value in values.items():
            self.assertRegex(header, rf"\b{re.escape(name)}(?:\s*=\s*|\s+){value}\b", name)
        self.assertIn(f'#define ONLINE_LINK_CODE_ALPHABET "{r.CODE_ALPHABET}"', header)


if __name__ == "__main__":
    unittest.main()
