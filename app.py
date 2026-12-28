"""Ablauf bei jedem Aufwachen:
   Zeit lesen -> naechsten Wecker stellen -> Display aktualisieren -> Tiefschlaf.
Aufgeweckt wird durch den RTC-Alarm (jede Minute) oder eine Taste (dann kommt das Menue).
"""
import machine
import os
from time import localtime, sleep, sleep_ms

import config as c

machine.freq(c.CPU_MHZ * 1_000_000)

import hw
import store
import ui
from epd import EPD
from pcf8563 import PCF8563

COMBO_MS = 3000    # untere Tasten (MENU unten links + DOWN unten rechts) so lange gleichzeitig halten: Display aus bzw. wieder an
DEV_WINDOW_S = 8   # nach Strom-an/Reset bleibt die Uhr 8 s wach, damit man per USB hochladen kann


def next_wake(t, step):
    """(Minute des naechsten Weckens, Minuten Vorsprung der Anzeige).
    Geweckt wird zu vollen Vielfachen des Intervalls (5 min: :00, :05, :10 ...). Die Anzeige geht vor und
    zeigt schon die Zeit des naechsten Weckens: bei 5 min wird aus 12:01 also 12:05."""
    nxt = min((t[5] // step + 1) * step, 60)
    return nxt % 60, nxt - t[5] if step > 1 else 0


def shifted(t, minutes):
    """Das RTC-Tupel um `minutes` Minuten (auf volle Minute) vorgestellt."""
    if not minutes:
        return t
    l = localtime(store.now_s(t) - t[6] + minutes * 60)
    return (l[0], l[1], l[2], l[6], l[3], l[4], l[5])


def _mem():
    """RTC-Speicher (ueberlebt den Tiefschlaf): Byte 0 = Update-Zaehler, Byte 1-4 = letzter Abgleich (Minuten seit 2000),
    Byte 5-10 = geglaettete Akkuspannung (siehe hw.battery_shown)."""
    mem = bytes(machine.RTC().memory())
    return mem if len(mem) >= 11 else mem + bytes(11 - len(mem))


def full_refresh_due(cold_start):
    mem = _mem()
    n = 255 if cold_start or not machine.RTC().memory() else mem[0]
    full = n >= c.FULL_REFRESH_EVERY
    machine.RTC().memory(bytes([0 if full else n + 1]) + mem[1:])
    return full


def sync_due(now_min, data):
    """Ist der naechste Abgleich mit dem Handy faellig? Nur wenn gekoppelt und nicht nachts."""
    interval = data.get("sync", c.SYNC_MINUTES)
    if not interval or not store.paired():
        return False
    last = int.from_bytes(_mem()[1:5], "little")
    return now_min - last >= interval


LOG_FILE = "akku.csv"      # stuendlich: Minuten seit 2000, Spannung in mV, angezeigte Prozent (zum Nachkalibrieren)
LOG_MAX = 60_000           # danach nicht mehr schreiben, damit der Flash nie vollaeuft


def log_battery(now_min, v, pct):
    try:
        try:
            if os.stat(LOG_FILE)[6] > LOG_MAX:
                return
        except OSError:
            pass
        with open(LOG_FILE, "a") as f:
            f.write("%d,%d,%d\n" % (now_min, int(v * 1000), pct))
    except OSError:
        pass


def mark_sync(now_min, ok, interval):
    """Merkt sich den Abgleich. Bei Misserfolg in 15 Minuten nochmal versuchen."""
    value = now_min if ok else now_min - max(0, interval - 15)
    mem = _mem()
    machine.RTC().memory(mem[:1] + max(0, value).to_bytes(4, "little") + mem[5:])


def lower_buttons_held():
    """Wurden MENU und DOWN (die beiden unteren Tasten) COMBO_MS lang gleichzeitig gehalten?"""
    for _ in range(15):                   # die zweite Taste darf etwas spaeter kommen
        if hw.pressed("menu", "down"):
            return hw.hold(("menu", "down"), COMBO_MS)
        if not (hw.pressed("menu") or hw.pressed("down")):
            return False                  # keine untere Taste: normales Menue
        sleep_ms(20)
    return False


def display_off(rtc):
    """Display ausschalten: Bild anzeigen (E-Paper haelt es ohne Strom), danach nur noch Tasten wecken."""
    store.set_off(True)
    rtc.alarm_off()
    d = EPD()
    img = store.load_image()
    if img:
        d.buf[:] = img
    else:
        d.fill(1)
        d.big_text("Display", 40, 70, 3)
        d.big_text("aus", 70, 110, 3)
    d.show(True)
    hw.vibrate(100)
    hw.sleep(timer_wake=False)


def main():
    cold = machine.reset_cause() != machine.DEEPSLEEP_RESET
    if cold and "discharge.on" in os.listdir():
        import discharge      # Messmodus: Uhr entlaeuft absichtlich und schreibt die Spannung mit
        discharge.run()
    button_wake = machine.wake_reason() == machine.EXT1_WAKE
    was_off = store.is_off()
    if button_wake and lower_buttons_held():
        if not was_off:
            display_off(PCF8563(hw.i2c()))
        store.set_off(False)              # nochmal 3 s: Display wieder an, Zifferblatt ganz neu
        hw.vibrate(100)
        button_wake = False
    elif was_off:                         # ausgeschaltet: andere Tasten tun nichts
        if cold:
            sleep(DEV_WINDOW_S)
        hw.sleep(timer_wake=False)

    rtc = PCF8563(hw.i2c())
    t = rtc.datetime()
    valid = rtc.valid()
    v = hw.battery_v()

    if v < c.LOW_BATT_V:
        rtc.alarm_off()
        d = EPD()
        ui.low_battery(d, v)
        hw.sleep(timer_wake=False)

    data = store.load()
    now_min = store.now_s(t) // 60
    if not button_wake and sync_due(now_min, data):
        try:
            import ble
            ok = ble.sync(rtc, c.SYNC_WINDOW_S)
        except Exception as e:       # ein Bluetooth-Fehler darf die Uhr nie wach halten
            print("sync-fehler", e)
            ok = False
        mark_sync(now_min, ok, data.get("sync", c.SYNC_MINUTES))
        t, valid = rtc.datetime(), rtc.valid()
        data = store.load()

    minute, ahead = next_wake(t, store.step(data, t[4]))
    rtc.set_alarm(minute)                 # VOR dem Zeichnen: so geht keine Minute verloren

    d = EPD()
    full = full_refresh_due(cold) or was_off
    if button_wake:
        ui.menu(d, rtc)
        t, valid, v = rtc.datetime(), rtc.valid(), hw.battery_v()
        data = store.load()
        minute, ahead = next_wake(t, store.step(data, t[4]))
        rtc.set_alarm(minute)
        full = True
    shown = shifted(t, ahead)
    pct = hw.battery_shown(v, store.now_s(t) // 60)
    if t[5] == 0:                          # zu jeder vollen Stunde ein Messpunkt
        log_battery(store.now_s(t) // 60, v, pct)
    try:
        ui.face(d, shown, v, valid, data, pct)
    except Exception as e:           # kaputte Daten duerfen nie das Einschlafen verhindern
        print("anzeige-fehler", e)
        try:
            os.remove(store.FILE)
        except OSError:
            pass
        ui.face(d, shown, v, valid, {}, pct)
    d.show(full)

    if cold:
        sleep(DEV_WINDOW_S)
    hw.sleep()


try:
    main()
except Exception as e:               # Notbremse: lieber schlafen als den Akku leeren
    print("fehler", e)
    sleep(DEV_WINDOW_S)
    hw.sleep()
