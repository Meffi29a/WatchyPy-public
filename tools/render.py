"""Erzeugt die Bilder in docs/ am Mac: ui.py zeichnet mit Beispieldaten in einen nachgebildeten Bildspeicher.

    python3 tools/render.py          (System-Python, braucht pillow)

tools/font8x8.json enthaelt die benoetigten Zeichen der 8x8-Schrift von MicroPython (8 Zeilen je Zeichen).
"""
import calendar
import json
import sys
import time
import types
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
FONT = json.loads((ROOT / "tools/font8x8.json").read_text())
EPOCH = 946_684_800                       # 2000-01-01, MicroPython zaehlt ab hier
SCALE, BORDER = 3, 28
DEGREE = (".###.", "#...#", "#...#", "#...#", ".###.")      # ellipse(x, y, 2, 2)


class FrameBuffer:
    """Nur was ui.py braucht. 0 = schwarz, 1 = weiss, Zeilen MSB links (MONO_HLSB)."""

    def __init__(self, buf, w, h, fmt=0):
        self.w, self.h = w, h
        self.px = [(buf[y * ((w + 7) // 8) + x // 8] >> (7 - x % 8)) & 1 for y in range(h) for x in range(w)]

    def pixel(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            self.px[y * self.w + x] = c

    def fill(self, c):
        self.px = [c] * (self.w * self.h)

    def fill_rect(self, x, y, w, h, c):
        for j in range(y, y + h):
            for i in range(x, x + w):
                self.pixel(i, j, c)

    def rect(self, x, y, w, h, c):
        self.hline(x, y, w, c)
        self.hline(x, y + h - 1, w, c)
        self.fill_rect(x, y, 1, h, c)
        self.fill_rect(x + w - 1, y, 1, h, c)

    def hline(self, x, y, w, c):
        self.fill_rect(x, y, w, 1, c)

    def ellipse(self, x, y, rx, ry, c):
        for j, row in enumerate(DEGREE):
            for i, ch in enumerate(row):
                if ch == "#":
                    self.pixel(x - 2 + i, y - 2 + j, c)

    def blit(self, other, x, y):
        for j in range(other.h):
            for i in range(other.w):
                self.pixel(x + i, y + j, other.px[j * other.w + i])

    def big_text(self, s, x, y, scale, color=0):
        for ch in s:
            for row, bits in enumerate(FONT[ch]):
                for col in range(8):
                    if bits & (0x80 >> col):
                        self.fill_rect(x + col * scale, y + row * scale, scale, scale, color)
            x += 8 * scale

    def text(self, s, x, y, c=1):
        self.big_text(s, x, y, 1, c)


class Screen(FrameBuffer):
    name = ""

    def __init__(self):
        super().__init__(bytes([255]) * 5000, 200, 200)

    def show(self, full=False):
        img = Image.new("L", (200, 200))
        img.putdata([220 if p else 22 for p in self.px])
        size = 200 * SCALE + 2 * BORDER
        out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        ImageDraw.Draw(out).rounded_rectangle((0, 0, size - 1, size - 1), 34, fill=(38, 38, 40, 255))
        out.paste(img.resize((200 * SCALE,) * 2, Image.NEAREST), (BORDER, BORDER))
        out.save(ROOT / "docs" / (self.name + ".png"))
        print("docs/%s.png" % self.name)


def localtime(s):
    t = time.gmtime(s + EPOCH)
    return (t.tm_year, t.tm_mon, t.tm_mday, t.tm_hour, t.tm_min, t.tm_sec, t.tm_wday, t.tm_yday)


def mktime(t):
    return calendar.timegm(tuple(t[:6]) + (0, 0, 0)) - EPOCH


def load_ui():
    """ui.py und store.py laden, die Uhr-Module durch Attrappen ersetzen."""
    def module(name, **kw):
        sys.modules[name] = m = types.ModuleType(name)
        m.__dict__.update(kw)
        return m

    module("framebuf", FrameBuffer=FrameBuffer, MONO_HLSB=0)
    module("epd", BLACK=0, WHITE=1)
    module("config", SYNC_MINUTES=60, MINUTE_STEP=1)
    module("hw", battery_v=lambda: 3.88, battery_shown=lambda v: 76, battery_pct=lambda v: 76,
           button=lambda: "back", wait_release=lambda: None)
    module("machine", RTC=lambda: types.SimpleNamespace(
        memory=lambda: b"\0" + (mktime((2026, 12, 11, 9, 22, 0)) // 60).to_bytes(4, "little")))
    time.sleep_ms, time.ticks_ms, time.ticks_diff = (lambda ms: None), (lambda: 0), (lambda a, b: a - b)
    time.localtime, time.mktime = localtime, mktime
    sys.path.insert(0, str(ROOT))
    import store
    import ui
    return ui, store


class Log:
    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass

    def read(self):
        return "1 3 3 3 2 ok=True"


def main():
    ui, store = load_ui()
    now_t = (2026, 12, 11, 4, 9, 41, 0)               # Freitag, 9:41
    day = mktime((2026, 12, 11, 0, 0, 0))

    def at(days, h, m=0):
        return day + days * 86400 + h * 3600 + m * 60

    temp, rain, code = [30] * 48, [0] * 48, [2] * 48
    for h, t, r, k in ((9, 40, 0, 1), (12, 60, 3, 3), (13, 70, 0, 2), (15, 50, 0, 2), (18, 20, 0, 10)):
        temp[h], rain[h], code[h] = t, r, k
    data = {"sync": 60, "ts": at(0, 9, 22), "iv": [0, 4, 15, 5],
            "w": {"t0": day, "T": temp, "R": rain, "C": code},
            "c": [[at(0, 0), at(1, 0), "Geburtstag Anna", 1],
                  [at(0, 11), at(0, 12), "Zahnarzt Dr. Mueller", 0],
                  [at(0, 19, 30), at(0, 21), "Chorprobe", 0],
                  [at(2, 9), at(2, 10), "Team-Meeting", 0],
                  [at(3, 18), at(3, 19), "Kino mit Anna", 0],
                  [at(5, 0), at(6, 0), "Familienfeier", 1]]}
    store.load = lambda: data
    store.paired = lambda: True
    ui.open = lambda p, *a: Log() if p == "ble.log" else open(p, *a)     # Fenster-Ereignisse im Status
    clock = types.SimpleNamespace(datetime=lambda: now_t)

    d = Screen()
    d.name = "watchface"
    ui.face(d, now_t, 3.88, True, data, 76)
    d.show()
    d.name = "menu"
    ui._draw_menu(d, ("Termine", "Sync jetzt", "Koppeln", "Status", "Messmodus", "Zurueck"), 1)
    d.name = "termine"
    ui.events_screen(d, clock)
    d.name = "status"
    ui.status_screen(d, clock)
    d.name = "koppeln"
    ui.message(d, "Code:", "482915", "in der App")


if __name__ == "__main__":
    import os
    os.chdir(ROOT)                                    # ui.icon() liest icons.bin relativ
    main()
