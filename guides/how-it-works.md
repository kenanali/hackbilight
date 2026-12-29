# How it works

## The loop

About every 0.6 seconds, while the TV and the switch are both on:

1. **Ask the TV for a picture.** Home Assistant is already paired with the TV. The script uses that pairing to run the TV's own screenshot command (`tv/executeOneShot`). The TV answers with the address of a 960x540 JPG.
2. **Trim black bars.** For widescreen films, the lights follow the picture.
3. **Read the edges.** The outer 18% of the picture is divided into one area per strip zone: up the left side, across the top, down the right side. Each area is averaged the way light adds up, so one dark object does not muddy a bright wall.
4. **Turn each color into a light setting.** See below.
5. **Send every color in one message**, straight to the strip and not through LIFX's cloud. The strip fades to them in about 0.4 seconds.

All of this is in [`tv_ambilight.py`](../appdaemon/apps/tv_ambilight.py).

## How a color is chosen (`to_hsbk`)

| Step | What it does | Why |
|---|---|---|
| Ignore faint tints | Anything under 6% color strength becomes plain white | A barely tinted wall used to come out yellow |
| Rebalance (`mix`) | Asks for less of the colors that drown the others | On the original wall, red and blue drowned out green, so yellow looked orange |
| Brightness curve | Full brightness once an area reaches 60% on screen. Black gives 10% | Bright scenes at 100%, dark ones dim gently |
| White point (`white`) | 7500 K, slightly cool | Closer to the test TV's own white |
| Keep the old hue on white | White has no hue, so the previous one is kept | Otherwise the fade swings through yellow and green |

## Starting and stopping

- **Start:** it notes the strip's colors and whether it was on, saves that to a small file, then switches the strip on.
- **Stop:** the earlier colors come back. If the strip was off before, it goes off again.
- **After a crash:** the note is still there, so the real earlier look comes back.
- **Strip switched off by hand:** the ambilight pauses until the strip is switched on again.
- **No picture:** it keeps trying, waiting longer each time, up to a minute.

## Facts that are easy to get wrong

- The test TV ignores the requested screenshot size and always returns 960x540.
- The screenshot address contains a token that changes. Always use the `imageUri` the TV returns.
- LIFX fades travel through hue, so a fade between unrelated colors can pass through yellow or green. Each fade must end before the next picture, which is why it takes 65% of the interval.
- When the test TV turns off, its state goes from `on` to `off` for about 5 seconds, then to `unavailable`. An automation that waits longer than that for `off` will miss it.

## Load

On the test system, AppDaemon used about 1.6% of the processor and 2% of the memory. Each picture took about 0.35 seconds.
