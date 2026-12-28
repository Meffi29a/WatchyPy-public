"""Bluetooth: Kopplung mit dem iPhone (6-stelliger Code) und regelmaessiger Abgleich.

Sicherheit (bewusst einfach, es genuegt Naehe):
  Koppeln   Die Uhr zeigt einen 6-stelligen Code. Die App sendet ihn, die Uhr erzeugt einen
            Zufallsschluessel (16 Byte) und gibt ihn einmal an die App. Er liegt in key.bin.
            Das Funkprotokoll ist dabei NICHT verschluesselt: Wer beim Koppeln (wenige Sekunden)
            in Reichweite mitliest, koennte den Schluessel sehen.
  Abgleich  Bei jeder Verbindung nennt die Uhr eine neue Zufallszahl (Feld "n" im Info-Eintrag).
            Die App stellt der Nachricht 64 Hex-Zeichen HMAC-SHA256(schluessel, zahl + json) voran.
            Der Beweis deckt also den ganzen Inhalt ab. Passt er nicht, ignoriert die Uhr alles.
            Mitgeschnittene Nachrichten lassen sich nicht wiederverwenden.
  Die Verbindung ist nicht verschluesselt: Termine/Wetter koennte ein Mithoerer in Reichweite lesen.

Nachrichten vom Handy (DATA, in Stuecken): erstes Stueck [1, laenge_hi, laenge_lo, daten...],
weitere Stuecke [0, daten...]. Inhalt ist JSON, siehe store.py (beim Abgleich mit dem Beweis davor,
beim Koppeln ohne). Zusaetzlich:
  p    Kopplungscode (nur im Menue "Koppeln")
  now  [jahr, monat, tag, std, min, sek]  Uhr stellen
  sync Intervall in Minuten
  t    Text zum Anzeigen (Test)
  img  Bild fuer das ausgeschaltete Display (base64, 5000 Byte), siehe store.py
"""
import bluetooth
import hashlib
import json
import os
from time import sleep_ms, ticks_ms, ticks_diff

import hw
import store

SERVICE = bluetooth.UUID("5a1c0001-7a1c-4e5e-9a3b-0a7c4e570001")
DATA = bluetooth.UUID("5a1c0002-7a1c-4e5e-9a3b-0a7c4e570001")
INFO = bluetooth.UUID("5a1c0003-7a1c-4e5e-9a3b-0a7c4e570001")
NAME = b"WatchyPy"
# Funksignal: Flags + 128-Bit-Dienstkennung (damit iOS im Hintergrund gezielt danach suchen und die App wecken kann),
# der Name steht in der Scan-Antwort.
_SVC = bytes.fromhex("5a1c00017a1c4e5e9a3b0a7c4e570001")
ADV = bytes([2, 1, 6, 17, 7]) + bytes(_SVC[15 - i] for i in range(16))      # Kennung "rueckwaerts" (little endian)
RESP = bytes([len(NAME) + 1, 9]) + NAME

MAX_MSG = 8192          # laengere Nachrichten verwirft die Uhr schon beim ersten Stueck (Speicher!)
DEBUG = False


def _p(*a):
    if DEBUG:
        print(*a)


class _Link:
    """Zustand einer Bluetooth-Sitzung (wird vom Interrupt befuellt, von der Hauptschleife gelesen)."""

    def __init__(self):
        self.conn = None
        self.msgs = []
        self.buf = None
        self.need = 0
        self.events = []
        self.nonce = os.urandom(8).hex()
        self.key = store.load_key()
        self.code = None        # Kopplungscode (nur im Koppel-Menue)
        self.tries = 0
        self.pct = 0
        self.done = False       # Abgleich fertig: nicht mehr werben, sonst verbindet sich das Handy gleich wieder


def _hmac(key, msg):
    """HMAC-SHA256 (MicroPython hat kein hmac-Modul). Schluessel ist kuerzer als der Block (64 Byte)."""
    k = key + bytes(64 - len(key))
    inner = hashlib.sha256(bytes(b ^ 0x36 for b in k))
    inner.update(msg)
    outer = hashlib.sha256(bytes(b ^ 0x5C for b in k))
    outer.update(inner.digest())
    return outer.digest()


def _same(a, b):
    """Vergleich ohne vorzeitigen Abbruch."""
    if len(a) != len(b):
        return False
    r = 0
    for x, y in zip(a, b):
        r |= x ^ y
    return r == 0


def forget():
    """Kopplung loeschen."""
    for f in (store.KEY_FILE, store.BOND_FILE):
        try:
            os.remove(f)
        except OSError:
            pass


def _info(ble, link, h_info, extra=None):
    d = {"n": link.nonce, "p": link.pct}
    if extra:
        d.update(extra)
    ble.gatts_write(h_info, json.dumps(d))


def _start(pairing):
    ble = bluetooth.BLE()
    ble.active(True)
    ble.config(gap_name="WatchyPy")
    link = _Link()
    link.pct = hw.battery_shown(hw.battery_v())
    if pairing:
        link.code = int.from_bytes(os.urandom(4), "big") % 1000000
    ((h_data, h_info),) = ble.gatts_register_services((
        (SERVICE, ((DATA, bluetooth.FLAG_WRITE), (INFO, bluetooth.FLAG_READ))),
    ))
    ble.gatts_set_buffer(h_data, 512)
    _info(ble, link, h_info)

    def irq(event, data):
        _p("irq", event, data[:2])
        if len(link.events) < 60:
            link.events.append(event)
        if event == 1:                                   # Verbindung: neue Zufallszahl
            link.conn = data[0]
            link.nonce = os.urandom(8).hex()
            _info(ble, link, h_info)
        elif event == 2:                                 # getrennt: wieder sichtbar werden
            link.conn = None
            if not link.done:
                try:
                    ble.gap_advertise(100000, ADV, resp_data=RESP)
                except OSError:                          # Fenster ist schon zu
                    pass
        elif event == 3 and data[1] == h_data:           # Daten geschrieben
            chunk = ble.gatts_read(h_data)
            if chunk and chunk[0] == 1 and len(chunk) >= 3:
                link.need = chunk[1] << 8 | chunk[2]
                link.buf = bytearray(chunk[3:]) if link.need <= MAX_MSG else None
            elif link.buf is not None and chunk:
                link.buf += chunk[1:]
            if link.buf is not None and len(link.buf) >= link.need:
                link.msgs.append(bytes(link.buf[:link.need]))
                link.buf = None

    ble.irq(irq)
    return ble, link, h_info


def _write_log(link, ok):
    """Merkt sich, was im letzten Bluetooth-Fenster passiert ist (zur Fehlersuche, per USB lesbar).
    Ereignisse: 1 verbunden, 2 getrennt, 3 Daten."""
    try:
        with open("ble.log", "w") as f:
            f.write("%s ok=%s\n" % (" ".join(str(e) for e in link.events), ok))
    except OSError:
        pass


def _handle(msg, ble, link, h_info, rtc, shown):
    """Eine fertige Nachricht auswerten. True, wenn Daten uebernommen wurden."""
    if msg[:1] == b"{":                                  # Kopplungsversuch (ohne Beweis)
        try:
            m = json.loads(msg)
        except ValueError:
            return False
        if "p" not in m:
            return False
        if link.code is not None and link.tries < 5 and str(m["p"]) == "%06d" % link.code:
            link.key = os.urandom(16)
            store.save_key(link.key)
            _info(ble, link, h_info, {"k": link.key.hex()})
            _p("gekoppelt")
        else:
            link.tries += 1
            _info(ble, link, h_info, {"e": 1})
            _p("falscher code")
        return False
    body = msg[64:]
    if link.key is None or not _same(msg[:64], _hmac(link.key, link.nonce.encode() + body).hex().encode()):
        _p("beweis falsch, ignoriert")
        return False
    try:
        m = json.loads(body)
    except ValueError:
        _p("json kaputt")
        return False
    link.nonce = os.urandom(8).hex()                     # Beweis gilt nur einmal
    _info(ble, link, h_info)
    data = store.load()
    now = store.clean_now(m.get("now"))
    if now:
        rtc.set(*now)
    sync = store.clean_sync(m.get("sync"))
    if sync is not None:
        data["sync"] = sync
    iv = store.clean_iv(m.get("iv"))
    if iv:
        data["iv"] = iv
    img = store.clean_image(m.get("img"))
    if img:
        store.save_image(img)
    w = store.clean_weather(m.get("w"))
    if w:
        data["w"] = w
    c = store.clean_events(m.get("c"))
    if c is not None:
        data["c"] = c
    data["ts"] = store.now_s(rtc.datetime())             # Zeitpunkt des Abgleichs (fuer die Statusanzeige)
    store.save(data)
    if isinstance(m.get("t"), str):
        shown.append(m["t"][:100])
    return True


def _run(d, rtc, seconds, pairing, countdown=False):
    import ui
    ble, link, h_info = _start(pairing)
    ok = False
    try:
        ble.gap_advertise(100000, ADV, resp_data=RESP)
        if d is not None and pairing:
            ui.message(d, "Code:", "%06d" % link.code, "in der App")
        start, shown, tick = ticks_ms(), [], -99
        while ticks_diff(ticks_ms(), start) < seconds * 1000:
            if countdown and d is not None and not ok:
                left = seconds - ticks_diff(ticks_ms(), start) // 1000
                if tick - left >= 5 or tick == -99:         # alle 5 s: man sieht, dass sie noch wartet
                    tick = left
                    ui.message(d, "Sync ...", "noch %d s" % left, "App offen?")
            if d is not None and hw.button() == "back":
                break
            while link.msgs:
                if _handle(link.msgs.pop(0), ble, link, h_info, rtc, shown):
                    ok = link.done = True
                    start = ticks_ms() - (seconds - 2) * 1000   # Notbremse, falls das Handy nicht trennt
            if shown and d is not None:
                ui.text_screen(d, shown.pop(0).encode())
            conn = link.conn
            if ok and conn is not None and not link.msgs:
                sleep_ms(300)                                   # Antwort an das Handy rausgehen lassen
                try:
                    ble.gap_disconnect(conn)
                except OSError:                                 # Handy hat schon selbst getrennt
                    pass
            if ok and link.conn is None and not link.msgs:
                break                                           # getrennt: sofort schlafen gehen
            sleep_ms(50)
        if ok and pairing and d is not None:
            ui.message(d, "Gekoppelt", "Daten da")
            sleep_ms(1500)
        return ok
    finally:
        try:
            ble.gap_advertise(None)
        except OSError:
            pass
        ble.active(False)
        _write_log(link, ok)


def sync(rtc, seconds=15):
    """Kurzes Fenster im normalen Betrieb: True, wenn das Handy Daten geliefert hat."""
    return _run(None, rtc, seconds, False)


def pair(d, rtc, seconds=120):
    """Menue "Koppeln": Code anzeigen, Code und Daten annehmen."""
    return _run(d, rtc, seconds, True)


def sync_now(d, rtc):
    """Menue "Sync jetzt"."""
    import ui
    ok = _run(d, rtc, 30, False, True)
    ui.message(d, "Sync OK" if ok else "Kein Handy")
    sleep_ms(1500)
    return ok
