"""Daten vom Handy (Wetter, Termine) im Flash ablegen und fuer das Zifferblatt auswerten.

Alle Zeiten sind "lokale Sekunden seit 2000-01-01" (genau das, was time.mktime() fuer die
Uhr-Zeit liefert). Das Handy rechnet Zeitzone und Sommerzeit vorher heraus.

data.json:
  sync  Intervall in Minuten
  w     Wetter: t0 = Beginn der ersten Stunde, T = Temperatur in 0.1 Grad, R = Regen in 0.1 mm,
        C = Wettercode (0 klar, 1 heiter, 2 wolkig, 3 Regen, 4 Gewitter, 5 Schnee, 6 Nebel).
        Fehlende Stunden: T = -9999
  c     Termine: [[start, ende, "Titel"], ...]
"""
import binascii
import json
import os
from time import mktime

FILE = "data.json"
KEY_FILE = "key.bin"          # Schluessel der gekoppelten App (16 Byte)
IMAGE_FILE = "aus.bin"        # Bild fuer das ausgeschaltete Display (5000 Byte)
OFF_FILE = "aus.on"           # Marke: Display ist ausgeschaltet
IMAGE_BYTES = 5000            # 200 x 200 Punkte, 1 Bit, Zeile fuer Zeile, MSB links, 1 = weiss (wie der Bildspeicher)
BOND_FILE = "bond.json"       # alt (Bluetooth-Bonding), wird nicht mehr benutzt
MISSING = -9999


def load():
    try:
        with open(FILE) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save(data):
    with open(FILE, "w") as f:
        json.dump(data, f)


def _ints(v, n=None):
    return isinstance(v, list) and (n is None or len(v) == n) and all(type(x) is int for x in v)


def clean_now(v):
    """[jahr, monat, tag, std, min, sek] oder None, wenn unplausibel."""
    if _ints(v, 6) and 2020 <= v[0] <= 2099 and 1 <= v[1] <= 12 and 1 <= v[2] <= 31 \
            and 0 <= v[3] <= 23 and 0 <= v[4] <= 59 and 0 <= v[5] <= 59:
        return v
    return None


def clean_sync(v):
    """Intervall in Minuten (0 = aus) oder None."""
    return v if type(v) is int and (v == 0 or 5 <= v <= 1440) else None


def clean_image(v):
    """Bild als base64-Text (5000 Byte) -> Rohdaten, sonst None."""
    if not isinstance(v, str) or len(v) != (IMAGE_BYTES + 2) // 3 * 4:
        return None
    try:
        raw = binascii.a2b_base64(v)
    except ValueError:
        return None
    return raw if len(raw) == IMAGE_BYTES else None


def save_image(raw):
    with open(IMAGE_FILE, "wb") as f:
        f.write(raw)


def load_image():
    try:
        with open(IMAGE_FILE, "rb") as f:
            raw = f.read()
        return raw if len(raw) == IMAGE_BYTES else None
    except OSError:
        return None


def is_off():
    try:
        os.stat(OFF_FILE)
        return True
    except OSError:
        return False


def set_off(off):
    if off:
        open(OFF_FILE, "w").close()
    elif is_off():
        os.remove(OFF_FILE)


def clean_weather(w):
    """Wetter-Eintrag oder None, wenn er nicht dem Format oben entspricht."""
    if not isinstance(w, dict) or type(w.get("t0")) is not int:
        return None
    t, r, c = w.get("T"), w.get("R"), w.get("C")
    if _ints(t) and _ints(r) and _ints(c) and 0 < len(t) <= 100 and len(t) == len(r) == len(c):
        return {"t0": w["t0"], "T": t, "R": r, "C": c}
    return None


def clean_events(c):
    """Terminliste (hoechstens 30) oder None. Fehlerhafte Eintraege fallen weg."""
    if not isinstance(c, list):
        return None
    out = []
    for e in c[:30]:
        if isinstance(e, list) and 3 <= len(e) <= 4 and type(e[0]) is int and type(e[1]) is int \
                and isinstance(e[2], str):
            out.append([e[0], e[1], e[2][:40]] + ([1 if e[3] else 0] if len(e) > 3 else []))
    return out


def clean_iv(v):
    """Anzeige-Intervalle [von, bis, Minuten im Fenster, Minuten sonst] oder None.
    Das Fenster gilt von Stunde `von` bis `bis` (24 = Mitternacht, von > bis geht ueber Mitternacht)."""
    if _ints(v, 4) and 0 <= v[0] <= 23 and 0 <= v[1] <= 24 and 1 <= v[2] <= 15 and 1 <= v[3] <= 15:
        return v
    return None


def step(data, hour):
    """Anzeige-Intervall in Minuten fuer diese Stunde: aus den Fenstern der App, sonst der Standard aus config.py."""
    iv = clean_iv(data.get("iv"))
    if not iv:
        import config
        return config.MINUTE_STEP
    a, b, inside, outside = iv
    hit = a <= hour < b if a < b else (hour >= a or hour < b) if a > b else False
    return inside if hit else outside


def paired():
    try:
        return os.stat(KEY_FILE)[6] == 16
    except OSError:
        return False


def load_key():
    try:
        with open(KEY_FILE, "rb") as f:
            k = f.read()
        return k if len(k) == 16 else None
    except OSError:
        return None


def save_key(key):
    with open(KEY_FILE, "wb") as f:
        f.write(key)


def now_s(t):
    """RTC-Tupel (jahr, monat, tag, wochentag, std, min, sek) -> lokale Sekunden seit 2000."""
    return mktime((t[0], t[1], t[2], t[4], t[5], t[6], 0, 0))


def _idx(w, now, shift=0):
    i = (now - w["t0"]) // 3600 + shift
    return i if 0 <= i < len(w["T"]) else None


def hour(w, now, shift=0):
    """(temp in Grad, regen mm, code) fuer die Stunde now+shift oder None."""
    if not w:
        return None
    i = _idx(w, now, shift)
    if i is None or w["T"][i] == MISSING:
        return None
    return w["T"][i] / 10, w["R"][i] / 10, w["C"][i]


def max_temp(w, now, hours=12):
    vals = [x[0] for x in (hour(w, now, k) for k in range(hours)) if x]
    return max(vals) if vals else None


def rain_today(w, now):
    """Summe der Regenmenge (mm) von 00:00 bis 24:00 des heutigen Tages (Vergangenheit + Vorhersage)."""
    if not w:
        return None
    day = now - now % 86400
    total, n = 0, 0
    for k in range(24):
        i = (day + k * 3600 - w["t0"]) // 3600
        if 0 <= i < len(w["T"]) and w["T"][i] != MISSING:
            total += w["R"][i]
            n += 1
    return total / 10 if n else None


def _allday(e):
    return len(e) > 3 and e[3]


def next_events(c, now, count=3):
    """Die naechsten Termine mit Uhrzeit, die noch nicht zu Ende sind (ganztaegige zeigt das Menue)."""
    return [e for e in (c or []) if e[1] > now and not _allday(e)][:count]


def allday_today(c, now):
    """Gibt es einen ganztaegigen Termin, der heute laeuft?"""
    day = now - now % 86400
    return any(_allday(e) and e[0] < day + 86400 and e[1] > day for e in (c or []))
