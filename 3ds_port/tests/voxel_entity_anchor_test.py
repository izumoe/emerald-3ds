"""Check the actual object-position interpolation and visual tile anchor."""
from pathlib import Path
import subprocess
import tempfile

source = (Path(__file__).resolve().parents[1] / "src/voxel/voxel_entities.c").read_text()
start = source.index("#define VOXEL_ENTITY_SOUTH_OFFSET")
end = source.index("\n}", source.index("static bool GetObjectWorldPos", start)) + 2
program = r'''
#include <stdbool.h>
#include <math.h>
#include <stdio.h>
#define MAP_OFFSET 7
typedef struct { int x, y; } Coords;
struct ObjectEvent { Coords previousCoords, currentCoords; };
struct Sprite { int unused; };
static float progress;
static float GetMovementProgress(const struct ObjectEvent *o, const struct Sprite *s)
{ (void)o; (void)s; return progress; }
''' + source[start:end] + r'''
static void check(struct ObjectEvent obj, float t, float wantX, float wantZ)
{
    struct Sprite sprite = {0};
    float x = -100.0f, z = -100.0f;
    progress = t;
    if (!GetObjectWorldPos(&obj, &sprite, &x, &z)
        || fabsf(x - wantX) > 0.00001f || fabsf(z - wantZ) > 0.00001f)
        __builtin_trap();
}
int main(void)
{
    struct ObjectEvent south = {{10, 17}, {10, 18}};
    struct ObjectEvent north = {{10, 18}, {10, 17}};
    struct ObjectEvent east = {{10, 17}, {11, 17}};
    check(south, 0.0f, 3.0f, 10.25f);
    check(south, 0.5f, 3.0f, 10.75f);
    check(south, 1.0f, 3.0f, 11.25f);
    check(north, 0.5f, 3.0f, 10.75f);
    check(east, 0.5f, 3.5f, 10.25f);
    puts("PASS entity anchor: quarter tile south, smooth in both directions");
    return 0;
}
'''
with tempfile.TemporaryDirectory() as temp:
    executable = Path(temp) / "anchor_test"
    subprocess.run(["cc", "-std=c99", "-x", "c", "-", "-lm", "-o", str(executable)],
                   input=program, text=True, check=True)
    subprocess.run([str(executable)], check=True)
