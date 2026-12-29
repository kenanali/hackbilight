"""Draw the eight 4K test patterns as PNG files (same layout as homeassistant/www/tvtest.html)."""
import os
from PIL import Image, ImageDraw, ImageFont

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "patterns")
W, H = 3840, 2160
ZONES, TOTAL = 24, 2 + 16 / 9  # strip sections, and the path length in screen heights
R, G, B = (255, 0, 0), (0, 255, 0), (0, 0, 255)
Y, M, C, WHITE = (255, 255, 0), (255, 0, 255), (0, 255, 255), (255, 255, 255)


def font(size):
    for name in ("Poppins-Bold.ttf", "/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf", "DejaVuSans-Bold.ttf", "Arial Bold.ttf", "arialbd.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default(size)


def edge(spec, bg):
    """spec: (first section, last section, colour), painted where those sections sit."""
    im = Image.new("RGB", (W, H), bg)
    d, dx, dy, a = ImageDraw.Draw(im), int(W * .24), int(H * .24), 16 / 9
    for first, last, c in spec:
        s, e = first / ZONES * TOTAL, (last + 1) / ZONES * TOTAL
        l0, l1, u0, u1, r0, r1 = max(s, 0), min(e, 1), max(s, 1), min(e, 1 + a), max(s, 1 + a), e
        if l1 > l0: d.rectangle((0, (1 - l1) * H, dx, (1 - l0) * H), fill=c)
        if r1 > r0: d.rectangle((W - dx, (r0 - 1 - a) * H, W, (r1 - 1 - a) * H), fill=c)
        if u1 > u0: d.rectangle(((u0 - 1) / a * W, 0, (u1 - 1) / a * W, dy), fill=c)
    return im


def corners(im, left, right):
    """One colour wraps each top corner, so nothing collides there."""
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, W * .24, H * .24), fill=left)
    d.rectangle((W * .76, 0, W, H * .24), fill=right)
    return im


def columns(cs):
    im = Image.new("RGB", (W, H))
    for i, c in enumerate(cs):
        ImageDraw.Draw(im).rectangle((i * W // 4, 0, (i + 1) * W // 4, H), fill=c)
    return im


def brackets(im):
    d = ImageDraw.Draw(im)
    for x in (0, W - 200):
        for y in (0, H - 14): d.rectangle((x, y, x + 199, y + 13), fill=WHITE)
    for x in (0, W - 14):
        for y in (0, H - 200): d.rectangle((x, y, x + 13, y + 199), fill=WHITE)


def label(im, n, text):
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((W * .33, H * .36, W * .67, H * .66), 60, fill=(18, 18, 18))
    d.text((W / 2, H * .47), str(n), font=font(330), fill=WHITE, anchor="mm")
    size = min(92, int(92 * W * .30 / font(92).getlength(text)))
    d.text((W / 2, H * .605), text, font=font(size), fill=(210, 210, 210), anchor="mm")


PATTERNS = [
    ("Position", lambda: corners(edge([(0, 2, R), (3, 8, G), (9, 11, M), (12, 14, Y), (15, 20, B), (21, 23, R)], (60, 60, 60)), G, B)),
    ("Markers", lambda: edge([(2, 3, R), (11, 12, R), (20, 21, R)], B)),
    ("White", lambda: Image.new("RGB", (W, H), WHITE)),
    ("Red  Green  Blue  White", lambda: columns([R, G, B, WHITE])),
    ("Yellow  Orange  Cyan  Magenta", lambda: columns([Y, (255, 120, 0), C, M])),
    ("Skin  Wood  Sky  Grass", lambda: columns([(224, 172, 140), (140, 90, 50), (120, 175, 230), (90, 140, 60)])),
    ("Warm  Neutral  Cool  Grey", lambda: columns([(255, 236, 205), (245, 245, 245), (215, 232, 255), (128, 128, 128)])),
    ("Grey 15  35  60  100", lambda: columns([(38,) * 3, (89,) * 3, (153,) * 3, WHITE])),
]


def pattern(n):
    name, draw = PATTERNS[n - 1]
    im = draw()
    if n <= 2:
        brackets(im)
    label(im, n, name)
    return im


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for n, (name, _) in enumerate(PATTERNS, 1):
        path = os.path.join(OUT, f"tv-test-{n}-{name.split()[0].lower()}.png")
        pattern(n).save(path, optimize=True)
        print(path)
