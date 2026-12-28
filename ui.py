"""Alles, was auf dem Display zu sehen ist: Zifferblatt, Menue, Meldungen."""
import framebuf
from time import localtime, sleep_ms, ticks_ms, ticks_diff

import config as c
import hw
import store
from epd import BLACK, WHITE

DAYS = ("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So")


def _battery_icon(d, x, y, pct):
    d.rect(x, y, 30, 10, BLACK)
    d.fill_rect(x + 30, y + 3, 3, 4, BLACK)
    d.fill_rect(x + 2, y + 2, 26 * pct // 100, 6, BLACK)


# Wetterbilder: icons.bin (tools/make_icons.py), 32x32, Nummer = Wettercode 0-9, Nacht: 10 (Mond), 11 (Mond+Wolke)
_NIGHT = {0: 10, 1: 11}
# Symbol fuer ganztaegige Termine: Zahl 24 in einem Kreispfeil (20x20, eigene Zeichnung).
# Zeichnung (# = schwarz):
# ....................
# ......#######.......
# .....##......###....
# ...##..........####.
# ...#............##..
# ..#.............#...
# .##..###.....#......
# .#..#...#...##......
# .#......#..#.#......
# .#.....#..#..#......
# .#....#...#####.....
# .#...#.......#......
# .#..#####....#......
# .##..............#..
# ..#..............#..
# ...#............#...
# ...##..........##...
# .....##......##.....
# ......########......
# ....................
ICON24 = framebuf.FrameBuffer(bytearray(b'\xff\xff\xff\xfc\x07\xff\xf9\xf8\xff\xe7\xfe\x1f\xef\xff?\xdf\xff\x7f\x98\xfb\xff\xb7s\xff\xbfk\xff\xbe\xdb\xff\xbd\xc1\xff\xbb\xfb\xff\xb0{\xff\x9f\xff\xbf\xdf\xff\xbf\xef\xff\x7f\xe7\xfe\x7f\xf9\xf9\xff\xfc\x03\xff\xff\xff\xff'), 20, 20, framebuf.MONO_HLSB)


def icon(d, code, x, y):
    """Wetterbild 32x32. code 0-9, +10 = Nacht (dann gibt es fuer 0 und 1 eigene Bilder)."""
    n = code % 10
    if code >= 10:
        n = _NIGHT.get(n, n)
    try:
        with open("icons.bin", "rb") as f:
            f.seek(n * 128)
            buf = bytearray(f.read(128))
    except OSError:
        return
    d.blit(framebuf.FrameBuffer(buf, 32, 32, framebuf.MONO_HLSB), x, y)


def _grad(d, x, y):
    d.ellipse(x, y, 2, 2, BLACK)


def _event_line(d, e, now, y):
    start, end, title = e[0], e[1], e[2]
    allday = len(e) > 3 and e[3]
    day = now - now % 86400
    h, m = start % 86400 // 3600, start % 86400 // 60 % 60
    wd = (start // 86400 + 5) % 7            # 2000-01-01 war ein Samstag
    if allday:
        when = "heute" if start <= now else DAYS[wd]
    elif start <= now:
        when = "jetzt"
    elif start - start % 86400 == day:
        when = "%02d:%02d" % (h, m)
    else:
        when = "%s %02d:%02d" % (DAYS[wd], h, m)
    d.text(("%s %s" % (when, title))[:21], 4, y, BLACK)     # 21 Zeichen: rechts bleibt Platz fuer das 24h-Symbol


def face(d, t, v, valid=True, data=None, pct=None):
    """Zifferblatt: Datum, Uhrzeit, Termine, Wetter."""
    data = data or {}
    d.fill(WHITE)
    year, mon, day, wd, h, mi, _ = t
    now = store.now_s(t)
    pct = hw.battery_pct(v) if pct is None else pct
    d.text("%s %02d.%02d.%02d" % (DAYS[wd], day, mon, year % 100) if valid else "Zeit setzen", 4, 0, BLACK)
    d.text("%d%%" % pct, 126, 1, BLACK)
    _battery_icon(d, 164, 0, pct)
    if valid:
        d.big_text("%d" % h, 88 - 40 * len(str(h)), 11, 5)       # Stunde rechtsbuendig vor dem Doppelpunkt
        d.big_text("%02d" % mi, 112, 11, 5)
        d.fill_rect(98, 23, 6, 6, BLACK)
        d.fill_rect(98, 37, 6, 6, BLACK)
    else:
        d.big_text("--:--", 8, 11, 5)
    d.hline(0, 51, 200, BLACK)

    events = store.next_events(data.get("c"), now)
    if events:
        for i, e in enumerate(events):
            _event_line(d, e, now, 55 + i * 11)
    else:
        d.text("Keine Termine" if data.get("c") is not None else "Noch kein Abgleich", 4, 55, BLACK)
    if store.allday_today(data.get("c"), now):
        d.blit(ICON24, 179, 54)               # ganztaegiger Termin heute: Menue -> Termine
    d.hline(0, 88, 200, BLACK)

    w = data.get("w")
    cur = store.hour(w, now)
    if not cur:
        d.text("Keine Wetterdaten", 4, 101, BLACK)
        return
    s = "%d" % round(cur[0])
    d.big_text(s, 4, 92, 3)
    x = 4 + 24 * len(s)
    _grad(d, x + 4, 95)
    d.big_text("C", x + 10, 92, 3)
    mx = store.max_temp(w, now)
    rain = store.rain_today(w, now)
    if mx is not None:
        d.text("Max12h %dC" % round(mx), 108, 93, BLACK)
    if rain is not None:
        d.text("Regen heute", 108, 105, BLACK)
        d.text("%.1f mm" % rain, 108, 115, BLACK)
    for k in range(4):                        # jetzt, +3h, +6h, +9h
        x0 = 1 + k * 50
        item = store.hour(w, now, k * 3)
        d.text("jetzt" if k == 0 else "%dh" % ((h + k * 3) % 24), x0 + 5, 131, BLACK)
        if item:
            icon(d, item[2], x0 + 6, 142)
            t = "%d" % round(item[0])
            d.big_text(t, x0 + 4, 186, 2)
            _grad(d, x0 + 4 + 16 * len(t) + 3, 188)
            if item[1] > 0:
                d.text("%.1fmm" % item[1], x0 + 5, 177, BLACK)


def message(d, *lines, full=False):
    d.fill(WHITE)
    y = 80 - 6 * len(lines)
    for line in lines:
        d.big_text(line, max(0, (200 - 16 * len(line)) // 2), y, 2)
        y += 24
    d.show(full)


def text_screen(d, raw):
    """Freien Text (bytes) umbrochen anzeigen, 12 Zeichen pro Zeile, max. 8 Zeilen."""
    try:
        s = str(raw, "utf8")
    except UnicodeError:
        s = "?"
    s = "".join(ch if 32 <= ord(ch) < 127 else "?" for ch in s)    # der Font kennt nur ASCII
    lines, line = [], ""
    for word in s.split(" "):
        while len(word) > 12:
            if line:
                lines.append(line)
                line = ""
            lines.append(word[:12])
            word = word[12:]
        if len(line) + len(word) + (1 if line else 0) > 12:
            lines.append(line)
            line = word
        else:
            line = (line + " " + word) if line else word
    lines.append(line)
    d.fill(WHITE)
    for i, text in enumerate(lines[:8]):
        d.big_text(text, 4, 4 + i * 24, 2)
    d.show(False)


def low_battery(d, v):
    message(d, "Akku leer", "%.2f V" % v, "Laden!", full=True)


def events_screen(d, rtc):
    """Alle Termine (auch ganztaegige, markiert mit dem 24h-Symbol), 8 pro Seite. Hoch/Runter = blaettern."""
    now = store.now_s(rtc.datetime())
    ev = [e for e in (store.load().get("c") or []) if e[1] > now]
    per, page = 8, 0
    hw.wait_release()
    while True:
        pages = max(1, (len(ev) + per - 1) // per)
        d.fill(WHITE)
        d.text("Termine %d/%d" % (page + 1, pages), 4, 2, BLACK)
        d.hline(0, 12, 200, BLACK)
        if not ev:
            d.text("Keine Termine", 4, 24, BLACK)
        for i, e in enumerate(ev[page * per:(page + 1) * per]):
            y = 16 + i * 23
            t = localtime(e[0])
            allday = len(e) > 3 and e[3]
            d.text("%s %02d.%02d. %s" % (DAYS[t[6]], t[2], t[1], "ganztaegig" if allday else "%02d:%02d" % (t[3], t[4])), 4, y, BLACK)
            d.text(e[2][:21], 4, y + 10, BLACK)
            if allday:
                d.blit(ICON24, 179, y)
        d.show(False)
        start = ticks_ms()
        b = None
        while not b and ticks_diff(ticks_ms(), start) < 20000:
            b = hw.button()
            sleep_ms(30)
        if not b or b in ("back", "menu"):
            return
        hw.wait_release()
        if b == "down" and (page + 1) * per < len(ev):
            page += 1
        elif b == "up" and page > 0:
            page -= 1


def _when(ts, now):
    """Zeitpunkt (lokale Sekunden seit 2000) als Text: 'heute 21:24', 'gestern 21:24' oder 'Fr 30.10. 21:24'."""
    if ts is None:
        return "nie"
    t = localtime(ts)
    day = now - now % 86400
    hm = "%02d:%02d" % (t[3], t[4])
    if ts >= day:
        return "heute " + hm
    if ts >= day - 86400:
        return "gestern " + hm
    return "%s %02d.%02d. %s" % (DAYS[t[6]], t[2], t[1], hm)


def status_screen(d, rtc):
    """Akku, Kopplung und Abgleich auf einen Blick (zum Nachsehen, ob der Abgleich im Hintergrund klappt)."""
    import machine
    v = hw.battery_v()
    data = store.load()
    now = store.now_s(rtc.datetime())
    interval = data.get("sync", c.SYNC_MINUTES)
    last = int.from_bytes((bytes(machine.RTC().memory()) + bytes(5))[1:5], "little")   # letzter Versuch (Minuten)
    try:
        with open("ble.log") as f:
            log = f.read().strip()
    except OSError:
        log = "-"
    lines = [
        "Akku  %.2f V  %d%%" % (v, hw.battery_shown(v)),
        "Gekoppelt: %s" % ("ja" if store.paired() else "NEIN"),
        "Abgleich: %s min" % interval,
        "Anzeige: alle %d min" % store.step(data, rtc.datetime()[4]),
        "Letzter Abgleich:",
        "  " + _when(data.get("ts"), now),
        "Letzter Versuch:",
        "  " + (_when(last * 60, now) if last else "nie"),
        "Fenster-Ereignisse:",
        "  " + log[-22:],
    ]
    d.fill(WHITE)
    d.text("Status", 4, 2, BLACK)
    d.hline(0, 12, 200, BLACK)
    for i, line in enumerate(lines):
        d.text(line[:24], 4, 18 + i * 14, BLACK)
    d.show(False)
    start = ticks_ms()
    while ticks_diff(ticks_ms(), start) < 20000 and not hw.button():
        sleep_ms(50)
    hw.wait_release()


VISIBLE = 6


def _draw_menu(d, items, sel):
    top = max(0, sel - VISIBLE + 1)
    d.fill(WHITE)
    d.big_text("Menue", 8, 6, 2)
    if top > 0:
        d.text("^", 190, 10, BLACK)
    if top + VISIBLE < len(items):
        d.text("v", 190, 190, BLACK)
    d.hline(0, 26, 200, BLACK)
    for row, name in enumerate(items[top:top + VISIBLE]):
        y = 34 + row * 27
        if top + row == sel:
            d.fill_rect(0, y - 4, 200, 24, BLACK)
            d.big_text(name, 12, y, 2, WHITE)
        else:
            d.big_text(name, 12, y, 2)
    d.show(False)


def menu(d, rtc):
    """Tasten: hoch/runter = waehlen, MENU = ok, BACK = raus. Nach 15 s ohne Taste automatisch zu."""
    items = ("Termine", "Sync jetzt", "Koppeln", "Status", "Messmodus", "Zurueck")
    sel = 0
    hw.wait_release()
    _draw_menu(d, items, sel)
    last = ticks_ms()
    while ticks_diff(ticks_ms(), last) < 15000:
        b = hw.button()
        if not b:
            sleep_ms(30)
            continue
        last = ticks_ms()
        hw.wait_release()
        if b == "up":
            sel = (sel - 1) % len(items)
        elif b == "down":
            sel = (sel + 1) % len(items)
        elif b == "back":
            return
        elif b == "menu":
            name = items[sel]
            if name == "Termine":
                events_screen(d, rtc)
            elif name == "Sync jetzt":
                import ble
                ble.sync_now(d, rtc)
            elif name == "Koppeln":
                import ble
                ble.pair(d, rtc)
            elif name == "Status":
                status_screen(d, rtc)
            elif name == "Messmodus":
                import discharge
                discharge.start(d)
            else:           # "Zurueck": Menue verlassen (main zeichnet voll neu)
                return
            last = ticks_ms()
        _draw_menu(d, items, sel)
