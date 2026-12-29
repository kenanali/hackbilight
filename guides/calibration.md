# Calibration

Every wall and every strip is a little different. Calibration uses photos to answer two questions. Does the light land where the color is on screen? Is it the right color on the wall?

You can skip this. The defaults make no correction.

## 1. Show the test patterns

Copy [`tvtest.html`](../homeassistant/www/tvtest.html) into Home Assistant's `/config/www/` folder. Then do one of these:

- On the TV, open the web browser and go to `http://homeassistant.local:8123/local/tvtest.html`. Add `#5` to start at pattern 5.
- On your computer, run `python3 tools/ha.py patterns --start 1 --minutes 4`.

Each pattern shows for 25 seconds. If the TV's screensaver appears, the red button on the remote clears it.

| # | Name | Tells you |
|---|---|---|
| 1 | Position | Whether each block of color lines up with its glow |
| 2 | Markers | Where the top middle and both sides land |
| 3 | White | Whether white is really white |
| 4 | Red, green, blue, white | How strong the basic colors are |
| 5 | Yellow, orange, cyan, magenta | How mixed colors come out |
| 6 | Skin, wood, sky, grass | Everyday colors |
| 7 | Warm, neutral, cool, grey | Tinted whites |
| 8 | Grey 15, 35, 60, 100 | Dimming |

Your eyes may be enough. If yellow looks orange on pattern 5, lower the first number in `mix`. If the glow sits too far right along the top on pattern 2, raise `top_shift`.

## 2. Take photos

Leave `top_shift` and `mix` at their defaults, and leave the ambilight on. After dark is best.

- Stand centered, with the whole TV and about a foot of wall in the shot. Stay on that spot.
- Lock the camera's exposure on pattern 3. Turn flash and night mode off.
- Wait until the label on screen stops saying "wait".

## 3. List them

Put the photos in `calibration/photos/`. Copy `photos.example.json` to `photos.json`, then give each photo its pattern number and the TV's four outer corners in pixels: top left, top right, bottom right, bottom left.

Git ignores the photos and the list, because they show your home.

## 4. Measure

```bash
cd calibration
python3 edges.py        # where colors change along the wall
python3 fit_strip.py    # the strip's offset, and how strong each hue is
```

`fit_strip.py` is written for a 24-zone strip and a 16:9 TV. If something hangs above the TV, set `SKIP` near the top of the file so it is not mistaken for wall.

## 5. Use the result

- **Offset along the top** goes into `top_shift` in `apps.yaml`.
- **Light on the wall per hue** compares each hue with the strip's own white. For a good yellow, red and green should be about equal. If red is much stronger, lower the first number in `mix`.

## Example: the original setup

| Finding | Setting |
|---|---|
| The light across the top landed about 0.10 screen heights too far right | `top_shift: 0.10` |
| Green was weak. For yellow, the wall showed 3.21 red against 0.59 green | `mix: [0.55, 1.0, 0.6]` |
| White looked slightly warm at 6500 K | `white: 7500` |

Treat the position as solid and the color as an estimate. Phones process colors heavily, so this `mix` is milder than the raw numbers suggest. It has not yet been confirmed by eye on the wall.
