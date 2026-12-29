"""TV Ambilight: LG screenshot -> edge colours -> LIFX Z zones. No camera, no TV hack.

Uses Home Assistant's existing LG pairing (webostv.command) to grab a small still
about once a second, then fades each LIFX zone to the colour nearest to it.
"""
import colorsys
import io
import ipaddress
import json
import os
import socket
import ssl
import struct
import time
import urllib.parse
import urllib.request

from PIL import Image

try:
    from appdaemon.plugins.hass import Hass
except ImportError:  # allows offline tests
    Hass = object

PORT = 56700
SOURCE = 0x414D4249  # any number; it marks our own LIFX messages
# Defaults for the three calibration settings. Override them in apps.yaml (white, top_shift, mix).
WHITE = 7500  # kelvin
TOP_SHIFT = 0.0  # how far right the strip sits along the top, in screen heights
MIX = (1.0, 1.0, 1.0)  # share of red, green and blue to ask for; lower one that drowns the others
SAVED = "/tmp/tv_ambilight_before.json"  # look before the ambilight took over
OFF_STATES = (None, "off", "unavailable", "unknown", "standby")


# ---------- picture -> colours ----------
def is_private(host):
    """Only ever fetch pictures from a device on the home network."""
    try:
        return ipaddress.ip_address(host or "").is_private
    except ValueError:
        return False


def find_uri(obj):
    if isinstance(obj, dict):
        if isinstance(obj.get("imageUri"), str):
            return obj["imageUri"]
        obj = list(obj.values())
    if isinstance(obj, (list, tuple)):
        for item in obj:
            uri = find_uri(item)
            if uri:
                return uri
    return None


def is_black(img):
    return max(hi for _, hi in img.getextrema()) <= 10


def crop_bars(img, limit=0.16, level=18):
    """Trim black letterbox bars so the lights follow the picture, not the bars."""
    w, h = img.size
    grey = img.convert("L")

    def dark(box):
        return grey.crop(box).getextrema()[1] <= level

    top = bottom = left = right = 0
    while top < h * limit and dark((0, top, w, top + 1)):
        top += 1
    while bottom < h * limit and dark((0, h - bottom - 1, w, h - bottom)):
        bottom += 1
    while left < w * limit and dark((left, 0, left + 1, h)):
        left += 1
    while right < w * limit and dark((w - right - 1, 0, w - right, h)):
        right += 1
    # The row next to a bar is a blend of bar and picture, so drop that too.
    top, bottom, left, right = (n + 1 if n else 0 for n in (top, bottom, left, right))
    return img.crop((left, top, w - right, h - bottom))


def light_average(img):
    """Average as light adds up, so a dark object does not muddy a bright wall."""
    out = []
    for band in img.split():
        hist = band.histogram()
        out.append((sum(n * i * i for i, n in enumerate(hist)) / sum(hist)) ** 0.5)
    return tuple(out)


def edge_colours(img, zones, aspect=16 / 9, reverse=False, depth=0.18):
    """Colours seen from the sofa: up the left side, across the top, down the right."""
    img = img.convert("RGB").resize((160, 90), Image.BOX)
    img = crop_bars(img)
    w, h = img.size
    dx, dy = max(1, int(w * depth)), max(1, int(h * depth))
    total = 2 + aspect
    out = []
    for i in range(zones):
        a, b = i / zones * total, (i + 1) / zones * total
        mid = (a + b) / 2
        half = (b - a) / 2
        if mid < 1:  # left side, bottom to top
            c = 1 - mid
            box = (0, (c - half) * h, dx, (c + half) * h)
        elif mid < 1 + aspect:  # top, left to right
            c = min(1.0, max(0.0, (mid - 1 + TOP_SHIFT) / aspect))
            half /= aspect
            box = ((c - half) * w, 0, (c + half) * w, dy)
        else:  # right side, top to bottom
            c = mid - 1 - aspect
            box = (w - dx, (c - half) * h, w, (c + half) * h)
        x0, y0 = max(0, int(box[0])), max(0, int(box[1]))
        x1, y1 = min(w, max(x0 + 1, round(box[2]))), min(h, max(y0 + 1, round(box[3])))
        x0, y0 = min(x0, x1 - 1), min(y0, y1 - 1)
        out.append(light_average(img.crop((x0, y0, x1, y1))))
    return out[::-1] if reverse else out


def to_hsbk(rgb, brightness, floor=0.10):
    h, s, v = colorsys.rgb_to_hsv(*(max(0, min(255, c)) / 255 for c in rgb))
    s = min(1, max(0, s - 0.06) * 1.25) * min(1, v / 0.03)  # near-white stays white, colours stay honest
    if s:  # white is untouched; only the coloured part is rebalanced
        part = [p * m for p, m in zip(colorsys.hsv_to_rgb(h, 1, 1), MIX)]
        h = colorsys.rgb_to_hsv(*part)[0]
    v = (floor + (1 - floor) * min(1, v / 0.6) ** 0.7) * brightness  # bright scenes hit full, dark ones dim
    return (int(h * 65535), int(min(1, s) * 65535), int(min(1, v) * 65535), WHITE)


# ---------- LIFX local protocol ----------
def packet(mac, kind, payload=b"", res=False):
    target = bytes.fromhex(mac.replace(":", "")) + b"\x00\x00"
    head = struct.pack("<HHI", 36 + len(payload), 0x1400, SOURCE)
    head += target + b"\x00" * 6 + bytes([1 if res else 0, 0])
    head += b"\x00" * 8 + struct.pack("<HH", kind, 0)
    return head + payload


def zones_packet(mac, hsbk, duration_ms):
    body = struct.pack("<IBHB", duration_ms, 1, 0, len(hsbk))
    body += b"".join(struct.pack("<HHHH", *c) for c in hsbk)
    body += b"\x00" * (8 * (82 - len(hsbk)))
    return packet(mac, 510, body)


def read_zones(sock, addr, mac, tries=4):
    for _ in range(tries):
        sock.sendto(packet(mac, 511, res=True), addr)
        end = time.time() + 1
        while time.time() < end:
            try:
                data = sock.recv(2048)
            except OSError:
                break
            if len(data) >= 41 and struct.unpack_from("<H", data, 32)[0] == 512:
                total, _, count = struct.unpack_from("<HHB", data, 36)
                count = min(count, total, 82)
                return [struct.unpack_from("<HHHH", data, 41 + 8 * i) for i in range(count)]
    return None


# ---------- AppDaemon app ----------
class TvAmbilight(Hass):
    def initialize(self):
        global WHITE, TOP_SHIFT, MIX
        WHITE = int(self.args.get("white", WHITE))
        TOP_SHIFT = float(self.args.get("top_shift", TOP_SHIFT))
        MIX = tuple(float(m) for m in self.args.get("mix", MIX))
        self.tv = self.args["tv"]
        self.light = self.args["light"]
        self.switch = self.args["switch"]
        self.level = self.args["brightness"]
        self.mac = self.args["lifx_mac"]
        self.addr = (self.args["lifx_ip"], PORT)
        self.interval = float(self.args.get("interval", 1.0))
        self.reverse = bool(self.args.get("reverse", False))
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.settimeout(1)
        self.ssl = ssl.create_default_context()
        self.ssl.check_hostname = False  # the TV signs its own certificate
        self.ssl.verify_mode = ssl.CERT_NONE
        self.zones = 0
        self.running = self.paused = self.testing = False
        self.timer = self.saved = self.last = self.sent = self.black_since = None
        self.fails = self.frames = 0
        self.listen_state(self.on_change, self.tv)
        self.listen_state(self.on_change, self.switch)
        self.listen_state(self.on_light, self.light)
        self.listen_event(self.on_test, "tv_ambilight_test")
        found = read_zones(self.sock, self.addr, self.mac)
        self.zones = len(found) if found else 0
        self.log(f"Ready. Strip zones: {self.zones or 'no answer yet'}; TV is {self.get_state(self.tv)}")
        self.evaluate()

    def terminate(self):
        if getattr(self, "running", False):
            self.stop("app reload")
        if getattr(self, "sock", None):
            self.sock.close()

    def wanted(self):
        return self.get_state(self.switch) == "on" and self.get_state(self.tv) not in OFF_STATES

    def on_change(self, entity, attribute, old, new, **kwargs):
        if old != new:
            self.paused = False
            self.evaluate()

    def on_light(self, entity, attribute, old, new, **kwargs):
        # Someone switched the strip off while watching: respect that.
        if self.running and new == "off" and old == "on":
            self.paused = True
            self.log("Strip switched off by hand; pausing until it is switched on again")
        elif new == "on" and self.paused:
            self.paused = False

    def evaluate(self):
        if self.wanted() and not self.running:
            self.start()
        elif not self.wanted() and self.running:
            self.stop("TV off or switch off")

    def start(self):
        self.saved = read_zones(self.sock, self.addr, self.mac)
        power = self.power()
        self.was_on = power > 0 if isinstance(power, int) else self.get_state(self.light) == "on"
        self.recall()
        if not self.saved:
            self.log("LIFX strip did not answer; trying again in 30 s", level="WARNING")
            self.run_in(lambda **kw: self.evaluate(), 30)
            return
        self.zones = len(self.saved)
        with open(SAVED, "w") as f:
            json.dump({"zones": self.saved, "on": self.was_on}, f)
        self.running, self.paused = True, False
        self.last = self.sent = self.black_since = None
        self.fails = self.frames = 0
        self.turn_on(self.light)  # always send power on, whatever was reported
        self.log(f"Started on {self.zones} zones")
        self.timer = self.run_in(self.tick, 0.5)

    def stop(self, why):
        self.running = False
        if self.timer:
            self.cancel_timer(self.timer, silent=True)
            self.timer = None
        # Paused means the strip was switched off by hand, so it stays off.
        off = self.paused or not self.was_on
        self.log(f"Stopped ({why}) after {self.frames} pictures; strip goes back to {'off' if off else 'its earlier colour'}")
        if off and not self.paused:
            self.turn_off(self.light)
        # Colours are put back even when off, so the next switch-on looks normal.
        self.sock.sendto(zones_packet(self.mac, self.saved, 0 if off or why == "app reload" else 1500), self.addr)
        if os.path.exists(SAVED):
            os.remove(SAVED)

    def recall(self):
        """After a crash mid-show the strip still wears ambilight colours; use the noted look instead."""
        try:
            with open(SAVED) as f:
                note = json.load(f)
            self.saved, self.was_on = [tuple(z) for z in note["zones"]], bool(note["on"])
        except (OSError, ValueError, KeyError, TypeError):
            pass

    def power(self):
        try:
            self.sock.sendto(packet(self.mac, 20, res=True), self.addr)
            data = self.sock.recv(2048)
            return struct.unpack_from("<H", data, 36)[0] if struct.unpack_from("<H", data, 32)[0] == 22 else "?"
        except OSError:
            return "no answer"

    def brightness(self):
        try:
            return float(self.get_state(self.level)) / 100
        except (TypeError, ValueError):
            return 0.6

    def grab(self):
        reply = self.call_service(
            "webostv/command", entity_id=self.tv, command="tv/executeOneShot",
            payload={"path": "/tmp/ambilight.jpg", "method": "DISPLAY", "format": "JPG",
                     "width": 960, "height": 540},
            return_response=True)
        uri = find_uri(reply)
        if not uri:
            raise RuntimeError(f"TV gave no picture: {str(reply)[:300]}")
        parts = urllib.parse.urlsplit(uri)
        if parts.scheme not in ("http", "https") or not is_private(parts.hostname):
            raise RuntimeError(f"Unexpected picture address: {uri[:120]}")
        with urllib.request.urlopen(uri, timeout=4, context=self.ssl) as resp:
            return Image.open(io.BytesIO(resp.read(8_000_000))).convert("RGB")

    def paint(self, colours, fade):
        if self.last and len(self.last) == len(colours):
            colours = [tuple(0.3 * o + 0.7 * n for o, n in zip(a, b)) for a, b in zip(self.last, colours)]
        self.last = colours
        level = self.brightness()
        want = [to_hsbk(c, level) for c in colours]
        if self.sent and len(self.sent) == len(want):
            # White has no hue: keep the old one, or the fade swings through yellow and green.
            want = [(o[0],) + n[1:] if n[1] < 3000 else n for o, n in zip(self.sent, want)]
        self.sent = want
        self.sock.sendto(zones_packet(self.mac, want, int(fade * 1000)), self.addr)

    def tick(self, **kwargs):
        self.timer = None
        if not self.running:
            return
        began = time.time()
        wait = self.interval
        if not self.paused and not self.testing:
            try:
                img = self.grab()
                self.frames += 1
                self.fails = 0
                if self.frames in (1, 20, 200):
                    self.log(f"Picture {self.frames}: {img.size}, black={is_black(img)}, took {time.time() - began:.2f} s, strip power {self.power()}")
                if is_black(img):
                    self.black_since = self.black_since or began
                else:
                    self.black_since = None
                if self.black_since and began - self.black_since > 20:
                    # Copy-protected apps can come back black: use a soft warm glow instead.
                    self.paint([(45, 31, 15)] * self.zones, 3)
                    wait = 5
                else:
                    self.paint(edge_colours(img, self.zones, reverse=self.reverse),
                               self.interval * 0.65)  # each fade must finish before the next
            except Exception as err:  # keep the loop alive, back off quietly
                self.fails += 1
                if self.fails in (1, 10, 100):
                    self.log(f"No picture ({self.fails}x): {err}", level="WARNING")
                wait = min(60, 2 * self.fails)
        if self.running:
            self.timer = self.run_in(self.tick, max(0.1, wait - (time.time() - began)))

    # Fire the event tv_ambilight_test to check direction: red left, green top, blue right.
    def on_test(self, event_name, data, **kwargs):
        before = read_zones(self.sock, self.addr, self.mac)
        if not before:
            self.log("Test: the strip did not answer", level="WARNING")
            return
        img = Image.new("RGB", (960, 540), (0, 200, 0))
        img.paste((220, 0, 0), (0, 60, 300, 540))
        img.paste((0, 0, 220), (660, 60, 960, 540))
        self.testing = True
        hsbk = [to_hsbk(c, 0.6) for c in edge_colours(img, len(before), reverse=self.reverse)]
        self.sock.sendto(zones_packet(self.mac, hsbk, 500), self.addr)
        self.run_in(self.end_test, float(data.get("seconds", 8)), before=before, sent=hsbk)

    def end_test(self, **kwargs):
        now = read_zones(self.sock, self.addr, self.mac) or []
        ok = len(now) == len(kwargs["sent"]) and all(
            abs(a[0] - b[0]) < 700 or a[0] + 65535 - b[0] < 700 for a, b in zip(now, kwargs["sent"]))
        self.log(f"Test: strip shows what was sent = {ok}; hues {[round(z[0] / 65535 * 360) for z in now]}")
        self.sock.sendto(zones_packet(self.mac, kwargs["before"], 1000), self.addr)
        self.testing = False
