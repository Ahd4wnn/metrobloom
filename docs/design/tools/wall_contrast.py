"""Contrast of page A's menu and headline against the real wall behind them (worst 2% of pixels). Needs 4.5."""
from pathlib import Path
import numpy as np
from PIL import Image
photos = Path(__file__).resolve().parents[3] / "web/public/photos"
def light(c):
    c = np.asarray(c, float) / 255
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4) @ [.2126, .7152, .0722]
dark, pale = (0x1f, 0x14, 0x0d), (255, 250, 243)
low = 99
for t, c in dict(morning=dark, midday=dark, afternoon=pale, night=pale).items():
    a = np.asarray(Image.open(photos / f"room-{t}-2400.webp").convert("RGB")); b = a.shape[0] - 1350; row = []
    for x0, x1, y0, y1 in [(.03, .15, b - 600, b - 500), (.86, .98, b - 600, b - 500), (.3, .7, b - 440, b + 60)]:
        l, q = light(a[y0:y1, int(x0 * 2400):int(x1 * 2400)].reshape(-1, 3)), light(c)
        row.append(round(float(np.percentile((np.maximum(l, q) + .05) / (np.minimum(l, q) + .05), 2)), 2))
    print(t, "menu left, menu right, headline:", row); low = min(low, *row)
assert low >= 4.5, low
