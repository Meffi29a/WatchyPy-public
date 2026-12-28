#!/usr/bin/python3
"""Erneuert die iPhone-App, bevor das 7-Tage-Profil ablaeuft (laeuft als launchd-Dienst auf dem Mac).

    python3 tools/app_refresh.py status      zeigt Ablauf und ob das iPhone erreichbar ist
    python3 tools/app_refresh.py             erneuert, wenn das Profil in weniger als 3 Tagen ablaeuft
    python3 tools/app_refresh.py --force     erneuert sofort
    python3 tools/app_refresh.py install     Dienst einrichten (alle 3 h und bei der Anmeldung)
    python3 tools/app_refresh.py uninstall   Dienst entfernen

Log: ~/Library/Logs/watchy-refresh.log
"""
import json
import os
import plistlib
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IOS = ROOT / "ios"
APP = IOS / "build/Build/Products/Debug-iphoneos/WatchyText.app"
CONFIG = ROOT / "tools/local.json"     # Geraete-ID, Team, Bundle-ID: siehe local.json.example (nicht in Git)
LABEL = "watchypy.app-refresh"
RENEW_BEFORE = timedelta(days=3)
WARN_BEFORE = timedelta(days=2)

HOME = Path.home()
PROFILES = HOME / "Library/Developer/Xcode/UserData/Provisioning Profiles"
SUPPORT = HOME / "Library/Application Support/WatchyPy"
STATE = SUPPORT / "refresh.json"       # Ablauf der zuletzt INSTALLIERTEN App
AGENT = HOME / "Library/LaunchAgents" / (LABEL + ".plist")
LOG = HOME / "Library/Logs/watchy-refresh.log"


def config():
    try:
        d = json.loads(CONFIG.read_text())
        return d["device"], d["team"], d["bundle"]
    except (OSError, ValueError, KeyError):
        sys.exit("tools/local.json fehlt oder ist unvollstaendig (Vorlage: tools/local.json.example)")


def now():
    return datetime.now(timezone.utc)


def log(text):
    print(datetime.now().strftime("%d.%m.%Y %H:%M:%S"), text, flush=True)


def profile(path):
    """Inhalt eines .mobileprovision (signiertes plist) oder None."""
    r = subprocess.run(["security", "cms", "-D", "-i", str(path)], capture_output=True)
    return plistlib.loads(r.stdout) if r.returncode == 0 and r.stdout else None


def expiry(p):
    return p["ExpirationDate"].replace(tzinfo=timezone.utc)


def installed_expiry():
    """Ablauf laut Stand-Datei, sonst laut letztem Build."""
    try:
        return datetime.fromisoformat(json.loads(STATE.read_text())["expires"])
    except (OSError, ValueError, KeyError):
        pass
    p = profile(APP / "embedded.mobileprovision")
    return expiry(p) if p else None


def reachable():
    with tempfile.NamedTemporaryFile(suffix=".json") as f:
        r = subprocess.run(["xcrun", "devicectl", "list", "devices", "--json-output", f.name],
                           capture_output=True, timeout=60)
        if r.returncode:
            return False
        for d in json.load(open(f.name))["result"]["devices"]:
            if d["hardwareProperties"].get("udid") == DEVICE:
                return d["connectionProperties"].get("tunnelState") != "unavailable"
    return False


def notify(text):
    subprocess.run(["osascript", "-e", 'display notification %s with title "Watchy-App"' % json.dumps(text, ensure_ascii=False)])


def run(cmd, what):
    r = subprocess.run(cmd, cwd=IOS, capture_output=True, text=True, timeout=900)
    if r.returncode:
        lines = (r.stdout + r.stderr).splitlines()
        errors = [x for x in lines if "error" in x.lower()] or lines
        raise RuntimeError("%s fehlgeschlagen:\n%s" % (what, "\n".join(errors[-8:])))


def renew():
    """Altes Profil beiseitelegen (sonst benutzt Xcode es weiter), neu bauen, installieren."""
    old = []
    backup = SUPPORT / "profile-alt"
    backup.mkdir(parents=True, exist_ok=True)
    for f in PROFILES.glob("*.mobileprovision"):
        p = profile(f)
        if p and p["Entitlements"].get("application-identifier") == "%s.%s" % (TEAM, BUNDLE):
            shutil.move(str(f), str(backup / f.name))
            old.append(f)
    built = False
    try:
        run(["xcodegen", "generate"], "xcodegen")
        run(["xcodebuild", "-project", "WatchyText.xcodeproj", "-scheme", "WatchyText",
             "-destination", "generic/platform=iOS", "-derivedDataPath", "build",
             "-allowProvisioningUpdates", "DEVELOPMENT_TEAM=" + TEAM, "APP_BUNDLE_ID=" + BUNDLE, "build"], "Bauen")
        built = True
    finally:
        if not built:                       # altes Profil zurueck, damit von Hand weiter gebaut werden kann
            for f in old:
                if not f.exists():
                    shutil.move(str(backup / f.name), str(f))
    new = expiry(profile(APP / "embedded.mobileprovision"))
    run(["xcrun", "devicectl", "device", "install", "app", "--device", DEVICE, str(APP)], "Installieren")
    STATE.write_text(json.dumps({"expires": new.isoformat()}))
    return new


def refresh(force):
    exp = installed_expiry()
    if not force and exp and exp - now() > RENEW_BEFORE:
        return
    until = exp.astimezone().strftime("%d.%m. %H:%M") if exp else "unbekannt"
    urgent = not exp or exp - now() < WARN_BEFORE
    if not reachable():
        log("iPhone nicht erreichbar, Profil laeuft ab: " + until)
        if urgent:
            notify("Ablauf %s. iPhone nicht erreichbar, bitte ins WLAN und entsperren." % until)
        return
    try:
        new = renew()
    except Exception as e:
        log(str(e))
        notify("Erneuern fehlgeschlagen (Ablauf %s), siehe watchy-refresh.log" % until)
        sys.exit(1)
    log("App erneuert, gueltig bis " + new.astimezone().strftime("%d.%m.%Y %H:%M"))


def launchctl(*args, check=True):
    subprocess.run(["launchctl", *args], check=check)


def install_agent():
    SUPPORT.mkdir(parents=True, exist_ok=True)
    AGENT.parent.mkdir(parents=True, exist_ok=True)
    AGENT.write_bytes(plistlib.dumps({
        "Label": LABEL,
        "ProgramArguments": ["/usr/bin/python3", str(Path(__file__).resolve())],
        "RunAtLoad": True,
        "StartInterval": 3 * 3600,
        "EnvironmentVariables": {"PATH": "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"},
        "StandardOutPath": str(LOG),
        "StandardErrorPath": str(LOG),
    }))
    domain = "gui/%d" % os.getuid()
    launchctl("bootout", domain + "/" + LABEL, check=False)
    launchctl("bootstrap", domain, str(AGENT))
    print("Dienst eingerichtet:", AGENT)


def uninstall_agent():
    launchctl("bootout", "gui/%d/%s" % (os.getuid(), LABEL), check=False)
    AGENT.unlink(missing_ok=True)
    print("Dienst entfernt")


def main():
    global DEVICE, TEAM, BUNDLE
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd != "uninstall":
        DEVICE, TEAM, BUNDLE = config()
    if cmd == "install":
        install_agent()
    elif cmd == "uninstall":
        uninstall_agent()
    elif cmd == "status":
        exp = installed_expiry()
        print("Profil laeuft ab:", exp.astimezone().strftime("%d.%m.%Y %H:%M") if exp else "unbekannt")
        print("iPhone erreichbar:", "ja" if reachable() else "nein")
    elif cmd in ("", "--force"):
        refresh(cmd == "--force")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
