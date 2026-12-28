#!/usr/bin/env python3
"""Prueft, ob der Mac die Uhr per Bluetooth Low Energy sieht.

  .venv/bin/python tools/ble_test.py

Ablauf: Skript starten, dann EINE TASTE an der Uhr druecken. Die Uhr sendet 30 s lang
ein BLE-Signal "WatchyPy-Test", der Mac sucht es und zeigt die Signalstaerke.
Beim ersten Start fragt macOS nach der Bluetooth-Berechtigung fuer das Terminal: erlauben.
Voraussetzung: .venv mit mpremote und bleak (pip install bleak).
"""
import asyncio
import glob
import os
import subprocess
import sys
import time

from bleak import BleakScanner

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAME = "WatchyPy-Test"
WATCH_CODE = """
import bluetooth, time
ble = bluetooth.BLE(); ble.active(True)
name = b'WatchyPy-Test'
ble.gap_advertise(100000, adv_data=bytes([2, 1, 6, len(name) + 1, 9]) + name)
print('sendet')
time.sleep(30)
ble.gap_advertise(None); ble.active(False); print('fertig')
"""


def start_watch():
    ports = glob.glob("/dev/cu.usbserial*")
    if not ports:
        sys.exit("Keine Uhr per USB gefunden.")
    print("Druecke jetzt eine Taste an der Uhr ...")
    deadline = time.time() + 60
    while time.time() < deadline:
        p = subprocess.Popen([os.path.join(ROOT, ".venv/bin/mpremote"), "connect", ports[0], "exec", WATCH_CODE],
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        time.sleep(4)
        if p.poll() is None:          # laeuft noch = Uhr ist wach und sendet
            print("Uhr sendet.")
            return p
        time.sleep(1)
    sys.exit("Uhr nicht aufgewacht (Taste gedrueckt?).")


async def scan():
    seen = {}

    def cb(dev, adv):
        seen[dev.address] = (adv.local_name or dev.name, adv.rssi)

    async with BleakScanner(cb):
        await asyncio.sleep(15)
    hits = [(n, r) for n, r in seen.values() if n == NAME]
    print("Bluetooth-Geraete in der Umgebung:", len(seen))
    if hits:
        print("ERFOLG: Uhr gefunden, Signalstaerke %d dBm" % hits[0][1])
    else:
        print("Uhr NICHT gefunden.")


if __name__ == "__main__":
    watch = start_watch()
    try:
        asyncio.run(scan())
    finally:
        watch.terminate()
