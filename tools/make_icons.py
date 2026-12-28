#!/usr/bin/env python3
"""Erzeugt icons.bin (Wetterbilder 32x32) aus dem Projekt esphome-for-watchy.

  python3 tools/make_icons.py ~/Documents/GIT/esphome-for-watchy

Die Bilder sind die Material-Design-Symbole, die auch das alte Projekt benutzt, 1 Bit, Tinte = 0
(passt zu epd.py: BLACK = 0). Reihenfolge = Nummer im Programm (siehe ui.ICONS).
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

SIZE = 32
# Nummer -> (Name, Code-Punkt in der MDI-Schrift). Nacht-Varianten stehen ab Nummer 10.
GLYPHS = [
    ("sunny", 0xF0599), ("partly-cloudy", 0xF0595), ("cloudy", 0xF0590), ("rainy", 0xF0597),
    ("lightning-rainy", 0xF067E), ("snowy", 0xF0598), ("fog", 0xF0591), ("pouring", 0xF0596),
    ("partly-rainy", 0xF0F33), ("snowy-rainy", 0xF067F),
    ("night", 0xF0594), ("night-partly-cloudy", 0xF0F31),
]


def render(font, cp):
    big = 256
    img = Image.new("L", (big, big), 255)
    ImageDraw.Draw(img).text((big // 2, big // 2), chr(cp), font=font, fill=0, anchor="mm")
    box = Image.eval(img, lambda v: 255 - v).getbbox() or (0, 0, big, big)
    img = img.crop(box)
    scale = (SIZE - 2) / max(img.size)
    img = img.resize((max(1, round(img.width * scale)), max(1, round(img.height * scale))), Image.LANCZOS)
    out = Image.new("L", (SIZE, SIZE), 255)
    out.paste(img, ((SIZE - img.width) // 2, (SIZE - img.height) // 2))
    return out.point(lambda v: 0 if v < 140 else 255, "1")


def pack(img):
    """MONO_HLSB: 8 Pixel pro Byte, links = hoechstes Bit. Pixel 1 = weiss."""
    px = img.load()
    data = bytearray()
    for y in range(img.height):
        for xb in range(0, img.width, 8):
            data.append(sum((1 if xb + i >= img.width or px[xb + i, y] else 0) << (7 - i) for i in range(8)))  # Rest = weiss
    return bytes(data)


def main(root):
    font = ImageFont.truetype(os.path.join(root, "fonts/mdi/fonts/materialdesignicons-webfont.woff"), 200)
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    icons = [render(font, cp) for _, cp in GLYPHS]
    open(os.path.join(here, "icons.bin"), "wb").write(b"".join(pack(i) for i in icons))
    sheet = Image.new("L", (SIZE * 6 + 14, SIZE * 2 + 6), 255)
    for n, i in enumerate(icons):
        sheet.paste(i.convert("L"), (2 + n % 6 * (SIZE + 2), 2 + n // 6 * (SIZE + 2)))
    sheet.resize((sheet.width * 4, sheet.height * 4), Image.NEAREST).save(os.path.join(here, "tools", "icons-preview.png"))


main(os.path.expanduser(sys.argv[1] if len(sys.argv) > 1 else "~/Documents/GIT/esphome-for-watchy"))
