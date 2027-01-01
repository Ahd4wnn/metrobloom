"""Cuts the areca palm out of its photo: the one plant every height picture uses. Run: uv run python ../docs/design/tools/height_plant.py"""

from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).parents[3]
img = Image.open(ROOT / "backend/demo/large-areca.webp").convert("RGB")
I = np.asarray(img).astype(float)
h, w, _ = I.shape
# The empty wall and floor on both sides of the plant, joined row by row, stand for the background behind it.
side = int(w * 0.18)
x = np.linspace(0, 1, w)[None, :, None]
L, R = (np.median(I[:, s], axis=1) for s in (slice(0, side), slice(w - side, w)))
smooth = lambda a: np.stack([np.convolve(np.pad(a[:, c], 8, "edge"), np.ones(17) / 17, "valid") for c in range(3)], 1)
B = smooth(L)[:, None] * (1 - x) + smooth(R)[:, None] * x
dark = (B.mean(2) - I.mean(2)) / 95  # leaves and pot are far darker than the wall
green = ((I[..., 1] - I[..., 2]) - (B[..., 1] - B[..., 2])) / 38
a = np.clip(np.maximum(dark, green) * 1.25 - 0.22, 0, 1)
# Keep only what is joined to the pot, so marks on the wall and the skirting board go.
solid, keep = np.asarray(Image.fromarray((a > 0.12).astype("uint8") * 255).filter(ImageFilter.MaxFilter(5))) > 0, np.zeros((h, w), bool)
q = deque([(int(h * 0.8), int(w * 0.44))])
while q:
    r, c = q.popleft()
    if 0 <= r < h and 0 <= c < w and solid[r, c] and not keep[r, c]:
        keep[r, c] = True
        q.extend(((r + 1, c), (r - 1, c), (r, c + 1), (r, c - 1)))
a *= keep
C = np.clip((I - (1 - a[..., None]) * B) / np.maximum(a[..., None], 0.05), 0, 255)
# The pot shines like the wall behind it, so its outline is given by hand and its own pixels are kept.
POT = [(308.5, 948), (308.5, 965), (309, 1000), (311, 1040), (315.5, 1080), (321.5, 1120), (330, 1160), (339, 1200), (350, 1240), (356, 1265), (361, 1273), (375, 1281), (390, 1286.5), (410, 1291.5), (440, 1294.5), (470, 1295), (500, 1294), (530, 1291.5), (560, 1287), (585, 1281), (605, 1275), (612, 1271), (618, 1240), (628, 1200), (637, 1160), (643.5, 1120), (648, 1080), (652.5, 1040), (655, 1000), (655.5, 965), (655, 946), (652, 941), (640, 937), (610, 933), (560, 931), (450, 930.5), (400, 932), (350, 936), (325, 940), (312, 944)]
big = Image.new("L", (w * 4, h * 4))
ImageDraw.Draw(big).polygon([(x * 4, y * 4) for x, y in POT], fill=255)
pot = np.asarray(big.resize((w, h), Image.LANCZOS)) / 255
a[936:] = 0
C = np.where(pot[..., None] > 0.02, I, C)
a = np.maximum(a, pot)
out = Image.fromarray(np.dstack([C, a * 255]).astype("uint8"), "RGBA")
out = out.crop(Image.fromarray(((a > 0.3) * 255).astype("uint8")).getbbox())
out = out.resize((round(out.width * 1000 / out.height), 1000), Image.LANCZOS)
out.save(ROOT / "web/public/photos/height-plant.webp", quality=88, method=6)
print("width / height:", out.width / out.height)
