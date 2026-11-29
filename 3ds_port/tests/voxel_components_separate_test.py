"""Adjacent freestanding components must keep their faces and share a mesh."""

import json
from pathlib import Path
import struct
import sys
import tempfile

project = Path(__file__).resolve().parents[2]
game = project if (project / "src/data/tilesets/metatiles.h").exists() else project / "build/production"
sys.path.insert(0, str(game / "3ds_port/scripts"))
import gen_voxel_buildings as gen


with tempfile.TemporaryDirectory() as temp:
    root = Path(temp)
    layouts = root / "data/layouts"
    layouts.mkdir(parents=True)
    (root / "map.bin").write_bytes(struct.pack("<2H", 0x2ee, 0x2ee))
    (layouts / "layouts.json").write_text(json.dumps({"layouts": [{
        "id": "LAYOUT_TEST", "secondary_tileset": "gTileset_Facility",
        "blockdata_filepath": "map.bin", "width": 2, "height": 1,
    }]}), encoding="utf-8")
    gen.vb.ROOT = str(root)
    base = {"name": "test", "ground": [0x2e6], "components": {
        "secondary": "gTileset_Facility", "tiles": {0x2ee}, "block": 1, "height": 10,
    }}
    joined = gen.component_specs(base, {})
    assert len(joined) == 2 and any(p["east"] or p["west"] for p in joined)
    base["components"]["separate"] = True
    separated = gen.component_specs(base, {})
    assert len(separated) == 1
    assert set(separated[0]["repeat_at"]) == {(0, 0), (1, 0)}
    assert not separated[0]["east"] and not separated[0]["west"]
    print("PASS: touching props retain their sides and reuse one mesh")

# The grave tile IDs currently belong to Mt. Pyre only. Check both that
# scope and the map collision so a future map edit cannot quietly turn a
# walkable cell or an unrelated Facility map into a gravestone.
gen.vb.ROOT = str(game)
grave = next(s for s in gen.specs.SPECS if s["name"] == "mt_pyre_grave")
expanded = gen.component_specs(grave, {})
layouts = {e["id"]: e for e in json.loads(
    (game / "data/layouts/layouts.json").read_text(encoding="utf-8")
)["layouts"]}
expected = {"LAYOUT_MT_PYRE_%dF" % floor for floor in range(1, 7)}
assert {s["layout"] for s in expanded} == expected
placements = set()
for s in expanded:
    entry = layouts[s["layout"]]
    data = (game / entry["blockdata_filepath"]).read_bytes()
    blocks = struct.unpack("<%dH" % (entry["width"] * entry["height"]), data)
    for x, y in s["repeat_at"]:
        block = blocks[y * entry["width"] + x]
        assert block & 0x3ff in grave["components"]["tiles"]
        assert (block >> 10) & 3 == 1
        key = (s["layout"], x, y)
        assert key not in placements
        placements.add(key)
assert len(placements) == 264
print("PASS: 264 graves stay on blocked Mt. Pyre cells")
