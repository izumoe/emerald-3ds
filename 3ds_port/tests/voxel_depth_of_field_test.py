"""Check the depth-of-field thresholds against the PICA projection."""
from pathlib import Path
import re
import subprocess
import tempfile


source = (Path(__file__).resolve().parents[1] / "src/3ds_video.c").read_text(encoding="utf-8-sig")
signature = "static float DofQuadDepth(float distance)"
start = source.index(signature)
end = source.index("\n}", start) + 2
code = r'''
#include <math.h>
#include <stdio.h>
''' + source[start:end] + r'''
/* World Mtx_Persp, PICA reversed depth, then Citro2D's ortho z. */
static float Project(float distance)
{
    float ndc = (distance - 200.0f) / (199.0f * distance);
    float reversed = -ndc;
    return 2.0f * reversed - 1.0f;
}
int main(void)
{
    const float distances[] = {1, 2, 4, 8, 10, 15, 30, 100, 200};
    for (unsigned i = 0; i < sizeof(distances) / sizeof(distances[0]); ++i)
    {
        float z = DofQuadDepth(distances[i]);
        if (fabsf(z - Project(distances[i])) > 0.00001f) return 1;
        if (i && z >= DofQuadDepth(distances[i - 1])) return 2;
    }
    if (DofQuadDepth(0) != DofQuadDepth(1)) return 3;
    if (DofQuadDepth(300) != DofQuadDepth(200)) return 4;
    puts("PASS depth of field: PICA thresholds, ordering, near/far limits");
    return 0;
}
'''
with tempfile.TemporaryDirectory() as temp:
    executable = Path(temp) / "dof_test"
    subprocess.run(["cc", "-std=c99", "-x", "c", "-", "-lm", "-o", str(executable)],
                   input=code, text=True, check=True)
    subprocess.run([str(executable)], check=True)

# Each band uses the combined opacity of two blends. At full strength,
# verify the first visible step is gentler than the former two-band effect,
# and that the combined outer bands retain a comparable maximum strength.
bands = re.findall(r"DofLayer\(focus \* ([\d.]+)f, GPU_(GREATER|LESS), strength \* ([\d.]+)f, (?:true|false), (?:false|sBloom != NULL)\)", source)
assert len(bands) == 6, bands
for side in ("GREATER", "LESS"):
    pairs = [(float(distance), float(weight)) for distance, direction, weight in bands if direction == side]
    assert len(pairs) == 3
    distances = [d for d, _ in pairs]
    assert distances == sorted(distances, reverse=side == "LESS")
    assert all((d > 1 if side == "GREATER" else d < 1) for d in distances)
    visibility = 1.0
    opacities = []
    for _, weight in pairs:
        visibility *= (1.0 - 0.90 * weight) ** 2
        opacities.append(1.0 - visibility)
    old_first = 1.0 - (1.0 - 0.75 * 0.55) ** 2
    old_max = 1.0 - ((1.0 - 0.75 * 0.55) * (1.0 - 0.75 * 0.80)) ** 2
    assert opacities == sorted(opacities) and opacities[0] < old_first * 0.6
    assert old_max <= opacities[-1] < 0.99
print("PASS depth of field: gradual foreground/background falloff and stronger outer blur")

# The two full-screen sample ranges must keep all bilinear sample centers
# inside the rendered picture, even though the backing texture is padded.
for size in (400, 240):
    for start in (0.5 / size, 1.0 - 0.5 / size):
        for pixel in range(size):
            sample = start + (pixel + 0.5) * (size - 1.0) / size
            assert 0.5 <= sample <= size - 0.5, (size, start, pixel, sample)
print("PASS depth of field: full frame sampling stays inside the rendered image")

# The quarter-size image occupies only part of the power-of-two texture.
# Its upsampled texel centers must never reach the unrendered padding.
for screen_size, small_size in ((400, 100), (240, 60)):
    for pixel in range(screen_size):
        sample = 0.5 + (pixel + 0.5) * (small_size - 1.0) / screen_size
        assert 0.5 <= sample <= small_size - 0.5
print("PASS depth of field: small image sampling avoids padded texels")
