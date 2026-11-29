#!/usr/bin/env python3
"""Render an isolated bridge study over the normal game scene on the host."""
import argparse
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def render(case, pack, relief, output, at=None, yaw=35, pitch=40, distance=11):
    patch = json.loads((HERE / (case + '.json')).read_text())
    x, y, width, height = patch['model_rect']
    path = ROOT / '3ds_port/experiments/victory_road_levels/render_bridge_prototype.py'
    spec = importlib.util.spec_from_file_location('victory_bridge_render', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.LAYOUT = patch['layout']

    def footprint(triangle):
        cx = sum(p[0] for p in triangle) / 3
        h = sum(p[1] for p in triangle) / 3
        cz = sum(p[2] for p in triangle) / 3
        return x <= cx < x + width and y <= cz < y + height and abs(h) < 0.01

    module.footprint = footprint
    if at is None:
        at = (13, 36) if case == 'entrance' else (25, 10)
    module.run(pack, relief, output, at, yaw, pitch, distance)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('case', choices=('entrance', 'basement', 'basement-one-tile'))
    ap.add_argument('--pack', type=Path, required=True)
    ap.add_argument('--relief', type=Path, required=True)
    ap.add_argument('--output', type=Path, required=True)
    ap.add_argument('--at', help='camera target x,y')
    ap.add_argument('--yaw', type=float, default=35)
    ap.add_argument('--pitch', type=float, default=40)
    ap.add_argument('--distance', type=float, default=11)
    a = ap.parse_args()
    at = tuple(map(int, a.at.split(','))) if a.at else None
    render(a.case, a.pack, a.relief, a.output, at, a.yaw, a.pitch, a.distance)
