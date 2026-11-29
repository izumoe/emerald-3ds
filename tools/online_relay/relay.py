#!/usr/bin/env python3
"""Private-room relay for Emerald's native online transport (wire version 1)."""
from __future__ import annotations

import argparse
import asyncio
from collections import deque
from dataclasses import dataclass, field
import ipaddress
import secrets
import ssl
import struct
import time

VERSION = 1
BODY_MAX = 256
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
HELLO, WELCOME, PEER_JOIN, ADVERT, DATA, PEER_LEFT, ERROR, PING, PONG, LEAVE = range(1, 11)
MALFORMED, VERSION_ERROR, NO_ROOM, FULL, BUILD, RULES, ACTIVITY, RATE, TIMEOUT, HOST_LEFT, BUSY, EXPIRED, CAPACITY = range(1, 14)


class ProtocolError(Exception):
    def __init__(self, reason: int):
        self.reason = reason


def frame(kind: int, payload: bytes = b"") -> bytes:
    if not 0 < len(payload) + 1 <= BODY_MAX:
        raise ValueError("invalid outgoing frame size")
    return struct.pack("!HB", len(payload) + 1, kind) + payload


async def read_frame(reader: asyncio.StreamReader) -> tuple[int, bytes]:
    size, = struct.unpack("!H", await reader.readexactly(2))
    if not 1 <= size <= BODY_MAX:
        raise ProtocolError(MALFORMED)
    body = await reader.readexactly(size)
    return body[0], body[1:]


@dataclass
class Limits:
    max_connections: int = 256
    max_rooms: int = 128
    max_connections_per_ip: int = 16
    max_ip_buckets: int = 512
    attempts_per_minute: int = 60
    hello_timeout: float = 5.0
    idle_timeout: float = 30.0
    heartbeat_interval: float = 10.0
    code_ttl: float = 3600.0
    queue_frames: int = 256
    # Five-player RFU hosts can address four peers in each 60 Hz game frame,
    # with control traffic and advertisements on top of those data messages.
    messages_per_second: float = 512.0
    message_burst: float = 1024.0
    drain_timeout: float = 2.0


@dataclass
class Room:
    code: bytes
    activity: int
    capacity: int
    build: bytes
    rules: int
    created: float
    peers: dict[int, Peer] = field(default_factory=dict)
    next_id: int = 2


class Peer:
    def __init__(self, relay: Relay, reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        self.relay, self.reader, self.writer = relay, reader, writer
        self.room: Room | None = None
        self.id = 0
        self.advert: bytes | None = None
        self.closing = False
        self.close_task: asyncio.Task | None = None
        self.out: asyncio.Queue[bytes] = asyncio.Queue(relay.limits.queue_frames)
        self.last_rx = time.monotonic()
        self.tokens = relay.limits.message_burst
        self.token_time = self.last_rx
        self.writer_task = asyncio.create_task(self.write_loop())

    def send(self, kind: int, payload: bytes = b"") -> bool:
        if self.closing:
            return False
        try:
            self.out.put_nowait(frame(kind, payload))
            return True
        except asyncio.QueueFull:
            # A slow peer cannot make another peer wait or grow server memory.
            self.writer.close()
            return False

    async def write_loop(self):
        try:
            while True:
                data = await self.out.get()
                try:
                    self.writer.write(data)
                    await asyncio.wait_for(self.writer.drain(), self.relay.limits.drain_timeout)
                finally:
                    self.out.task_done()
        except (ConnectionError, OSError, asyncio.TimeoutError):
            self.writer.close()

    def accept_message(self):
        now = time.monotonic()
        self.tokens = min(self.relay.limits.message_burst,
                          self.tokens + (now - self.token_time) * self.relay.limits.messages_per_second)
        self.token_time = now
        if self.tokens < 1:
            raise ProtocolError(RATE)
        self.tokens -= 1
        self.last_rx = now

    async def close(self, error: int | None = None):
        if self.close_task is None:
            if error is not None:
                self.send(ERROR, bytes([error]))
            self.closing = True
            self.close_task = asyncio.create_task(self.finish_close())
        # A heartbeat can begin a close and then be cancelled by the receiver's
        # cleanup. All callers wait for the same cleanup; cancellation of one
        # caller must not abandon the socket or sender task.
        await asyncio.shield(self.close_task)

    async def finish_close(self):
        try:
            await asyncio.wait_for(self.out.join(), self.relay.limits.drain_timeout)
        except asyncio.TimeoutError:
            pass
        self.writer_task.cancel()
        await asyncio.gather(self.writer_task, return_exceptions=True)
        self.writer.close()
        try:
            await asyncio.wait_for(self.writer.wait_closed(), self.relay.limits.drain_timeout)
        except (ConnectionError, OSError, asyncio.TimeoutError):
            pass


class Relay:
    def __init__(self, limits: Limits | None = None):
        self.limits = limits or Limits()
        self.rooms: dict[bytes, Room] = {}
        self.peers: set[Peer] = set()
        self.ip_connections: dict[str, int] = {}
        self.attempts: dict[str, deque[float]] = {}
        self.tasks: set[asyncio.Task] = set()
        self.server: asyncio.Server | None = None
        self.ssl_context: ssl.SSLContext | None = None

    async def start(self, host="127.0.0.1", port=0, *, ssl_context=None):
        self.ssl_context = ssl_context
        # Admit and count connections before the TLS handshake allocates its
        # state. Incomplete TLS handshakes share the same connection limits.
        self.server = await asyncio.start_server(self.accept, host, port,
                                                 limit=BODY_MAX * 2, backlog=64)
        return self.server.sockets[0].getsockname()

    async def stop(self):
        if self.server:
            self.server.close()
        # Python 3.12's Server.wait_closed waits for existing transports too;
        # close our peers before awaiting it, including pending TLS handshakes.
        await asyncio.gather(*(p.close() for p in list(self.peers)))
        if self.tasks:
            await asyncio.gather(*list(self.tasks), return_exceptions=True)
        if self.server:
            await self.server.wait_closed()

    def accept(self, reader, writer):
        # Count handlers as well as admitted peers: rejected clients and TLS
        # handshakes must not create an unbounded number of pending tasks.
        if len(self.tasks) >= self.limits.max_connections:
            if self.ssl_context is None:
                writer.write(frame(ERROR, bytes([BUSY])))
            writer.close()
            return
        if self.ssl_context is not None:
            writer.transport.pause_reading()
        task = asyncio.create_task(self.handle(reader, writer))
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)

    def admit_ip(self, ip: str):
        now = time.monotonic()
        # Stale addresses cannot fill this bounded rate table forever.
        for address, bucket in list(self.attempts.items()):
            while bucket and bucket[0] <= now - 60:
                bucket.popleft()
            if not bucket:
                del self.attempts[address]
        if ip not in self.attempts and len(self.attempts) >= self.limits.max_ip_buckets:
            raise ProtocolError(BUSY)
        bucket = self.attempts.setdefault(ip, deque())
        if len(bucket) >= self.limits.attempts_per_minute:
            raise ProtocolError(RATE)
        bucket.append(now)
        if len(self.peers) >= self.limits.max_connections or self.ip_connections.get(ip, 0) >= self.limits.max_connections_per_ip:
            raise ProtocolError(BUSY)

    def hello(self, peer: Peer, payload: bytes):
        if len(payload) != 48:
            raise ProtocolError(MALFORMED)
        version, action, activity, capacity = payload[:4]
        build, rules, code = payload[4:36], struct.unpack("!I", payload[36:40])[0], payload[40:48]
        if version != VERSION:
            raise ProtocolError(VERSION_ERROR)
        if action not in (0, 1) or activity > 6 or not 2 <= capacity <= 5:
            raise ProtocolError(MALFORMED)
        if action == 0:
            if code != bytes(8):
                raise ProtocolError(MALFORMED)
            if len(self.rooms) >= self.limits.max_rooms:
                raise ProtocolError(BUSY)
            while True:
                code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(8)).encode("ascii")
                if code not in self.rooms:
                    break
            room = Room(code, activity, capacity, build, rules, time.monotonic())
            self.rooms[code] = room
            peer.id = 1
        else:
            if any(c not in CODE_ALPHABET.encode("ascii") for c in code):
                raise ProtocolError(MALFORMED)
            room = self.rooms.get(code)
            if room is None:
                raise ProtocolError(NO_ROOM)
            if time.monotonic() - room.created >= self.limits.code_ttl:
                raise ProtocolError(EXPIRED)
            if room.build != build:
                raise ProtocolError(BUILD)
            if room.rules != rules:
                raise ProtocolError(RULES)
            if room.activity != activity:
                raise ProtocolError(ACTIVITY)
            if room.capacity != capacity:
                raise ProtocolError(CAPACITY)
            if len(room.peers) >= room.capacity:
                raise ProtocolError(FULL)
            if room.next_id > 65535:
                raise ProtocolError(BUSY)
            peer.id = room.next_id
            room.next_id += 1
        peer.room = room
        peer.send(WELCOME, struct.pack("!HH", peer.id, 1) + code)
        for other in room.peers.values():
            peer.send(PEER_JOIN, struct.pack("!H", other.id))
            if other.advert is not None:
                peer.send(ADVERT, struct.pack("!H", other.id) + other.advert)
            other.send(PEER_JOIN, struct.pack("!H", peer.id))
        room.peers[peer.id] = peer

    def message(self, peer: Peer, kind: int, payload: bytes):
        room = peer.room
        if room is None:
            raise ProtocolError(MALFORMED)
        if kind == ADVERT:
            if (len(payload) != 27 or payload[0] > 1
                    or payload[1] not in (0, 1, 2, 3, 255) or payload[2] > 1):
                raise ProtocolError(MALFORMED)
            peer.advert = payload
            for other in room.peers.values():
                if other is not peer:
                    other.send(ADVERT, struct.pack("!H", peer.id) + payload)
        elif kind == DATA:
            if not 3 <= len(payload) <= 162:
                raise ProtocolError(MALFORMED)
            dest, = struct.unpack("!H", payload[:2])
            other = room.peers.get(dest)
            if other is peer:
                raise ProtocolError(MALFORMED)
            if other is None or other.closing:
                # A sender can already have DATA in flight when PEER_LEFT
                # reaches it. IDs never repeat in this room, so an issued
                # guest ID is an unambiguous stale destination. Discard that
                # DATA without turning a normal guest departure into host
                # failure. Never-issued IDs still indicate invalid traffic.
                if 2 <= dest < room.next_id:
                    return
                raise ProtocolError(MALFORMED)
            other.send(DATA, struct.pack("!H", peer.id) + payload[2:])
        elif kind == PING and not payload:
            peer.send(PONG)
        elif kind == PONG and not payload:
            pass
        else:
            raise ProtocolError(MALFORMED)

    async def heartbeat(self, peer: Peer):
        while not peer.closing:
            await asyncio.sleep(self.limits.heartbeat_interval)
            if time.monotonic() - peer.last_rx >= self.limits.idle_timeout:
                await peer.close(TIMEOUT)
                return
            peer.send(PING)

    async def detach(self, peer: Peer):
        room = peer.room
        peer.room = None
        if room is None or peer.id not in room.peers:
            return
        del room.peers[peer.id]
        if peer.id == 1:
            self.rooms.pop(room.code, None)
            others = list(room.peers.values())
            room.peers.clear()
            await asyncio.gather(*(other.close(HOST_LEFT) for other in others))
        else:
            for other in room.peers.values():
                other.send(PEER_LEFT, struct.pack("!H", peer.id))

    async def handle(self, reader, writer):
        address = writer.get_extra_info("peername")
        ip = str(address[0]) if address else "unknown"
        peer = Peer(self, reader, writer)
        admitted = False
        monitor = None
        reason = None
        transport_ready = self.ssl_context is None
        try:
            self.admit_ip(ip)
            self.peers.add(peer)
            self.ip_connections[ip] = self.ip_connections.get(ip, 0) + 1
            admitted = True
            if self.ssl_context is not None:
                await writer.start_tls(self.ssl_context,
                                       ssl_handshake_timeout=self.limits.hello_timeout)
                transport_ready = True
            kind, payload = await asyncio.wait_for(read_frame(reader), self.limits.hello_timeout)
            if kind != HELLO:
                raise ProtocolError(MALFORMED)
            self.hello(peer, payload)
            peer.last_rx = time.monotonic()
            monitor = asyncio.create_task(self.heartbeat(peer))
            while not peer.closing:
                kind, payload = await asyncio.wait_for(read_frame(reader), self.limits.idle_timeout)
                peer.accept_message()
                if kind == LEAVE and not payload:
                    break
                self.message(peer, kind, payload)
        except ProtocolError as exc:
            reason = exc.reason
        except asyncio.TimeoutError:
            reason = TIMEOUT
        except (asyncio.IncompleteReadError, ConnectionError, OSError):
            pass
        finally:
            if monitor:
                monitor.cancel()
                await asyncio.gather(monitor, return_exceptions=True)
            await self.detach(peer)
            await peer.close(reason if transport_ready else None)
            if admitted:
                self.peers.discard(peer)
                self.ip_connections[ip] -= 1
                if not self.ip_connections[ip]:
                    del self.ip_connections[ip]


def tls_context(cert, key):
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(cert, key)
    return context


async def main_async(args):
    relay = Relay()
    address = await relay.start(args.host, args.port,
                                ssl_context=tls_context(args.cert, args.key) if args.cert else None)
    print(f"Emerald private relay listening on {address[0]}:{address[1]} "
          f"({'TLS' if args.cert else 'insecure loopback development'})", flush=True)
    try:
        async with relay.server:
            await relay.server.serve_forever()
    finally:
        await relay.stop()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=24873)
    parser.add_argument("--cert")
    parser.add_argument("--key")
    parser.add_argument("--insecure-loopback", action="store_true",
                        help="development only: plaintext, restricted to an explicit loopback IP")
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error("port must be between 0 and 65535")
    if args.insecure_loopback:
        try:
            loopback = ipaddress.ip_address(args.host).is_loopback
        except ValueError:
            loopback = False
        if not loopback or args.cert or args.key:
            parser.error("insecure mode requires a loopback IP and no TLS arguments")
    elif not args.cert or not args.key:
        parser.error("--cert and --key are required (or explicit --insecure-loopback for development)")
    try:
        asyncio.run(main_async(args))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
