#!/usr/bin/env python3
"""Host preview with the story-controlled cave tiles set open or closed.

Only the host dump's input is changed in memory. This does not alter a game
map, execute an event script, or simulate the game's save flags.
"""
from __future__ import annotations
import argparse
from contextlib import contextmanager
import os
from pathlib import Path
import sys
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[3]
GAME = ROOT / 'build/production'
sys.path.insert(0, str(GAME / '3ds_port/scripts'))
import voxel_engine_view as ev
import voxel_story_cave_mouth as cave


def closed_tiles():
    result = {}
    for config in cave.STYLES.values():
        if 'closed_tiles' not in config:
            continue
        for lid, x, y, _ in config['placed']:
            result[lid] = (x, y, *config['closed_tiles'])
    return result


@contextmanager
def painted_closed(layout):
    """Override the two metatiles in the host map reader and restore it."""
    x, y, upper, lower = closed_tiles()[layout]
    entry, _ = ev.layout_entry(layout)
    block_path = os.path.realpath(os.path.join(ev.vb.ROOT, entry['blockdata_filepath']))
    original = ev.vb.read_u16

    def read(path):
        data = original(path)
        if os.path.realpath(path) == block_path:
            data = list(data)
            for yy, tile in ((y, upper), (y + 1, lower)):
                index = yy * entry['width'] + x
                data[index] = (data[index] & ~0x3ff) | tile
        return data

    ev.vb.read_u16 = read
    try:
        yield
    finally:
        ev.vb.read_u16 = original


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--layout', choices=sorted(closed_tiles()), required=True)
    ap.add_argument('--at', required=True)
    ap.add_argument('--output', type=Path, required=True)
    ap.add_argument('--state', choices=('open', 'closed'), default='open')
    ap.add_argument('--pack', type=Path)
    ap.add_argument('--relief', type=Path)
    ap.add_argument('--yaw', type=float, default=35)
    ap.add_argument('--pitch', type=float, default=38)
    ap.add_argument('--dist', type=float, default=5)
    args = ap.parse_args()
    if args.pack:
        os.environ['VOXEL_BUILDINGS'] = str(args.pack.resolve())
    if args.relief:
        os.environ['VOXEL_RELIEF'] = str(args.relief.resolve())
    view = SimpleNamespace(layout=args.layout, at=args.at, out=str(args.output),
                           yaw=args.yaw, pitch=args.pitch, dist=args.dist, scale=2)
    if args.state == 'closed':
        with painted_closed(args.layout):
            ev.view(view)
    else:
        ev.view(view)


if __name__ == '__main__':
    main()
