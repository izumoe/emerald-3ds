#!/usr/bin/env python3
"""Build an isolated, physically aligned B1F crossing for host review.

This is still a study pack: the building output contains only one model, so
it must not replace the game's complete pack. The original map/elevation
and every relief cell touched by the manual pass are checked first.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
GAME = ROOT / 'build/production'
sys.path[:0] = [str(GAME / '3ds_port/scripts'), str(ROOT / '3ds_port/scripts')]
import gen_voxel_buildings as gen
import voxel_relief_fixes as vf
import build_preview as baseline

LAYOUT = 'LAYOUT_VICTORY_ROAD_B1F'

def build(pack, relief):
    baseline.check_outputs(pack, relief)
    import voxel_victory_bridge as physical
    entries=json.loads((GAME/'data/layouts/layouts.json').read_text())['layouts']
    lid=next(i+1 for i,e in enumerate(entries) if e['id']==LAYOUT)
    terrain=vf.parse((GAME/'3ds_port/romfs/voxel/relief.bin').read_bytes())
    patch,_=physical.reviewed_crossing()
    cells=terrain['layouts'][lid]['cells']
    already_applied=all(
        cells.get(tuple(map(int,key.split(',')))) == change['after']['grid']
        and terrain['cuts'].get((lid,*map(int,key.split(',')))) == change['after']['cut']
        for key,change in patch['cells'].items())
    if already_applied:
        physical.blend_depths(terrain,lid)
    else:
        # Also works against an unmodified pack, rejecting an altered source.
        physical.apply_relief(terrain)
    # Use the exact model and gated deck rows used by the normal generator.
    model=physical.build_model()
    gen.voxel_bridge.deck_table=lambda:[]
    gen.voxel_fortree.deck_table=lambda:[]
    gen.specs.mossdeep_gym_decks=lambda:[]
    gen.export([model],str(pack))
    relief.write_bytes(vf.pack(terrain))
    print(f'Physical B1F: {len(physical.deck_table())} deck cells, {len(terrain["depths"])} depth overrides')
    print('ISOLATED STUDY ONLY: the model output is not the complete game pack.')


if __name__ == '__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--pack',type=Path,required=True)
    ap.add_argument('--relief',type=Path,required=True)
    args=ap.parse_args()
    build(args.pack,args.relief)
