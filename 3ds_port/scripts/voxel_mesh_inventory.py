#!/usr/bin/env python3
"""Inventory authored voxel coverage by layout, without claiming visual completeness.

Reads the production game's layouts, map headers and collision, the packed
buildings and relief, and the human-maintained status table. The output is a
repeatable review queue, not a detector for every flat or missing object.

    python 3ds_port/scripts/voxel_mesh_inventory.py
    python 3ds_port/scripts/voxel_mesh_inventory.py --game-root PATH --out-dir PATH

The default input is build/production. That tree and its generated binaries
must already exist; this script does not build them or modify game data.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import struct
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STORY = (
    ("Petalburg Woods", ("LAYOUT_PETALBURG_WOODS",)),
    ("Granite Cave and Steven", ("LAYOUT_GRANITE_CAVE",)),
    ("Oceanic Museum", ("LAYOUT_SLATEPORT_CITY_OCEANIC_MUSEUM",)),
    ("Meteor Falls", ("LAYOUT_METEOR_FALLS",)),
    ("Mt. Chimney", ("LAYOUT_MT_CHIMNEY",)),
    ("Weather Institute", ("LAYOUT_ROUTE119_WEATHER_INSTITUTE",)),
    ("Mt. Pyre", ("LAYOUT_MT_PYRE",)),
    ("Magma Hideout", ("LAYOUT_MAGMA_HIDEOUT",)),
    ("Aqua Hideout", ("LAYOUT_AQUA_HIDEOUT",)),
    ("Mossdeep Space Center", ("LAYOUT_MOSSDEEP_CITY_SPACE_CENTER",)),
    ("Seafloor Cavern", ("LAYOUT_SEAFLOOR_CAVERN",)),
    ("Cave of Origin", ("LAYOUT_CAVE_OF_ORIGIN",)),
    ("Sky Pillar", ("LAYOUT_SKY_PILLAR",)),
    ("Victory Road", ("LAYOUT_VICTORY_ROAD",)),
)


def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for part in iter(lambda: f.read(1024 * 1024), b""):
            h.update(part)
    return h.hexdigest()


def status_rows(path):
    """Read only map tables; retain all shared-layout rows and their notes."""
    out = defaultdict(list)
    section = place = None
    in_table = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            section, place, in_table = line[3:].strip(), None, False
        elif line.startswith("### "):
            place, in_table = line[4:].strip(), False
        elif line.startswith("|"):
            cols = [x.strip() for x in line.strip().strip("|").split("|")]
            if cols == ["Area", "Layout", "Buildings", "Terrain", "Notes"]:
                in_table = True
            elif in_table and len(cols) == 5 and "`" in cols[1]:
                layout = cols[1].split("`")[1]
                out[layout].append({"section": section, "place": place or section,
                                    "area": cols[0], "buildings": cols[2],
                                    "terrain": cols[3], "notes": cols[4]})
        elif line.strip():
            in_table = False
    return out


def building_coverage(path):
    """Count placements and union of cells they can own across all states.

    Uses the VXB8/VXB9 header and model-cell ownership bytes. A union is not a
    simultaneous scene: story-dependent placements may be mutually exclusive.
    """
    b = path.read_bytes()
    if b[:4] not in (b"VXB8", b"VXB9"):
        raise ValueError(f"unsupported buildings format: {b[:4]!r}")
    npages, nmodels, npm, nplaces, hbytes, nmasks = struct.unpack_from("<6H", b, 4)
    _, nvar, ndecks = struct.unpack_from("<IHH", b, 16)
    nconds = struct.unpack_from("<H", b, 24)[0] if b[:4] == b"VXB9" else 0
    o = (28 if b[:4] == b"VXB9" else 24) + npages * 8
    models = [struct.unpack_from("<BBHIII", b, o + 16 * i) for i in range(nmodels)]
    o += nmodels * 16
    page_models = [struct.unpack_from("<HHhh", b, o + 8 * i) for i in range(npm)]
    o += npm * 8
    placements = [struct.unpack_from("<HHHHHHI", b, o + 16 * i) for i in range(nplaces)]
    o += nplaces * 16
    heights = b[o:o + hbytes]
    if len(heights) != hbytes:
        raise ValueError("truncated model ownership bytes")
    o += hbytes
    o += o & 1
    o += hbytes * 2 + nmasks * 32 + hbytes
    o += o & 1
    o += nvar * 6 + ndecks * 8
    conditional = {struct.unpack_from("<HHBB", b, o + 6 * i)[0] for i in range(nconds)}
    out = defaultdict(lambda: {"placements": 0, "conditional": 0, "cells": set()})
    for index, (layout, pm, x, y, _ground, _extra_count, _extra_first) in enumerate(placements):
        model = page_models[pm][0]
        w, h, _ground, _first, _count, height_at = models[model]
        if height_at + w * h > len(heights):
            raise ValueError(f"model {model}: ownership extends past table")
        row = out[layout]
        row["placements"] += 1
        row["conditional"] += index in conditional
        for dy in range(h):
            for dx in range(w):
                if heights[height_at + dy * w + dx] != 255:
                    row["cells"].add((x + dx, y + dy))
    return out, {"format": b[:4].decode(), "placements": nplaces,
                 "models": nmodels, "conditional_placements": nconds}


def relief_coverage(path):
    b = path.read_bytes()
    if b[:4] != b"VXL4":
        raise ValueError(f"unsupported relief format: {b[:4]!r}")
    count, side = struct.unpack_from("<HH", b, 4)
    if side != 5:
        raise ValueError(f"unexpected relief lattice side: {side}")
    result = {}
    for i in range(count):
        lid, n, w, h, off, base = struct.unpack_from("<HHHHIh", b, 8 + 14 * i)
        stride = 52 if w & 0x4000 else 27
        if off + n * stride > len(b):
            raise ValueError(f"layout {lid}: relief extends past file")
        result[lid] = {"cells": {(b[off + stride * j], b[off + stride * j + 1])
                                for j in range(n)}, "base": base}
    return result


def read_maps(root):
    out = defaultdict(list)
    for path in sorted((root / "data/maps").glob("*/map.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("layout"):
            out[data["layout"]].append(data)
    return out


def esc(value):
    return str(value).replace("|", "\\|").replace("\n", " ")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--game-root", type=Path, default=ROOT / "build/production",
                    help="full game source tree and generated 3ds_port/romfs")
    ap.add_argument("--out-dir", type=Path, default=ROOT / "3ds_port/docs")
    ap.add_argument("--coordinate-limit", type=int, default=100,
                    help="maximum candidate coordinates per layout in the CSV (0: all; default: 100)")
    args = ap.parse_args()
    if args.coordinate_limit < 0:
        ap.error("--coordinate-limit must be nonnegative")
    game = args.game_root.resolve()
    layouts_path = game / "data/layouts/layouts.json"
    buildings_path = game / "3ds_port/romfs/voxel/buildings.bin"
    relief_path = game / "3ds_port/romfs/voxel/relief.bin"
    for p in (layouts_path, buildings_path, relief_path, game / "data/maps"):
        if not p.exists():
            ap.error(f"missing {p}; provide a built game tree via --game-root")

    layouts = json.loads(layouts_path.read_text(encoding="utf-8"))["layouts"]
    maps = read_maps(game)
    statuses = status_rows(ROOT / "docs/VOXEL_STATUS.md")
    buildings, bmeta = building_coverage(buildings_path)
    relief = relief_coverage(relief_path)
    rows = []
    for index, entry in enumerate(layouts, 1):
        lid = entry["id"]
        records = statuses.get(lid, [])
        b = buildings.get(index, {"placements": 0, "conditional": 0, "cells": set()})
        rel = relief.get(index, {"cells": set(), "base": 0})
        w, h = entry["width"], entry["height"]
        owned = {(x, y) for x, y in b["cells"] if 0 <= x < w and 0 <= y < h}
        relcells = {(x, y) for x, y in rel["cells"] if 0 <= x < w and 0 <= y < h}
        blockpath = game / entry["blockdata_filepath"]
        data = blockpath.read_bytes()
        if len(data) < w * h * 2:
            raise ValueError(f"{lid}: blockdata shorter than {w}x{h}")
        blocked = {(i % w, i // w) for i, (value,) in enumerate(struct.iter_unpack("<H", data[:w*h*2]))
                   if (value >> 10) & 3}
        uncovered = blocked - owned - relcells
        coordinates = sorted(uncovered, key=lambda v: (v[1], v[0]))
        sample = coordinates[:args.coordinate_limit] if args.coordinate_limit else coordinates
        story = next((name for name, prefixes in STORY if any(lid.startswith(p) for p in prefixes)), "")
        marks = sorted({r["buildings"] for r in records})
        terrain_marks = sorted({r["terrain"] for r in records})
        rows.append({"layout": lid, "layout_index": index, "story_area": story,
                     "map_count": len(maps.get(lid, [])),
                     "maps": "; ".join(x.get("id", "") for x in maps.get(lid, [])),
                     "map_types": "; ".join(sorted({x.get("map_type", "") for x in maps.get(lid, [])})),
                     "width": w, "height": h,
                     "building_status": "; ".join(marks), "terrain_status": "; ".join(terrain_marks),
                     "placements": b["placements"], "conditional_placements": b["conditional"],
                     "model_owned_cells_union": len(owned), "relief_cells": len(relcells),
                     "blocked_cells": len(blocked), "blocked_without_model_or_relief": len(uncovered),
                     "uncovered_blocked_coordinates_sample": "; ".join(f"{x},{y}" for x, y in sample),
                     "coordinates_truncated": len(sample) < len(coordinates),
                     "status_notes": " / ".join(dict.fromkeys(r["notes"] for r in records if r["notes"]))})

    args.out_dir.mkdir(parents=True, exist_ok=True)
    csv_path = args.out_dir / "mesh_inventory.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    live = [r for r in rows if r["map_count"]]
    no_authored = [r for r in live if not r["placements"] and not r["relief_cells"]]
    discrepancies = [r for r in rows if "⬜" in r["building_status"] and r["placements"]]
    unstarted = [r for r in live if "⬜" in r["building_status"]]
    shared = sorted((r for r in live if r["map_count"] > 1 and r["building_status"] != "✅"),
                    key=lambda r: (-r["map_count"], r["layout"]))
    checks = []
    for relpath in ("3ds_port/scripts/voxel_building_specs.py", "3ds_port/assets/voxel/relief_fixes.json"):
        current, built = ROOT / relpath, game / relpath
        checks.append((relpath, "matches" if current.exists() and built.exists() and sha256(current) == sha256(built)
                       else "DIFFERS OR MISSING"))
    lines = ["# Programmatic voxel mesh inventory", "",
             "Generated by `python 3ds_port/scripts/voxel_mesh_inventory.py` from the local production tree. "
             "[Full layout CSV](mesh_inventory.csv) includes map names, collision counts, candidate coordinates, and existing notes. "
             "The CSV samples up to 100 coordinates per layout by default; pass `--coordinate-limit 0` to include all.", "",
             "This is a **review queue, not a completeness score**. A placement can be a wall or a small prop; "
             "relief cells can be only part of a map. Counts include all conditional placements, even mutually exclusive story states. "
             "Generic trees, signs, runtime effects, dynamic map changes and drawn-flat art are not classified here. "
             "Blocked cells without coverage can be floors, doors, inaccessible space or intentional flat art. "
             "Only in-game review can establish whether a visible object is missing or a map is finished.", "",
             "## Input snapshot", "",
             f"- {len(layouts)} layouts, {sum(r['map_count'] for r in rows)} map headers; {len(live)} layouts are referenced by a map header.",
             f"- Buildings: `{bmeta['format']}`, {bmeta['models']} model records, {bmeta['placements']} placements, "
             f"{bmeta['conditional_placements']} conditional placement records; SHA-256 `{sha256(buildings_path)}`.",
             f"- Relief: {len(relief)} layout records; SHA-256 `{sha256(relief_path)}`.",
             "- Production tree: `" + str(game.relative_to(ROOT) if game.is_relative_to(ROOT) else game) + "`. "
             "Matching inputs below do not prove that the binaries were rebuilt from them.",
             *[f"- `{p}`: {result} the working tree." for p, result in checks], "",
             "## Triage", "",
             f"- {len(no_authored)} map-referenced layouts have no packed building placement and no relief cell. "
             "Some are deliberately flat or use generic rendering; examine rather than treating them all as missing models.",
             f"- {len(unstarted)} map-referenced layouts have a building status marked ⬜ in the status document.",
             f"- {len(discrepancies)} layouts are marked ⬜ for buildings but have packed placements; "
             "these are documentation/asset mismatches to investigate, not automatic completions.", "",
             "## Story locations to inspect", "",
             "`P` = packed building placements (all states); `R` = cells with relief data. "
             "A zero does not exclude generic or dynamic geometry.", "",
             "| Story area | Layout | Status: buildings / terrain | P | R | Existing note |",
             "|---|---|---|---:|---:|---|"]
    for name, _ in STORY:
        for row in rows:
            if row["story_area"] == name and "_UNUSED" not in row["layout"]:
                lines.append(f"| {esc(name)} | `{row['layout']}` | {esc(row['building_status'] or '?')} / "
                             f"{esc(row['terrain_status'] or '?')} | {row['placements']} | {row['relief_cells']} | "
                             f"{esc(row['status_notes'])} |")
    lines += ["", "## Shared layouts worth checking early", "",
              "The map count is the number of map headers sharing the layout, not a count of missing objects.", "",
              "| Layout | Maps | Status | P | R |", "|---|---:|---|---:|---:|"]
    for row in shared[:25]:
        lines.append(f"| `{row['layout']}` | {row['map_count']} | {esc(row['building_status'] or '?')} | "
                     f"{row['placements']} | {row['relief_cells']} |")
    lines += ["", "## Documented unstarted layouts with packed placements", "",
              "Inspect the documented status and the packed placement; do not mark these done solely from the count.", "",
              "| Layout | Maps | P | R | Existing note |", "|---|---:|---:|---:|---|"]
    for row in discrepancies:
        lines.append(f"| `{row['layout']}` | {row['map_count']} | {row['placements']} | {row['relief_cells']} | "
                     f"{esc(row['status_notes'])} |")
    md_path = args.out_dir / "mesh_inventory.md"
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {md_path} and {csv_path}; {len(rows)} layouts, {len(no_authored)} map-referenced layouts with neither packed placements nor relief cells.")


if __name__ == "__main__":
    main()
