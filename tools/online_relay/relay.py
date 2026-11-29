#!/usr/bin/env python3
"""Private relay reference; v2 worlds advertise profiles as unavailable."""
from __future__ import annotations

import argparse
import asyncio
from collections import deque
from dataclasses import dataclass, field
import ipaddress
import math
import secrets
import socket
import ssl
import struct
import time

VERSION = 1
BODY_MAX = 256
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
HELLO, WELCOME, PEER_JOIN, ADVERT, DATA, PEER_LEFT, ERROR, PING, PONG, LEAVE = range(1, 11)
PRESENCE = 11
PRESENCE_BATCH = 12
PROFILE_CAPS = 13
OVERWORLD = 7
PRESENCE_VIEW = 40
PRESENCE_BATCH_MAX = 11
PRESENCE_COORD_MAX = 65535 * 256
MALFORMED, VERSION_ERROR, NO_ROOM, FULL, BUILD, RULES, ACTIVITY, RATE, TIMEOUT, HOST_LEFT, BUSY, EXPIRED, CAPACITY = range(1, 14)


class ProtocolError(Exception):
    def __init__(self, reason: int):
        self.reason = reason


class RelayListener:
    """Listener whose TCP admission runs before constructing a TLS transport."""
    def __init__(self, relay, sock):
        self.sockets = [sock]
        self.task = asyncio.create_task(relay.accept_loop(sock))

    def close(self):
        self.sockets[0].close()
        self.task.cancel()

    async def wait_closed(self):
        await asyncio.gather(self.task, return_exceptions=True)

    async def serve_forever(self):
        await self.task

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        self.close()
        await self.wait_closed()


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
    max_connections: int = 5000
    max_rooms: int = 128
    max_connections_per_ip: int = 16
    max_ip_buckets: int = 8192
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
    world_capacity: int = 5000
    interest_hz: float = 5.0
    interest_radius_tiles: int = 24
    spatial_bin_tiles: int = 16
    candidates_per_bin: int = 64
    max_candidates: int = 256
    membership_hz: float = 1.0


class SpatialBucket:
    """Dense bins retain O(1) insertion/removal and bounded query sampling."""
    def __init__(self):
        self.ids: list[int] = []
        self.slots: dict[int, int] = {}

    def add(self, peer_id):
        if peer_id not in self.slots:
            self.slots[peer_id] = len(self.ids)
            self.ids.append(peer_id)

    def remove(self, peer_id):
        index = self.slots.pop(peer_id)
        last = self.ids.pop()
        if index < len(self.ids):
            self.ids[index] = last
            self.slots[last] = index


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
    bins: dict[tuple[int, int, int, int], SpatialBucket] = field(default_factory=dict)
    interest_cursor: int = 0


class Peer:
    def __init__(self, relay: Relay, reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        self.relay, self.reader, self.writer = relay, reader, writer
        self.room: Room | None = None
        self.id = 0
        self.advert: bytes | None = None
        self.presence: bytes | None = None
        self.presence_entry: bytes | None = None
        self.presence_sequence: int | None = None
        self.position: tuple[int, int, int, int] | None = None
        self.bin_key: tuple[int, int, int, int] | None = None
        self.interest: set[int] = set()
        self.interest_order: tuple[int, ...] = ()
        self.interest_sequences: dict[int, int] = {}
        self.closing = False
        self.close_task: asyncio.Task | None = None
        self.out: asyncio.Queue[bytes | dict[int, bytes]] = asyncio.Queue(relay.limits.queue_frames)
        self.pending_presence: dict[int, dict[int, bytes]] = {}
        self.presence_batch: dict[int, bytes] | None = None
        self.last_rx = time.monotonic()
        self.tokens = relay.limits.message_burst
        self.token_time = self.last_rx
        self.writer_task = asyncio.create_task(self.write_loop())

    def send(self, kind: int, payload: bytes = b"") -> bool:
        if self.closing:
            return False
        try:
            # A reliable control is a barrier: future positions must not be
            # pulled ahead of a new peer's JOIN or a departed peer's LEFT.
            self.presence_batch = None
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
                taken = 1
                try:
                    packets = []
                    size = 0
                    while True:
                        if isinstance(data, dict):
                            if self.presence_batch is data:
                                self.presence_batch = None
                            encoded = self.encode_presence(data)
                        else:
                            encoded = data
                        if encoded:
                            packets.append(encoded)
                            size += len(encoded)
                        if taken >= 64 or size >= 16384 or self.out.empty():
                            break
                        data = self.out.get_nowait()
                        taken += 1
                    if packets:
                        # JOIN/LEFT controls also share this ordered write;
                        # dense interest churn must not create one TLS record
                        # and drain task for every five-byte notification.
                        self.writer.write(b"".join(packets))
                        async with asyncio.timeout(self.relay.limits.drain_timeout):
                            await self.writer.drain()
                finally:
                    for _ in range(taken):
                        self.out.task_done()
                if not self.out.empty():
                    await asyncio.sleep(0)
        except (ConnectionError, OSError, asyncio.TimeoutError):
            self.writer.close()

    def send_presence(self, source: int, snapshot: bytes) -> bool:
        if self.closing:
            return False
        self.discard_presence(source)
        # Internal callers reuse a source's pre-encoded22-byte entry across
        # every observer instead of packing its ID up to40 times per tick.
        entry = struct.pack("!H", source) + snapshot if len(snapshot) == 20 else snapshot
        try:
            if self.presence_batch is None:
                batch = {}
                self.out.put_nowait(batch)
                self.presence_batch = batch
            self.presence_batch[source] = entry
            self.pending_presence[source] = self.presence_batch
            return True
        except asyncio.QueueFull:
            self.writer.close()
            return False

    def discard_presence(self, source):
        previous = self.pending_presence.pop(source, None)
        if previous is not None:
            previous.pop(source, None)

    def encode_presence(self, data):
        entries = list(data.values())
        for source in data:
            del self.pending_presence[source]
        data.clear()
        packets = []
        for first in range(0, len(entries), PRESENCE_BATCH_MAX):
            chunk = entries[first:first+PRESENCE_BATCH_MAX]
            packets.append(frame(PRESENCE_BATCH, bytes([len(chunk)]) + b"".join(chunk)))
        return b"".join(packets)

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
        self.server: RelayListener | None = None
        self.pending_handshakes: set[asyncio.Task] = set()
        self.ssl_context: ssl.SSLContext | None = None
        self.interest_task: asyncio.Task | None = None
        self.interest_candidate_checks = 0
        reach = math.ceil(self.limits.interest_radius_tiles / self.limits.spatial_bin_tiles)
        self.spatial_offsets = sorted(((dx, dy) for dx in range(-reach, reach+1)
                                       for dy in range(-reach, reach+1)),
                                      key=lambda p: (p[0]*p[0]+p[1]*p[1], p[0], p[1]))

    async def start(self, host="127.0.0.1", port=0, *, ssl_context=None):
        self.ssl_context = ssl_context
        # Admit and count connections before the TLS handshake allocates its
        # state. Incomplete TLS handshakes share the same connection limits.
        family, socktype, protocol, _, address = socket.getaddrinfo(
            host, port, type=socket.SOCK_STREAM, flags=socket.AI_PASSIVE)[0]
        sock = socket.socket(family, socktype, protocol)
        try:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind(address)
            sock.listen(64)
            sock.setblocking(False)
        except BaseException:
            sock.close()
            raise
        self.server = RelayListener(self, sock)
        self.interest_task = asyncio.create_task(self.interest_loop())
        return self.server.sockets[0].getsockname()

    async def stop(self):
        if self.server:
            self.server.close()
        if self.interest_task:
            self.interest_task.cancel()
            await asyncio.gather(self.interest_task, return_exceptions=True)
            self.interest_task = None
        for task in list(self.pending_handshakes):
            task.cancel()
        # Python 3.12's Server.wait_closed waits for existing transports too;
        # close our peers before awaiting it, including pending TLS handshakes.
        await asyncio.gather(*(p.close() for p in list(self.peers)))
        if self.tasks:
            await asyncio.gather(*list(self.tasks), return_exceptions=True)
        if self.server:
            await self.server.wait_closed()

    async def accept_loop(self, listener):
        loop = asyncio.get_running_loop()
        while True:
            sock, address = await loop.sock_accept(listener)
            ip = str(address[0])
            try:
                if len(self.tasks) >= self.limits.max_connections:
                    raise ProtocolError(BUSY)
                self.admit_ip(ip)
            except ProtocolError as exc:
                if self.ssl_context is None:
                    try:
                        sock.send(frame(ERROR, bytes([exc.reason])))
                    except OSError:
                        pass
                sock.close()
                continue
            self.ip_connections[ip] = self.ip_connections.get(ip, 0) + 1
            task = asyncio.create_task(self.accept_socket(sock, ip))
            self.tasks.add(task)
            self.pending_handshakes.add(task)
            task.add_done_callback(self.tasks.discard)

    async def accept_socket(self, sock, ip):
        loop = asyncio.get_running_loop()
        connected = loop.create_future()
        handling = False
        def protocol_factory():
            reader = asyncio.StreamReader(limit=BODY_MAX * 2, loop=loop)
            return asyncio.StreamReaderProtocol(
                reader, lambda r, w: connected.set_result((r, w)), loop=loop)
        try:
            # The TLS protocol owns the socket before its first read. Unlike
            # upgrading an already-reading plaintext stream, this also works
            # when uvloop immediately receives the client's TLS ClientHello.
            await loop.connect_accepted_socket(
                protocol_factory, sock, ssl=self.ssl_context,
                **({"ssl_handshake_timeout": self.limits.hello_timeout}
                   if self.ssl_context is not None else {}))
            reader, writer = await connected
            self.pending_handshakes.discard(asyncio.current_task())
            handling = True
            await self.handle(reader, writer, pre_admitted=True)
        except (ConnectionError, OSError, asyncio.TimeoutError):
            pass
        finally:
            self.pending_handshakes.discard(asyncio.current_task())
            if not handling:
                self.ip_connections[ip] -= 1
                if not self.ip_connections[ip]:
                    del self.ip_connections[ip]
                sock.close()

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
        if version != VERSION and not (version == 2 and activity == OVERWORLD):
            raise ProtocolError(VERSION_ERROR)
        if action not in (0, 1) or activity > OVERWORLD:
            raise ProtocolError(MALFORMED)
        if ((activity == OVERWORLD and capacity != PRESENCE_VIEW)
                or (activity != OVERWORLD and not 2 <= capacity <= 5)):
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
            room = Room(code, activity, self.limits.world_capacity if activity == OVERWORLD else capacity,
                        build, rules, time.monotonic())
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
            if room.activity != OVERWORLD and room.capacity != capacity:
                raise ProtocolError(CAPACITY)
            if len(room.peers) >= room.capacity:
                raise ProtocolError(FULL)
            if room.next_id > 65535:
                raise ProtocolError(BUSY)
            peer.id = room.next_id
            room.next_id += 1
        peer.room = room
        peer.send(WELCOME, struct.pack("!HH", peer.id, 1) + code)
        if room.activity == OVERWORLD:
            if version == 2:
                # Profiles belong to the durable Go backend. Negotiate the
                # extension explicitly so new games can still explore here
                # without sending any credentials to this reference server.
                peer.send(PROFILE_CAPS, b"\x01\x00")
            room.peers[peer.id] = peer
            return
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
        if room.activity == OVERWORLD and kind in (ADVERT, DATA):
            raise ProtocolError(ACTIVITY)
        if room.activity != OVERWORLD and kind == PRESENCE:
            raise ProtocolError(ACTIVITY)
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
        elif kind == PRESENCE:
            if len(payload) != 20:
                raise ProtocolError(MALFORMED)
            sequence, group, number, elevation, facing, x, y, avatar, motion, visible, reserved = struct.unpack("!IBBBBiiBBBB", payload)
            if (elevation > 15 or not 1 <= facing <= 4
                    or not -PRESENCE_COORD_MAX <= x <= PRESENCE_COORD_MAX
                    or not -PRESENCE_COORD_MAX <= y <= PRESENCE_COORD_MAX
                    or avatar > 1 or motion > 4 or visible > 1 or reserved != 0):
                raise ProtocolError(MALFORMED)
            if peer.presence_sequence is not None:
                difference = (sequence - peer.presence_sequence) & 0xffffffff
                if difference == 0 or difference >= 0x80000000:
                    return
            peer.presence_sequence = sequence
            peer.presence = payload
            peer.presence_entry = struct.pack("!H", peer.id) + payload
            self.index_presence(peer, group, number, x, y, visible)
        elif kind == PING and not payload:
            peer.send(PONG)
        elif kind == PONG and not payload:
            pass
        else:
            raise ProtocolError(MALFORMED)

    def remove_from_bin(self, peer):
        room = peer.room
        if room is not None and peer.bin_key is not None:
            bucket = room.bins.get(peer.bin_key)
            if bucket is not None:
                bucket.remove(peer.id)
                if not bucket.ids:
                    del room.bins[peer.bin_key]
        peer.bin_key = None

    def index_presence(self, peer, group, number, x, y, visible):
        unit = self.limits.spatial_bin_tiles * 256
        key = (group, number, x // unit, y // unit) if visible else None
        if key != peer.bin_key:
            self.remove_from_bin(peer)
            if key is not None:
                peer.room.bins.setdefault(key, SpatialBucket()).add(peer.id)
                peer.bin_key = key
        peer.position = (group, number, x, y) if visible else None

    def nearby(self, peer):
        if peer.position is None:
            return set()
        room = peer.room
        group, number, x, y = peer.position
        unit = self.limits.spatial_bin_tiles * 256
        radius = self.limits.interest_radius_tiles * 256
        cx, cy = x // unit, y // unit
        candidates = []
        considered = 0
        for offset_x, offset_y in self.spatial_offsets:
            bx, by = cx + offset_x, cy + offset_y
            bucket = room.bins.get((group, number, bx, by))
            if bucket is None:
                continue
            dx = max(bx * unit - x, 0, x - (bx + 1) * unit)
            dy = max(by * unit - y, 0, y - (by + 1) * unit)
            if dx*dx + dy*dy > radius*radius:
                continue
            # A stable window gives dense bins bounded query cost rather than
            # scanning thousands of occupants for every observer.
            start = (peer.id * 0x9e3779b1) % len(bucket.ids)
            count = min(len(bucket.ids), self.limits.candidates_per_bin,
                        self.limits.max_candidates - considered)
            for offset in range(count):
                other_id = bucket.ids[(start + offset) % len(bucket.ids)]
                considered += 1
                if other_id == peer.id:
                    continue
                other = room.peers.get(other_id)
                if other is None or other.closing or other.position is None:
                    continue
                ox, oy = other.position[2], other.position[3]
                distance = (ox - x) ** 2 + (oy - y) ** 2
                if distance <= radius * radius:
                    candidates.append((distance, other_id))
            if considered >= self.limits.max_candidates:
                break
        self.interest_candidate_checks += considered
        candidates.sort()
        return {entry[1] for entry in candidates[:PRESENCE_VIEW]}

    def update_interest(self, *, shard=False):
        for room in list(self.rooms.values()):
            if room.activity != OVERWORLD:
                continue
            peers = list(room.peers.values())
            if shard and peers:
                phases = max(1, math.ceil(self.limits.interest_hz / self.limits.membership_hz))
                count = math.ceil(len(peers) / phases)
                start = room.interest_cursor % len(peers)
                recalculate = {peers[(start+i) % len(peers)].id for i in range(count)}
                room.interest_cursor = (start+count) % len(peers)
            else:
                recalculate = {peer.id for peer in peers}
            for peer in peers:
                if peer.closing:
                    continue
                if peer.id in recalculate:
                    selected = self.nearby(peer)
                    if selected != peer.interest:
                        for source in sorted(peer.interest - selected):
                            peer.discard_presence(source)
                            peer.send(PEER_LEFT, struct.pack("!H", source))
                            peer.interest_sequences.pop(source, None)
                        for source in sorted(selected - peer.interest):
                            peer.send(PEER_JOIN, struct.pack("!H", source))
                        peer.interest = selected
                        peer.interest_order = tuple(sorted(selected))
                for source in peer.interest_order:
                    other = room.peers[source]
                    if peer.interest_sequences.get(source) != other.presence_sequence:
                        peer.send_presence(source, other.presence_entry)
                        peer.interest_sequences[source] = other.presence_sequence

    async def interest_loop(self):
        next_tick = time.monotonic()
        period = 1.0 / self.limits.interest_hz
        while True:
            next_tick += period
            await asyncio.sleep(max(0, next_tick-time.monotonic()))
            self.update_interest(shard=True)
            if time.monotonic() > next_tick + period:
                next_tick = time.monotonic()

    async def heartbeat(self, peer: Peer):
        while not peer.closing:
            await asyncio.sleep(self.limits.heartbeat_interval)
            if time.monotonic() - peer.last_rx >= self.limits.idle_timeout:
                await peer.close(TIMEOUT)
                return
            peer.send(PING)

    async def detach(self, peer: Peer):
        room = peer.room
        self.remove_from_bin(peer)
        peer.room = None
        if room is None or peer.id not in room.peers:
            return
        del room.peers[peer.id]
        if room.activity == OVERWORLD:
            for other in room.peers.values():
                if peer.id in other.interest:
                    other.discard_presence(peer.id)
                    other.interest.discard(peer.id)
                    other.interest_order = tuple(sorted(other.interest))
                    other.interest_sequences.pop(peer.id, None)
                    other.send(PEER_LEFT, struct.pack("!H", peer.id))
            if not room.peers:
                self.rooms.pop(room.code, None)
            return
        if peer.id == 1:
            self.rooms.pop(room.code, None)
            others = list(room.peers.values())
            room.peers.clear()
            await asyncio.gather(*(other.close(HOST_LEFT) for other in others))
        else:
            for other in room.peers.values():
                other.discard_presence(peer.id)
                other.send(PEER_LEFT, struct.pack("!H", peer.id))

    async def handle(self, reader, writer, *, pre_admitted=False):
        address = writer.get_extra_info("peername")
        ip = str(address[0]) if address else "unknown"
        peer = Peer(self, reader, writer)
        admitted = False
        monitor = None
        reason = None
        transport_ready = pre_admitted or self.ssl_context is None
        try:
            if not pre_admitted:
                self.admit_ip(ip)
            self.peers.add(peer)
            if not pre_admitted:
                self.ip_connections[ip] = self.ip_connections.get(ip, 0) + 1
            admitted = True
            if self.ssl_context is not None and not pre_admitted:
                await writer.start_tls(self.ssl_context,
                                       ssl_handshake_timeout=self.limits.hello_timeout)
                transport_ready = True
            async with asyncio.timeout(self.limits.hello_timeout):
                kind, payload = await read_frame(reader)
            if kind != HELLO:
                raise ProtocolError(MALFORMED)
            self.hello(peer, payload)
            peer.last_rx = time.monotonic()
            monitor = asyncio.create_task(self.heartbeat(peer))
            while not peer.closing:
                async with asyncio.timeout(self.limits.idle_timeout):
                    kind, payload = await read_frame(reader)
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
            if admitted:
                self.peers.discard(peer)
                self.ip_connections[ip] -= 1
                if not self.ip_connections[ip]:
                    del self.ip_connections[ip]
            await peer.close(reason if transport_ready else None)


def tls_context(cert, key):
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(cert, key)
    return context


async def main_async(args):
    relay = Relay(Limits(max_connections=args.max_connections,
                         world_capacity=args.world_capacity,
                         interest_hz=args.interest_hz,
                         max_connections_per_ip=args.max_connections_per_ip,
                         attempts_per_minute=args.connection_attempts_per_minute,
                         max_ip_buckets=args.max_ip_buckets))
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
    parser.add_argument("--max-connections", type=int, default=5000)
    parser.add_argument("--world-capacity", type=int, default=5000)
    parser.add_argument("--interest-hz", type=float, default=5.0)
    parser.add_argument("--max-connections-per-ip", type=int, default=16)
    parser.add_argument("--connection-attempts-per-minute", type=int, default=60)
    parser.add_argument("--max-ip-buckets", type=int, default=8192)
    parser.add_argument("--event-loop", choices=("stdlib", "uvloop"), default="stdlib",
                        help="stdlib by default; uvloop requires the optional server dependency")
    parser.add_argument("--insecure-loopback", action="store_true",
                        help="development only: plaintext, restricted to an explicit loopback IP")
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error("port must be between 0 and 65535")
    if not 1 <= args.max_connections <= 65000 or not 1 <= args.world_capacity <= 65000:
        parser.error("connection and world capacity must be between 1 and 65000")
    if not math.isfinite(args.interest_hz) or not 1 <= args.interest_hz <= 10:
        parser.error("interest-hz must be between 1 and 10")
    if not all(1 <= value <= 65000 for value in
               (args.max_connections_per_ip, args.connection_attempts_per_minute, args.max_ip_buckets)):
        parser.error("IP admission limits must be between 1 and 65000")
    if args.insecure_loopback:
        try:
            loopback = ipaddress.ip_address(args.host).is_loopback
        except ValueError:
            loopback = False
        if not loopback or args.cert or args.key:
            parser.error("insecure mode requires a loopback IP and no TLS arguments")
    elif not args.cert or not args.key:
        parser.error("--cert and --key are required (or explicit --insecure-loopback for development)")
    runner = asyncio.run
    if args.event_loop == "uvloop":
        try:
            import uvloop
        except ImportError:
            parser.error("uvloop is not installed; install requirements-uvloop.txt or choose --event-loop stdlib")
        runner = uvloop.run
    try:
        runner(main_async(args))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
