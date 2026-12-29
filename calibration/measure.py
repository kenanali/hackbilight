"""Read wall colours out of the test photos.

photos.json lists, per photo, the pattern number and the TV's four outer corners in
pixels: top left, top right, bottom right, bottom left. With those, any spot can be
named in TV coordinates: x runs 0 (left edge) to 1.78 (right edge), y runs 0 (bottom)
to 1 (top), both in screen heights. So y = 1.05 is the wall just above the TV.

Copy photos.example.json to photos.json to start.

    python3 measure.py     wall colours above the TV, for every photo
"""
import json
import os
import numpy as np
from PIL import Image, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
PHOTOS = json.load(open(os.path.join(HERE, "photos.json")))
ASPECT = 16 / 9


def homography(src, dst):
    A, b = [], []
    for (x, y), (u, v) in zip(src, dst):
        A += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]
        b += [u, v]
    return np.append(np.linalg.solve(np.array(A, float), np.array(b, float)), 1).reshape(3, 3)


def load(key):
    p = PHOTOS[key]
    im = ImageOps.exif_transpose(Image.open(os.path.join(HERE, p["file"]))).convert("RGB")
    return np.asarray(im, float) / 255, homography([(0, 1), (ASPECT, 1), (ASPECT, 0), (0, 0)], p["corners"])


def at(a, H, x, y, r=6):
    """Average colour around TV position (x, y), or None when it is outside the photo."""
    p = H @ np.array([x, y, 1])
    u, v = int(p[0] / p[2]), int(p[1] / p[2])
    h, w = a.shape[:2]
    if u < r or v < r or u >= w - r or v >= h - r:
        return None
    return a[v - r:v + r + 1, u - r:u + r + 1].mean((0, 1))


def hexed(c):
    return "------" if c is None else "%02x%02x%02x" % tuple(int(v * 255) for v in c)


if __name__ == "__main__":
    for k in PHOTOS:
        a, H = load(k)
        print(f"{k} (pattern {PHOTOS[k]['pattern']})")
        for y in (1.05, 1.2):
            print(f"  y={y}", *[hexed(at(a, H, i / 10, y)) for i in range(-2, 19)])
