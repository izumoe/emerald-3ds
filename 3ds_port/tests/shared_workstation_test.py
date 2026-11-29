"""Validate the raised workstation and the rooms that reuse its drawing."""

from contextlib import redirect_stdout
from pathlib import Path
import io
import sys
import tempfile

repo = Path(__file__).resolve().parents[2]
game = repo / "build/production"
sys.path.insert(0, str(game / "3ds_port/scripts"))
import gen_voxel_buildings as generator  # noqa: E402
import voxel_building as vb  # noqa: E402
import voxel_building_specs as specs  # noqa: E402

name = "rustboro_city_devon_corp_2f"
full_specs = specs.SPECS
specs.SPECS = [s for s in full_specs if s["name"] == name]
assert len(specs.SPECS) == 1
with redirect_stdout(io.StringIO()):
    models = generator.build_models()
specs.SPECS = full_specs

desks = [m for m in models if m.name.startswith(name + "_workstation_")
         and not m.name.endswith("_bare")]
assert len(desks) == 6
for desk in desks:
    screen = [(tri, tag) for tri, _, tag in desk.mesh.tris if "_screen." in tag]
    assert screen and any(tag.endswith(".front") for _, tag in screen)
    points = [p for tri, _ in screen for p in tri]
    assert min(p[1] for p in points) == 8 and max(p[1] for p in points) == 16
    assert max(p[2] for p in points) - min(p[2] for p in points) >= 2
    assert vb.ortho_check(desk, exact=desk.spec["exact"], reference=desk.spec.get("drawing")) == (0, 0, 0)
    assert not vb.density_check(desk)
    # The 2D view reads the original pixels; the physical desktop underneath
    # uses a filled-in copy. This prevents a second screen printed on the top.
    band = desk.art.height // 2
    original = desk.art.getpixel((5, 12))
    under_screen = desk.art.getpixel((5, 12 + band))
    tabletop = desk.art.getpixel((20, 12))
    assert original != tabletop and under_screen == tabletop
    patched = 0
    for y in range(8, 17):
        for x in range(2, 16):
            pixel = desk.art.getpixel((x, y))
            if pixel[3] >= 128 and "%02x%02x%02x" % pixel[:3] not in specs.DEVON_FLOOR:
                assert desk.art.getpixel((x, y + band)) == tabletop
                patched += 1
    assert patched >= 100

source = next(m for m in desks if m.name.endswith("_workstation_0_0"))
bare = next(m for m in models if m.name.endswith("_workstation_0_0_bare"))
band = bare.art.height // 2
for y in range(bare.cells[1] * 16):
    for x in range(bare.cells[0] * 16):
        if (x, y) not in bare.own:
            assert bare.art.getpixel((x, y))[3] == 0
            assert bare.art.getpixel((x, y + band))[3] == 0
places = set(source.spec.get("bare_at", ()))
assert ("LAYOUT_MOSSDEEP_CITY_SPACE_CENTER_2F", 5, 6) in places
assert ("LAYOUT_SLATEPORT_CITY_STERNS_SHIPYARD_2F", 2, 4) in places
assert ("LAYOUT_AQUA_HIDEOUT_B1F", 6, 6) in places

with tempfile.TemporaryDirectory(prefix="shared-workstation-") as out, redirect_stdout(io.StringIO()):
    assert generator.verify(models, out, complete=False)
print("PASS: six raised screens, filled desks, exact source art, lint and shared placements")
