#!/usr/bin/env python3
"""Akku-Kennlinie messen (Uhr entlaeuft absichtlich).

  python3 tools/discharge.py start [Volt]   # Messmodus einschalten (Abschaltspannung, Standard 3.2)
  python3 tools/discharge.py read           # Messwerte holen und als Tabelle zeigen
  python3 tools/discharge.py stop           # Messmodus ausschalten
  python3 tools/discharge.py log            # stuendliches Akku-Protokoll aus dem Alltag holen (akku.csv)

Ablauf: Akku voll laden und hochladen (install.py upload), "start", USB abziehen, Reset-Taste an der
Uhr druecken (Messmodus startet nur nach einem Reset). Nach ca. 6 h ist die Abschaltspannung erreicht;
dann USB dran, Taste druecken, "read".
"""
import os
import subprocess
import sys
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import install  # noqa: E402


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ("start", "read", "stop", "log"):
        sys.exit(__doc__)
    cmd = sys.argv[1]
    if cmd == "start":
        volt = sys.argv[2] if len(sys.argv) > 2 else "3.2"
        install.mp("exec", "open('discharge.on','w').write('%s')" % volt)
        install.mp("exec", "import os\ntry: os.remove('discharge.csv')\nexcept OSError: pass")
        print("Messmodus an. Jetzt USB abziehen und die Uhr neu starten (Reset).")
    elif cmd == "stop":
        install.mp("exec", "import os\nos.remove('discharge.on')")
        install.mp("reset")
    elif cmd == "log":
        out = subprocess.run([install.tool("mpremote"), "connect", install.find_port(), "fs", "cat", ":akku.csv"],
                             capture_output=True, text=True, check=True).stdout
        print("Zeit              mV    Anzeige")
        for line in out.split():
            m, mv, p = line.split(",")
            print("%s  %s  %s %%" % ((datetime(2000, 1, 1) + timedelta(minutes=int(m))).strftime("%d.%m. %H:%M"), mv, p))
        install.mp("reset")
    else:
        out = subprocess.run([install.tool("mpremote"), "connect", install.find_port(), "fs", "cat", ":discharge.csv"],
                             capture_output=True, text=True, check=True).stdout
        print("Sekunden  Volt")
        for line in out.split():
            s, v = line.split(",")
            print("%8s  %s" % (s, v))
        install.mp("reset")


if __name__ == "__main__":
    main()
