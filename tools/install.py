#!/usr/bin/env python3
"""Hilfsprogramm fuer den Mac. Drei Schritte:

  python3 tools/install.py flash micropython.bin   # einmalig: MicroPython auf die Uhr
  python3 tools/install.py upload                  # Programm hochladen (und Uhr neu starten)
  python3 tools/install.py time                    # Mac-Uhrzeit auf die Uhr uebertragen

Voraussetzung: esptool und mpremote (siehe README).
"""
import argparse
import glob
import os
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Diese Module werden vor dem Hochladen zu .mpy uebersetzt (schnellerer Start bei jedem Aufwachen).
MODULES = ["app", "config", "hw", "epd", "pcf8563", "ui", "ble", "store", "discharge"]
PLAIN = ["boot.py", "main.py", "icons.bin"]      # unveraendert hochladen (boot/main muessen .py bleiben)
# Frueher auf der Uhr, werden beim Hochladen entfernt (WLAN gibt es nicht mehr, Module liegen jetzt als .mpy dort)
OBSOLETE = ["net.py", "secrets.py"] + [m + ".py" for m in MODULES]


def find_port():
    ports = sorted(glob.glob("/dev/cu.usbserial*") + glob.glob("/dev/cu.SLAB*") + glob.glob("/dev/cu.wchusb*"))
    if not ports:
        sys.exit("Keine Uhr gefunden. USB-Kabel dran? (Ports: /dev/cu.usbserial-*)")
    return ports[0]


def tool(name):
    local = os.path.join(ROOT, ".venv", "bin", name)
    return local if os.path.exists(local) else (shutil.which(name) or sys.exit(f"{name} fehlt, siehe README"))


def run(*cmd, check=True):
    print("$", " ".join(cmd))
    subprocess.run(cmd, check=check)


def mp(*args, check=True):
    run(tool("mpremote"), "connect", find_port(), *args, check=check)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["flash", "upload", "time"])
    p.add_argument("firmware", nargs="?")
    a = p.parse_args()

    if a.action == "flash":
        if not a.firmware:
            sys.exit("Firmware fehlt. ESP32_GENERIC .bin laden von https://micropython.org/download/ESP32_GENERIC/")
        port = find_port()
        esptool = shutil.which("esptool") or tool("esptool.py")
        run(esptool, "--port", port, "erase_flash")
        run(esptool, "--chip", "esp32", "--port", port, "--baud", "460800", "write_flash", "-z", "0x1000", a.firmware)
    elif a.action == "upload":
        print("Falls die Uhr schlaeft: eine Taste druecken, dann sofort starten (sie ist dann ~15 s wach).")
        with tempfile.TemporaryDirectory() as tmp:
            for m in MODULES:
                out = os.path.join(tmp, m + ".mpy")
                run(tool("mpy-cross"), "-o", out, os.path.join(ROOT, m + ".py"))
                mp("fs", "cp", out, ":" + m + ".mpy")
        for f in PLAIN:
            mp("fs", "cp", os.path.join(ROOT, f), ":" + f)
        for f in OBSOLETE:
            mp("fs", "rm", ":" + f, check=False)
        mp("reset")
    else:
        t = time.localtime()
        code = "import hw, pcf8563; pcf8563.PCF8563(hw.i2c()).set(%d,%d,%d,%d,%d,%d)" % t[:6]
        mp("exec", code)
        mp("reset")


if __name__ == "__main__":
    main()
