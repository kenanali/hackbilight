# Hackbilight

A LIFX light strip behind an LG TV follows the colors on screen. There is no camera, no HDMI box and no hacked TV. Home Assistant asks the TV for a small screenshot about every 0.6 seconds, a script reads the colors along the edges, and the strip fades to match.

**[Try the simulation](https://kenanali.github.io/hackbilight/)**

## What you need

| Part | Notes |
|---|---|
| LG webOS TV | Paired with Home Assistant's built-in [LG webOS TV integration](https://www.home-assistant.io/integrations/webostv/) |
| LIFX multizone strip | Added through the built-in [LIFX integration](https://www.home-assistant.io/integrations/lifx/). It runs up the left side, across the top and down the right side |
| AppDaemon | The Home Assistant app that keeps the script running |

Built and tested on one setup: an LG OLED TV and a 24-zone LIFX strip. Other LG TVs and LIFX strips may work, but have not been tried.

## Install

1. In Home Assistant, install **AppDaemon**. In its configuration, add `Pillow` to `python_packages` and restart it.
2. Go to **Settings > Devices & Services > Helpers** and create the two helpers described in [`helpers.yaml`](homeassistant/helpers.yaml).
3. Copy [`hackbilight.py`](appdaemon/apps/hackbilight.py) into AppDaemon's `apps` folder.
4. Add the block from [`apps.yaml`](appdaemon/apps/apps.yaml) to the `apps.yaml` already in that folder. Fill in your own entity names and the strip's IP and MAC address.
5. Reserve the strip's IP address in your router, so it never changes.
6. Add the [dashboard card](homeassistant/dashboard-card.yaml), then turn on the TV and the switch.

The AppDaemon log should show:

```
Ready. Strip zones: 24; TV is on
Started on 24 zones
Picture 1: (960, 540), black=False, took 0.38 s, strip power 65535
```

To check the direction, fire the event `hackbilight_test` in Home Assistant's developer tools. For 8 seconds the left should be red, the top green and the right blue. If left and right are swapped, set `reverse: true`.

## What it does

- **Follows the picture, not the black bars.** Widescreen films light the wall properly.
- **Dims with dark scenes.** Bright scenes reach full brightness, black drops to 10%.
- **Keeps white white.** Faint tints are ignored, so a pale wall on screen does not turn yours yellow.
- **Puts things back.** When the TV or the switch goes off, the strip returns to its earlier colors, or to off. This survives a crash.
- **Respects the light switch.** Turn the strip off by hand and it stays off.

## Known limits

- The light runs slightly behind the picture, by up to about a second.
- The bottom edge of the screen is ignored.
- Some streaming apps may return black screenshots because of copy protection. After 20 seconds of black, the strip shows a dim warm glow instead.

## Privacy

The script talks only to Home Assistant, the TV and the strip, all on your home network. It refuses to fetch a picture from any public address. Screenshots are read in memory and never saved by the script. The TV itself keeps the latest one until the next replaces it.

## More

- [How it works](guides/how-it-works.md)
- [Calibration](guides/calibration.md): match the position and color to your own wall
- [Troubleshooting](guides/troubleshooting.md)
- [What was tried](guides/what-was-tried.md), dead ends included

## Work on the code

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python3 tests/test_hackbilight.py    # must print ALL PASS
```

The tests use a pretend strip and a pretend Home Assistant, so no hardware is needed. For the tools in `tools/`, copy `.env.example` to `.env` and fill it in.

## License

[MIT](LICENSE). Use it, change it and share it, as long as you keep the copyright notice.

Not affiliated with Philips, LG, LIFX or Home Assistant. Ambilight is a Philips trademark.
