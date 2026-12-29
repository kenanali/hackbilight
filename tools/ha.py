"""Small remote control for the ambilight, through Home Assistant's own API.

Needs HA_URL, HA_TOKEN, TV_ENTITY and LIGHT_ENTITY in the environment (see .env.example).
    python3 tools/ha.py status
    python3 tools/ha.py on | off
    python3 tools/ha.py patterns [--start 5] [--minutes 4]   show the test patterns on the TV
"""
import argparse
import json
import os
import sys
import time
import urllib.request

TV = os.environ.get("TV_ENTITY", "media_player.lg_tv")
LIGHT = os.environ.get("LIGHT_ENTITY", "light.tv_strip")
SWITCH = "input_boolean.tv_ambilight"


def call(path, body=None):
    url, token = os.environ.get("HA_URL"), os.environ.get("HA_TOKEN")
    if not url or not token:
        sys.exit("Set HA_URL and HA_TOKEN first (see .env.example).")
    req = urllib.request.Request(url.rstrip("/") + path, headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
                                 data=None if body is None else json.dumps(body).encode())
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read() or b"null")


ap = argparse.ArgumentParser()
ap.add_argument("what", choices=["status", "on", "off", "patterns"])
ap.add_argument("--start", type=int, default=1, help="first pattern, 1 to 8")
ap.add_argument("--minutes", type=float, default=4, help="how long to keep the screensaver away")
a = ap.parse_args()
if a.what == "status":
    for e in (TV, SWITCH, "input_number.tv_ambilight_brightness", LIGHT):
        print(f"{e}: {call('/api/states/' + e)['state']}")
elif a.what in ("on", "off"):
    call(f"/api/services/input_boolean/turn_{a.what}", {"entity_id": SWITCH})
    print("TV Ambilight", a.what)
else:
    # The changing ?r= makes the TV reload the page instead of returning to the old tab.
    page = f"{os.environ.get('HA_URL', '').rstrip('/')}/local/tvtest.html?r={int(time.time())}#{a.start}"
    call("/api/services/webostv/command?return_response", {"entity_id": TV, "command": "system.launcher/open", "payload": {"target": page}})
    print("Patterns are on the TV, 25 seconds each. Pressing the red button every 45 s to keep the screensaver away.")
    end = time.time() + a.minutes * 60
    while time.time() + 45 < end:
        time.sleep(45)
        call("/api/services/webostv/button", {"entity_id": TV, "button": "RED"})
    print("Done.")
