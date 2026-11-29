#!/usr/bin/env python3
"""Compare the meaning of two generated terrain packs.

Cut records store indices into a per-file texture table, so a raw binary or
record comparison can report thousands of false changes after a table is
reordered. Resolve those indices to the tileset, metatile and mask first.

    python3 3ds_port/scripts/voxel_relief_diff.py OLD.bin NEW.bin \
      --layouts build/production/data/layouts/layouts.json --json /tmp/diff.json

This describes data changes; it does not decide whether a scene looks good or
whether a map crossing is traversable. Runtime seam lifts must be checked too.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
from pathlib import Path

import voxel_relief_fixes as relief


def variant_key(data, index, entries):
    """Describe the actual cut mask, independently of its numeric index."""
    if index == relief.NO_VARIANT:
        return None
    if not 0 <= index < len(data['variants']):
        raise ValueError(f'cut references absent variant {index}')
    layout, metatile, rows = data['variants'][index]
    if not 1 <= layout <= len(entries):
        raise ValueError(f'variant references absent layout {layout}')
    tileset_key = 'secondary_tileset' if metatile >= 512 else 'primary_tileset'
    tileset = entries[layout - 1][tileset_key]
    return tileset, metatile, tuple(rows)


def cut_key(data, record, entries):
    if record is None:
        return None
    return (variant_key(data, record[0], entries), *record[1:])


def bounds(points):
    if not points:
        return None
    return [min(p[0] for p in points), min(p[1] for p in points),
            max(p[0] for p in points), max(p[1] for p in points)]


def compare(old, new, entries):
    results = []
    layout_ids = sorted(set(old['layouts']) | set(new['layouts'])
                        | {k[0] for k in old['cuts']} | {k[0] for k in new['cuts']}
                        | {k[0] for k in old.get('depths', {})}
                        | {k[0] for k in new.get('depths', {})}
                        | {e[0] for e in old.get('edges', [])}
                        | {e[0] for e in new.get('edges', [])})
    for lid in layout_ids:
        if not 1 <= lid <= len(entries):
            raise ValueError(f'pack references absent layout {lid}')
        a = old['layouts'].get(lid)
        b = new['layouts'].get(lid)
        metadata = {}
        for key in ('w', 'h', 'base', 'belt', 'ease', 'level'):
            va = a.get(key) if a else None
            vb = b.get(key) if b else None
            if va != vb:
                metadata[key] = [va, vb]
        for key in ('drawn',):
            va = bool(a and a['flags'] & relief.DRAWN)
            vb = bool(b and b['flags'] & relief.DRAWN)
            if va != vb:
                metadata[key] = [va, vb]
        ac = a['cells'] if a else {}
        bc = b['cells'] if b else {}
        changed = []
        presence = []
        maximum = collections.Counter()
        for xy in set(ac) | set(bc):
            if ac.get(xy) == bc.get(xy):
                continue
            ga, gb = ac.get(xy, [0] * 25), bc.get(xy, [0] * 25)
            if ga == gb:
                presence.append(xy)
            else:
                changed.append(xy)
                maximum[max(abs(x - y) for x, y in zip(ga, gb))] += 1
        cut_cells = {key for key in set(old['cuts']) | set(new['cuts']) if key[0] == lid}
        raw = [key for key in cut_cells if old['cuts'].get(key) != new['cuts'].get(key)]
        semantic = [key for key in cut_cells
                    if cut_key(old, old['cuts'].get(key), entries)
                    != cut_key(new, new['cuts'].get(key), entries)]
        old_depth = {k: v for k, v in old.get('depths', {}).items() if k[0] == lid}
        new_depth = {k: v for k, v in new.get('depths', {}).items() if k[0] == lid}
        depth_changed = [k for k in set(old_depth) | set(new_depth)
                         if old_depth.get(k) != new_depth.get(k)]
        old_edges = [e for e in old.get('edges', []) if e[0] == lid]
        new_edges = [e for e in new.get('edges', []) if e[0] == lid]
        if metadata or changed or presence or raw or semantic or depth_changed or old_edges != new_edges:
            results.append({
                'layout': entries[lid - 1]['id'], 'layout_id': lid,
                'metadata': metadata,
                'height_changed_cells': len(changed),
                'height_changed_bounds': bounds(changed),
                'height_max_delta_histogram_px': dict(sorted(maximum.items())),
                'zero_cell_presence_changes': len(presence),
                'raw_cut_changes': len(raw), 'semantic_cut_changes': len(semantic),
                'semantic_cut_bounds': bounds([(k[1], k[2]) for k in semantic]),
                'explicit_depth_changes': len(depth_changed),
                'edge_records_changed': old_edges != new_edges,
            })
    return results


def main():
    root = Path(__file__).resolve().parents[2]
    default = root / 'data/layouts/layouts.json'
    if not default.exists():
        default = root / 'build/production/data/layouts/layouts.json'
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('old', type=Path)
    ap.add_argument('new', type=Path)
    ap.add_argument('--layouts', type=Path, default=default)
    ap.add_argument('--json', type=Path, help='write a machine-readable report')
    args = ap.parse_args()
    entries = json.loads(args.layouts.read_text(encoding='utf-8'))['layouts']
    old_bytes, new_bytes = args.old.read_bytes(), args.new.read_bytes()
    rows = compare(relief.parse(old_bytes), relief.parse(new_bytes), entries)
    report = {'old_sha256': hashlib.sha256(old_bytes).hexdigest(),
              'new_sha256': hashlib.sha256(new_bytes).hexdigest(), 'layouts': rows}
    for row in rows:
        print(f"{row['layout']}: {row['height_changed_cells']} height cells, "
              f"{row['semantic_cut_changes']} cut cells "
              f"({row['raw_cut_changes']} raw records), "
              f"{row['explicit_depth_changes']} independent depth cells")
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
