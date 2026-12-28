"""Kleinkram rund um die Hardware: I2C, Akku, Tasten, Vibration, Tiefschlaf."""
import esp32
import machine
from machine import ADC, I2C, Pin
from time import sleep_ms, ticks_diff, ticks_ms

import config as c

BUTTONS = (("menu", c.PIN_MENU), ("back", c.PIN_BACK), ("up", c.PIN_UP), ("down", c.PIN_DOWN))


def i2c():
    return I2C(0, sda=Pin(c.PIN_SDA), scl=Pin(c.PIN_SCL), freq=400000)


def battery_v():
    adc = ADC(Pin(c.PIN_BATT))
    adc.atten(ADC.ATTN_11DB)
    uv = sum(adc.read_uv() for _ in range(8)) // 8
    return uv * 2 / 1_000_000


# Akku-Kurve: VOLT[i] ist die Spannung, ab der i + 1 Prozent erreicht sind. Die unteren 85 Stufen sind gleich lange
# Zeitfenster aus einer Entladung im Alltag (docs/akku_alltag.csv, 10.-22.11., Start bei ca. 4,0 V, Anzeige faellt
# gleichmaessig ueber die Zeit; Spannung mit laufendem Minimum, leicht geglaettet). Die oberen 15 Stufen (4,0 bis 4,14 V)
# fehlten dort, weil die Uhr nicht ganz voll geladen war: sie sind geschaetzt (nach dem Laden sinkt die Spannung
# ca. 3 mV/h, also etwa 3 h pro Stufe) und sollen aus der naechsten vollen Entladung ersetzt werden.
# Unter 3,337 V steht 0 %, die Uhr schaltet bei ca. 3,2 V ab.
VOLT = (
    3.337, 3.417, 3.428, 3.472, 3.480, 3.489, 3.498, 3.510, 3.521, 3.542,
    3.551, 3.557, 3.563, 3.566, 3.569, 3.580, 3.588, 3.597, 3.606, 3.613,
    3.623, 3.630, 3.641, 3.654, 3.670, 3.685, 3.711, 3.721, 3.729, 3.737,
    3.743, 3.752, 3.758, 3.765, 3.771, 3.777, 3.782, 3.789, 3.792, 3.795,
    3.798, 3.801, 3.809, 3.815, 3.821, 3.827, 3.832, 3.840, 3.853, 3.860,
    3.867, 3.870, 3.873, 3.876, 3.882, 3.885, 3.888, 3.891, 3.894, 3.900,
    3.903, 3.906, 3.909, 3.912, 3.915, 3.921, 3.924, 3.927, 3.930, 3.933,
    3.936, 3.942, 3.945, 3.948, 3.951, 3.954, 3.960, 3.963, 3.966, 3.969,
    3.973, 3.977, 3.988, 3.991, 3.994, 4.004, 4.013, 4.023, 4.033, 4.043,
    4.052, 4.062, 4.072, 4.082, 4.091, 4.101, 4.111, 4.121, 4.130, 4.140,
)

RTC_EMA, RTC_STAMP = 5, 7      # RTC-Speicher: Byte 5-6 = geglaettete Spannung (0,1 mV; 0 = unbekannt), Byte 7-10 = Zeitpunkt (Minuten)
TAU_DOWN = 150                 # Glaettung beim Absinken der Spannung: Zeitkonstante in Minuten ...
TAU_UP = 10                    # ... und beim Steigen (Laden), damit die Anzeige nach dem Laden nicht hinterherhinkt
FOLLOW_BELOW = 20              # unter dieser Anzeige zaehlt die ungeglaettete Spannung


def battery_pct(v):
    """Prozent allein aus der Spannung (Zeitfenster-Tabelle)."""
    n = 0
    for x in VOLT:
        if v < x:
            break
        n += 1
    return n


def battery_shown(v, now_min=None):
    """Prozent fuer die Anzeige, aus einer ueber die Zeit geglaetteten Spannung. Die Spannung sackt nach dem Laden
    anfangs schneller, als der Akku leer wird; die Glaettung blendet das aus. Beim Laden folgt sie schnell nach oben.
    Ohne now_min wird nur der zuletzt gemerkte Wert gelesen."""
    mem = bytes(machine.RTC().memory())
    mem = mem + bytes(max(0, 11 - len(mem)))
    ema = int.from_bytes(mem[RTC_EMA:RTC_EMA + 2], "little") / 10000
    if now_min is None:
        return battery_pct(ema or v)
    stamp = int.from_bytes(mem[RTC_STAMP:RTC_STAMP + 4], "little")
    dt = now_min - stamp
    if not ema or dt < 0:
        ema = v                                    # unbekannt oder Uhr neu gestellt
    else:
        tau = TAU_UP if v > ema else TAU_DOWN
        ema += (v - ema) * dt / (dt + tau)
    machine.RTC().memory(mem[:RTC_EMA] + int(ema * 10000 + 0.5).to_bytes(2, "little")
                         + now_min.to_bytes(4, "little") + mem[RTC_STAMP + 4:])
    raw = battery_pct(v)
    return raw if raw <= FOLLOW_BELOW else battery_pct(ema)


def button():
    """Name der gedrueckten Taste oder None (mit kurzer Entprellung)."""
    for name, pin in BUTTONS:
        if Pin(pin, Pin.IN).value():
            sleep_ms(20)
            if Pin(pin, Pin.IN).value():
                return name
    return None


def pressed(*names):
    """True, wenn alle genannten Tasten (z. B. "back", "down") gerade gedrueckt sind."""
    pins = dict(BUTTONS)
    return all(Pin(pins[n], Pin.IN).value() for n in names)


def hold(names, ms):
    """True, wenn die Tasten ms Millisekunden lang ununterbrochen gleichzeitig gehalten werden."""
    t = ticks_ms()
    while ticks_diff(ticks_ms(), t) < ms:
        if not pressed(*names):
            return False
        sleep_ms(20)
    return True


def wait_release():
    while button():
        sleep_ms(20)


def vibrate(ms=150):
    m = Pin(c.PIN_VIB, Pin.OUT)
    m.on()
    sleep_ms(ms)
    m.off()


def sleep(timer_wake=True):
    """Tiefschlaf: weckt bei jeder Taste und (optional) beim RTC-Alarm."""
    esp32.wake_on_ext1([Pin(p, Pin.IN) for _, p in BUTTONS], esp32.WAKEUP_ANY_HIGH)
    if timer_wake:
        esp32.wake_on_ext0(Pin(c.PIN_RTC_INT, Pin.IN), esp32.WAKEUP_ALL_LOW)
    else:
        esp32.wake_on_ext0(None, esp32.WAKEUP_ALL_LOW)
    machine.deepsleep()
