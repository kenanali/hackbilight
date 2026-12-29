"""Read what the LIFX strip is showing right now. Run on the same network as the strip.

    python3 tools/strip.py --ip 192.168.1.50 --mac d0:73:d5:00:00:01            one reading
    python3 tools/strip.py --ip ... --mac ... --watch    a reading every second, until Ctrl+C
"""
import argparse
import os
import socket
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "appdaemon", "apps"))
import tv_ambilight as app

ap = argparse.ArgumentParser()
ap.add_argument("--ip", required=True, help="the strip's address, from the LIFX app or your router")
ap.add_argument("--mac", required=True, help="starts with d0:73:d5")
ap.add_argument("--port", type=int, default=app.PORT)
ap.add_argument("--watch", action="store_true")
a = ap.parse_args()
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.settimeout(1)
while True:
    zones = app.read_zones(sock, (a.ip, a.port), a.mac)
    if not zones:
        sys.exit("The strip did not answer. Same network? Is the IP still right?")
    print(f"{len(zones)} zones, as hue/saturation%/brightness%, from bottom left, over the top, to bottom right:")
    print(" ".join(f"{h * 360 // 65535}/{s * 100 // 65535}/{v * 100 // 65535}" for h, s, v, _ in zones))
    if not a.watch:
        break
    time.sleep(1)
