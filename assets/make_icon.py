"""assets/lumune.ico dosyasını çizer: gece zemininde, halkanın içinde hilal."""
import math
from pathlib import Path

from PIL import Image

GROUND, LIGHT = (20, 21, 26), (196, 208, 230)
TILT = math.radians(-24)


def draw(size):
    n = size * 4 if size < 64 else size * 2
    img = Image.new("RGBA", (n, n))
    px, c = img.load(), (n - 1) / 2
    ring, thick = n * 0.32, max(n * 0.022, n / size * 0.55)
    corner, half = n * 0.24, n / 2
    for y in range(n):
        for x in range(n):
            dx, dy = max(abs(x - c) - half + corner, 0), max(abs(y - c) - half + corner, 0)
            cover = min(max(corner - math.hypot(dx, dy) + 0.5, 0), 1)
            u, v = x - c, y - c
            u, v = u * math.cos(TILT) + v * math.sin(TILT), -u * math.sin(TILT) + v * math.cos(TILT)
            r = math.hypot(u, v)
            line = min(max(thick - abs(r - ring) + 0.5, 0), 1)
            moon = min(max(min(ring - r, math.hypot(u + ring * 0.62, v) - ring * 1.04) + 0.5, 0), 1)
            glow = 0.34 * math.exp(-abs(r - ring) / (n * 0.07)) * (0.45 + 0.55 * max(u / max(r, 1), 0))
            k = max(line * 0.8, moon, glow)
            px[x, y] = tuple(round(g + (l - g) * k) for g, l in zip(GROUND, LIGHT)) + (round(255 * cover),)
    return img.resize((size, size), Image.LANCZOS)


sizes = [16, 20, 24, 32, 40, 48, 64, 128, 256]
images = [draw(s) for s in sizes]
images[-1].save(Path(__file__).with_name("lumune.ico"), sizes=[(s, s) for s in sizes], append_images=images[:-1])
