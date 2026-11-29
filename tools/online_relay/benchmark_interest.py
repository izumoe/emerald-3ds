#!/usr/bin/env python3
"""Measure spatial-interest CPU only; this is not a network/TLS load test."""
import argparse
import asyncio
import json
import struct
import time

from relay import Limits, OVERWORLD, PRESENCE_VIEW, Peer, Relay, Room


class SimulatedPeer:
    def __init__(self, room, peer_id):
        self.room, self.id = room, peer_id
        self.closing = False
        self.position = self.bin_key = None
        self.presence = None
        self.presence_sequence = 0
        self.interest = set()
        self.interest_order = ()
        self.interest_sequences = {}
        self.pending_presence = {}
        self.presence_batch = None
        self.out = asyncio.Queue(256)
        self.controls = self.updates = 0

    def send(self, kind, payload=b""):
        self.controls += 1
        Peer.send(self, kind, payload)

    def send_presence(self, source, snapshot):
        self.updates += 1
        Peer.send_presence(self, source, snapshot)

    def discard_presence(self, source):
        Peer.discard_presence(self, source)

    def flush(self):
        size = 0
        while not self.out.empty():
            data = self.out.get_nowait()
            if isinstance(data, dict):
                size += len(Peer.encode_presence(self, data))
            else:
                size += len(data)
            self.out.task_done()
        self.presence_batch = None
        return size


def benchmark(players, ticks, layout):
    relay = Relay(Limits(world_capacity=players, max_connections=players))
    room = Room(b"BENCHAAA", OVERWORLD, players, bytes(32), 0, time.monotonic())
    relay.rooms[room.code] = room
    coords = {}
    for peer_id in range(1, players+1):
        peer = SimulatedPeer(room, peer_id)
        room.peers[peer_id] = peer
        i = peer_id-1
        if layout == "clustered":
            x, y = (i % 64)*64, ((i // 64) % 64)*64
        else:
            x, y = (i % 100)*8*256, (i // 100)*8*256
        coords[peer_id] = (x, y)
        relay.index_presence(peer, 0, 1, x, y, 1)
    timings, checks, encoding, emitted = [], [], [], []
    warmup = 5
    for tick in range(1, warmup+ticks+1):
        for peer_id, peer in room.peers.items():
            x, y = coords[peer_id]
            x += (tick % 2)*32
            peer.presence_sequence = tick
            peer.presence = struct.pack("!IBBBBiiBBBB", tick, 0, 1, 3, 2, x, y, 0, 1, 1, 0)
            peer.presence_entry = struct.pack("!H", peer_id) + peer.presence
            relay.index_presence(peer, 0, 1, x, y, 1)
        before = relay.interest_candidate_checks
        start = time.perf_counter()
        relay.update_interest(shard=True)
        timings.append(round((time.perf_counter()-start)*1000, 2))
        checks.append(relay.interest_candidate_checks-before)
        assert all(len(p.interest) <= PRESENCE_VIEW for p in room.peers.values())
        assert all(len(p.pending_presence) <= PRESENCE_VIEW for p in room.peers.values())
        assert checks[-1] <= players*relay.limits.max_candidates
        start = time.perf_counter()
        emitted.append(sum(peer.flush() for peer in room.peers.values()))
        encoding.append(round((time.perf_counter()-start)*1000, 2))
    selected = sum(len(p.interest) for p in room.peers.values())
    return {"layout": layout, "simulated_players": players, "ticks": ticks,
            "warmup_ticks": warmup, "warmup_interest_ms": timings[:warmup],
            "steady_interest_tick_ms": timings[warmup:],
            "steady_encoding_ms": encoding[warmup:],
            "steady_total_CPU_ms": [round(a+b, 2) for a, b in zip(timings[warmup:], encoding[warmup:])],
            "steady_emitted_bytes_per_tick": emitted[warmup:],
            "candidate_checks_per_tick": checks[warmup:],
            "candidate_budget_per_player": relay.limits.max_candidates,
            "view_limit": PRESENCE_VIEW, "selected_last_tick": selected,
            "estimated_snapshot_payload_MB_per_second_at_5Hz": round(selected*22*5/1_000_000, 3),
            "membership_hz": 1, "state_hz": 5,
            "scope": "in-memory interest, real peer queueing and batch encoding only; no sockets, TLS, rendering or device test"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--players", type=int, default=5000)
    parser.add_argument("--ticks", type=int, default=3)
    args = parser.parse_args()
    if not 1 <= args.players <= 65000 or not 1 <= args.ticks <= 100:
        parser.error("players1..65000; ticks1..100")
    print(json.dumps([benchmark(args.players, args.ticks, layout)
                      for layout in ("clustered", "spread")], indent=2))
