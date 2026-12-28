"""Treiber fuer die Echtzeituhr PCF8563 (Watchy V2). Die Uhr laeuft weiter, auch wenn der ESP schlaeft."""
from time import mktime, localtime

ADDR = 0x51


def _bcd(n):
    return (n // 10) << 4 | n % 10


def _dec(b):
    return (b >> 4) * 10 + (b & 0x0F)


class PCF8563:
    def __init__(self, i2c):
        self.i2c = i2c

    def valid(self):
        """False, wenn die Uhr zwischendurch ohne Strom war (Zeit unbekannt)."""
        return not self.i2c.readfrom_mem(ADDR, 0x02, 1)[0] & 0x80

    def datetime(self):
        """(jahr, monat, tag, wochentag Mo=0, stunde, minute, sekunde)"""
        d = self.i2c.readfrom_mem(ADDR, 0x02, 7)
        y, mo, day = 2000 + _dec(d[6]), _dec(d[5] & 0x1F), _dec(d[3] & 0x3F)
        h, mi, s = _dec(d[2] & 0x3F), _dec(d[1] & 0x7F), _dec(d[0] & 0x7F)
        wd = localtime(mktime((y, mo, day, 0, 0, 0, 0, 0)))[6]
        return (y, mo, day, wd, h, mi, s)

    def set(self, y, mo, day, h, mi, s=0):
        wd = (localtime(mktime((y, mo, day, 0, 0, 0, 0, 0)))[6] + 1) % 7   # PCF: Sonntag = 0
        self.i2c.writeto_mem(ADDR, 0x02, bytes([
            _bcd(s), _bcd(mi), _bcd(h), _bcd(day), wd, _bcd(mo), _bcd(y % 100)]))

    def set_alarm(self, minute):
        """Naechster Interrupt (Pin geht LOW), wenn die Minute passt. Loescht auch den alten Alarm."""
        # Bit 7 = "dieses Feld ignorieren": nur die Minute zaehlt
        self.i2c.writeto_mem(ADDR, 0x09, bytes([_bcd(minute), 0x80, 0x80, 0x80]))
        self.i2c.writeto_mem(ADDR, 0x01, b"\x02")  # Alarm-Interrupt an (AIE), Alarm-Flag (AF) geloescht

    def alarm_off(self):
        self.i2c.writeto_mem(ADDR, 0x01, b"\x00")
