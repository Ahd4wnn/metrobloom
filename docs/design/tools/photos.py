"""Make web sizes from the 2K masters: python docs/design/tools/photos.py
The room photos also get more plain wall on top, so the headline can sit on the wall itself."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

root = Path(__file__).resolve().parents[3]
out = root / "web/public/photos"
WALL = 0.46   # extra wall, as a share of the width
SOFT = 0.45   # how far the corner shadows ease off towards the ceiling; they never vanish, or the corner looks smudged

def taller(im, dark_text):
    a = np.asarray(im, float); h, w, _ = a.shape
    edge = np.asarray(im.crop((0, 0, w, 24)).resize((w, 1), Image.BOX).filter(ImageFilter.BoxBlur(12)), float)[0]
    even = edge[w // 4: 3 * w // 4].mean(0)
    soft = SOFT
    if dark_text: even, soft = np.minimum(even * 1.16, 255), 0.8   # brighter ceiling, so dark menu text stays readable
    up = np.linspace(1, 0, round(w * WALL)) ** 0.6
    t = (soft * up * up * (3 - 2 * up))[:, None, None]
    grain = np.random.default_rng(1).normal(0, 1.6, (len(up), w, 1))
    wall = edge * (1 - t) + even * t + grain
    k = np.linspace(0, 1, 40)[:, None, None]
    a[:40] = a[:40] * k + (edge + grain[:40]) * (1 - k)
    return Image.fromarray(np.concatenate([wall, a]).clip(0, 255).astype("uint8")), "#%02x%02x%02x" % tuple(int(round(c)) for c in even)

def make(f):
    im = Image.open(f).convert("RGB"); wide = im.width > im.height; note = ""
    if f.stem.startswith("room"): im, note = taller(im, "morning" in f.stem or "midday" in f.stem)
    for w in ((1400, 2400) if wide else (900, 1400)):
        im.resize((w, round(im.height * w / im.width)), Image.LANCZOS).save(out / f"{f.stem}-{w}.webp", quality=80, method=5)
    return f.stem, note

if __name__ == "__main__":
    out.mkdir(exist_ok=True)
    with ProcessPoolExecutor(4) as pool:
        for name, note in pool.map(make, sorted((root / "docs/design/photos").glob("*.png"))): print(name, note)
    print(sum(p.stat().st_size for p in out.iterdir()) // 1024, "KB")
