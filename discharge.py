"""Messmodus: die Uhr entlaeuft absichtlich und schreibt alle 30 s die Akkuspannung in discharge.csv.
Als Last (und zum Zuschauen) laeuft Conways Game of Life, jede Generation wird auf dem Display gezeigt.
Starten: Menue -> Messmodus (oder Datei discharge.on auf die Uhr legen und neu starten, tools/discharge.py start).
Beenden: BACK-Taste kurz halten (oder tools/discharge.py stop).
Ein 200-mAh-Akku haelt so grob 4-8 h. Inhalt von discharge.on = Abschaltspannung (Standard 3.2 V)."""
import os
from random import getrandbits
from time import sleep_ms, ticks_diff, ticks_ms

import machine

import hw
from epd import EPD

FILE = "discharge.csv"
STEP_MS = 30_000
GW, GH, CELL, TOP = 50, 46, 4, 16     # Spielfeld 50x46 Zellen a 4 Pixel unter einer Textzeile
MAX_GEN = 400                         # danach neu wuerfeln, damit es nie langweilig wird
FULL_EVERY = 50                       # alle N Bilder ein volles Refresh gegen Geisterbilder


def seed():
    return bytearray(1 if getrandbits(2) == 0 else 0 for _ in range(GW * GH))   # ca. 25 % lebendig


def step(g):
    """Eine Generation auf einem Torus (Raender gehen auf der Gegenseite weiter)."""
    n = bytearray(GW * GH)
    for y in range(GH):
        up, dn = ((y - 1) % GH) * GW, ((y + 1) % GH) * GW
        row = y * GW
        for x in range(GW):
            l, r = (x - 1) % GW, (x + 1) % GW
            k = g[up + l] + g[up + x] + g[up + r] + g[row + l] + g[row + r] + g[dn + l] + g[dn + x] + g[dn + r]
            n[row + x] = 1 if k == 3 or (k == 2 and g[row + x]) else 0
    return n


def draw(d, g, gen, v, secs):
    d.fill(1)
    d.text("Gen %d  %.2fV %dmin" % (gen, v, secs // 60), 0, 4, 0)
    for y in range(GH):
        for x in range(GW):
            if g[y * GW + x]:
                d.fill_rect(x * CELL, TOP + y * CELL, CELL - 1, CELL - 1, 0)


def start(d):
    """Aus dem Menue: erklaeren, bestaetigen lassen, dann loslegen."""
    d.fill(1)
    d.big_text("Messmodus", 20, 10, 2)
    for i, line in enumerate(("Uhr entlaeuft mit", "Game of Life und", "schreibt die Akku-", "spannung mit (ca.",
                              "4-8 h, bis 3.2 V).", "", "Vorher voll laden,", "USB abziehen!", "",
                              "MENU = Start", "BACK = Abbruch", "Beenden: BACK halten")):
        d.text(line, 8, 44 + i * 12, 0)
    d.show(False)
    hw.wait_release()
    t = ticks_ms()
    while ticks_diff(ticks_ms(), t) < 20000:
        b = hw.button()
        if b == "back":
            return
        if b == "menu":
            open("discharge.on", "w").write("3.2")
            try:
                os.remove(FILE)
            except OSError:
                pass
            run()
        sleep_ms(30)


def run():
    try:
        floor = float(open("discharge.on").read().strip() or 3.2)
    except ValueError:
        floor = 3.2
    machine.freq(160_000_000)
    d = EPD()
    g, old, gen, shown = seed(), None, 0, 0
    t0 = ticks_ms()
    last = -STEP_MS
    while True:
        ms = ticks_diff(ticks_ms(), t0)
        if ms - last >= STEP_MS:                      # alle 30 s die Spannung festhalten
            last = ms
            v = hw.battery_v()
            with open(FILE, "a") as f:
                f.write("%d,%.3f\n" % (ms // 1000, v))
            if v < floor:
                break
        if hw.button() == "back":                     # Abbruch von Hand
            break
        draw(d, g, gen, v, ms // 1000)
        d.show(shown % FULL_EVERY == 0)               # jede Generation zeigen
        shown += 1
        n = step(g)
        gen += 1
        if n == g or n == old or not any(n) or gen % MAX_GEN == 0:   # tot, starr oder Zweierschleife
            n, gen = seed(), 0
        g, old = n, g
    os.remove("discharge.on")                         # fertig: normal weiterlaufen, sobald wieder Strom da ist
    machine.reset()
