"""Find where colours change on the wall, to check the strip's position by eye."""
import numpy as np
from measure import PHOTOS, at, hexed, load

print("TOP, y=1.03: read across for the colour changes")
for k in PHOTOS:
    a, H = load(k)
    print(k, *["%.2f:%s" % (x, hexed(at(a, H, x, 1.03, 3))) for x in np.arange(.5, 1.45, .05)])
print("SIDES: x just outside the TV, y from high to low")
for k in (k for k in PHOTOS if PHOTOS[k]["pattern"] in (1, 2)):
    a, H = load(k)
    for x in (-.03, -.015, 1.79, 1.80, 1.82):
        print(k, x, *["%.2f:%s" % (y, hexed(at(a, H, x, y, 2))) for y in np.arange(.62, .1, -.04)])
print("UNDER the TV, y=-0.04")
for k in PHOTOS:
    a, H = load(k)
    print(k, *["%.2f:%s" % (x, hexed(at(a, H, x, -.04, 3))) for x in np.arange(.1, 1.8, .1)])
