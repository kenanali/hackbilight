"""Estimate the strip's sideways offset along the top, and how strong each hue really is.

It imitates the wall: every strip section lights the wall around it, and the unknowns
(offset, spread, the real light of each hue, each photo's exposure and room light) are
adjusted until the imitation matches the photos.

Written for a 24-zone strip and a 16:9 TV. The fit has to know what the strip was told to
show, so the script and its settings must be the ones that were RUNNING WHEN THE PHOTOS WERE
TAKEN. Take the photos with top_shift and mix at their defaults, then run:
    python3 fit_strip.py
"""
import importlib.util
import os
import sys
import numpy as np
from PIL import Image
from scipy.optimize import least_squares
from make_patterns import pattern
from measure import HERE, PHOTOS, at, load

APP = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "appdaemon", "apps", "tv_ambilight.py")
spec = importlib.util.spec_from_file_location("app_at_photo_time", APP)
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)
ZONES, ASPECT = 24, 16 / 9
HUES = "Red Yellow Green Cyan Blue Magenta White".split()
KEYS = list(PHOTOS)
SKIP = None  # something hanging above the TV? Give its left and right edge, for example (.7, 1.22)
encode = lambda c: np.where(c < .0031308, 12.92 * c, 1.055 * np.clip(c, 1e-9, None) ** (1 / 2.4) - .055)


def told(n):
    """What the strip was told to show for pattern n, as shares of the seven HUES."""
    im = pattern(n).resize((960, 540), Image.BOX).point(lambda v: int(v * .9))  # the TV's capture came out ~10% darker
    colours = app.edge_colours(im, ZONES)
    if hasattr(app, "soften"):  # older versions blurred neighbours together
        colours = app.soften(colours)
    out = np.zeros((ZONES, 7))
    for i, c in enumerate(colours):
        h, s, v = (x / 65535 for x in app.to_hsbk(c, 1)[:3])
        q = (h % 1) * 6
        a, f = int(q) % 6, q - int(q)
        out[i, a] += v * s * (1 - f)
        out[i, (a + 1) % 6] += v * s * f
        out[i, 6] = v * (1 - s)
    return out


TOLD = {n: told(n) for n in {PHOTOS[k]["pattern"] for k in KEYS}}
SPOTS = [(x, y) for y in (1.03, 1.06, 1.1, 1.16, 1.22) for x in np.arange(.1, 1.7, .05)
         if not (SKIP and SKIP[0] < x < SKIP[1])]
SEEN = {}
for k in KEYS:
    a, H = load(k)
    SEEN[k] = [(p, c) for p in SPOTS for c in [at(a, H, *p, 4)] if c is not None]


def places(shift, z=.1574):
    X, Y = [], []
    for i in range(ZONES):
        if i < 6: X.append(.03); Y.append((i + .5) * z)
        elif i < 18: X.append(min(ASPECT - .03, max(.03, ASPECT / 2 + (i + .5 - 12) * z + shift))); Y.append(.97)
        else: X.append(ASPECT - .03); Y.append((ZONES - i - .5) * z)
    return np.array(X), np.array(Y)


def errors(p):
    shift, depth, power = p[:3]
    light, rest = np.exp(p[3:24]).reshape(7, 3), p[24:]
    X, Y = places(shift)
    out = []
    for i, k in enumerate(KEYS):
        gain, room = np.exp(rest[4 * i]), np.exp(rest[4 * i + 1:4 * i + 4])
        pts, seen = np.array([q for q, _ in SEEN[k]]), np.array([c for _, c in SEEN[k]])
        r2 = (pts[:, 0, None] - X) ** 2 + (pts[:, 1, None] - Y) ** 2
        spread = (depth ** 2 / (r2 + depth ** 2)) ** power
        out.append((encode(np.clip(gain * (spread @ (TOLD[PHOTOS[k]["pattern"]] @ light) / 3 + room), 0, 1)) - seen).ravel())
    return np.concatenate(out)


rms = lambda p: np.sqrt(np.mean(errors(p) ** 2))
start = np.array([[1, .05, .05], [1, .5, .05], [.05, .6, .05], [.05, .5, 1], [.05, .05, 1], [1, .05, 1], [.6, .6, .6]])
p0 = np.concatenate([[.05, .2, 2], np.log(start * .5).ravel(), np.tile([0, -3, -3, -3], len(KEYS))])
lo, hi = np.full(len(p0), -8.), np.full(len(p0), 3.)
lo[:3], hi[:3] = [-.3, .05, 1], [.3, .6, 4]
# Pin one photo's exposure, the white one if there is one, so the brightness scale is defined.
j = 24 + 4 * next((i for i, k in enumerate(KEYS) if PHOTOS[k]["pattern"] == 3), 0)
lo[j], hi[j] = -1e-6, 1e-6
best = least_squares(errors, p0, bounds=(lo, hi), loss="soft_l1", f_scale=.05, max_nfev=400).x
print(f"Offset along the top: {best[0]:+.3f} screen heights (plus = light lands too far right). Fit error {rms(best):.3f}")
light = np.exp(best[3:24]).reshape(7, 3)
print("Light on the wall per hue, relative to the strip's own white (red, green, blue):")
for name, e in zip(HUES, light):
    print(f"  {name:8}", (e / light[6]).round(2))
print("Fit error when the offset is forced (the lowest is the most likely offset):")
for s in (0, .05, .1, .15):
    l2, h2, q = lo.copy(), hi.copy(), best.copy()
    l2[0], h2[0], q[0] = s - 1e-6, s + 1e-6, s
    print(f"  {s:.2f}: {rms(least_squares(errors, q, bounds=(l2, h2), loss='soft_l1', f_scale=.05, max_nfev=150).x):.4f}")
