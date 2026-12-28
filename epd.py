"""Treiber fuer das 1.54" E-Paper (200x200, Controller SSD1681, Watchy V2).

Das Display ist ein framebuf: du zeichnest mit fill/text/rect/... und rufst dann show().
Farben: BLACK = 0, WHITE = 1.
Ein E-Paper braucht nur beim Umschalten Strom. Danach haelt es das Bild ohne jeden Strom.
"""
import framebuf
from machine import Pin, SPI
from time import sleep_ms, ticks_ms, ticks_diff

import config as c

W = H = 200
BLACK, WHITE = 0, 1


class EPD(framebuf.FrameBuffer):
    def __init__(self):
        self.buf = bytearray(W * H // 8)
        super().__init__(self.buf, W, H, framebuf.MONO_HLSB)
        self.spi = SPI(2, baudrate=8_000_000, polarity=0, phase=0,
                       sck=Pin(c.PIN_SCK), mosi=Pin(c.PIN_MOSI), miso=Pin(c.PIN_EPD_BUSY))
        self.cs = Pin(c.PIN_EPD_CS, Pin.OUT, value=1)
        self.dc = Pin(c.PIN_EPD_DC, Pin.OUT, value=0)
        self.res = Pin(c.PIN_EPD_RES, Pin.OUT, value=1)
        self.busy = Pin(c.PIN_EPD_BUSY, Pin.IN)
        self.fill(WHITE)

    # --- unterste Ebene -------------------------------------------------
    def _cmd(self, cmd, data=None):
        self.cs(0)
        self.dc(0)
        self.spi.write(bytes([cmd]))
        if data is not None:
            self.dc(1)
            self.spi.write(data)
        self.cs(1)

    def _wait(self):
        t = ticks_ms()
        while self.busy() and ticks_diff(ticks_ms(), t) < 10000:
            sleep_ms(5)

    def _cursor(self):
        self._cmd(0x4E, b"\x00")
        self._cmd(0x4F, b"\x00\x00")

    def _begin(self):
        """Display aufwecken und Grundeinstellungen setzen (RAM-Inhalt bleibt erhalten)."""
        self.res(0)
        sleep_ms(10)
        self.res(1)
        sleep_ms(10)
        self._wait()
        self._cmd(0x12)                    # Software-Reset
        self._wait()
        self._cmd(0x01, b"\xC7\x00\x00")   # 200 Zeilen
        self._cmd(0x3C, b"\x05")           # Rand
        self._cmd(0x18, b"\x80")           # internen Temperatursensor nutzen
        self._cmd(0x11, b"\x03")           # Schreibrichtung
        self._cmd(0x44, b"\x00\x18")       # X-Bereich (Bytes)
        self._cmd(0x45, b"\x00\x00\xC7\x00")  # Y-Bereich
        self._cursor()

    # --- oeffentlich ----------------------------------------------------
    def show(self, full=False):
        """Framebuffer anzeigen.
        full=False: schnell (~0.5 s), kein Blinken, mit der Zeit leichte Geisterbilder.
        full=True:  ~2 s Blinken, danach sauber."""
        self._begin()
        if full:
            self._cmd(0x24, self.buf)
            self._cursor()
            self._cmd(0x26, self.buf)
            self._cmd(0x21, b"\x40\x00")
            self._cmd(0x22, b"\xF7")
            self._cmd(0x20)
            self._wait()
        else:
            self._cmd(0x22, b"\xF8")       # Display-Spannung an
            self._cmd(0x20)
            self._wait()
            self._cmd(0x24, self.buf)      # neues Bild
            self._cmd(0x21, b"\x00\x00")
            self._cmd(0x22, b"\xFC")       # Teil-Update
            self._cmd(0x20)
            self._wait()
            self._cursor()
            self._cmd(0x26, self.buf)      # merken als "altes Bild" fuers naechste Mal
            self._cmd(0x22, b"\x83")       # Display-Spannung aus
            self._cmd(0x20)
            self._wait()
        self._cmd(0x10, b"\x01")           # Tiefschlaf des Displays, Bild bleibt stehen

    def big_text(self, s, x, y, scale, color=BLACK):
        """Text mit dem 8x8-Standardfont vergroessert zeichnen."""
        glyph = bytearray(8)
        g = framebuf.FrameBuffer(glyph, 8, 8, framebuf.MONO_HLSB)
        for ch in s:
            g.fill(0)
            g.text(ch, 0, 0, 1)
            for row in range(8):
                bits = glyph[row]
                if not bits:
                    continue
                for col in range(8):
                    if bits & (0x80 >> col):
                        self.fill_rect(x + col * scale, y + row * scale, scale, scale, color)
            x += 8 * scale
