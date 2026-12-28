# WatchyPy – Hinweise für Claude

Neubau des alten InkWatchy-Projekts komplett in MicroPython für die Watchy V2, dazu eine iPhone-App. Ziele: eine Sprache, lesbar, sehr sparsam im Strom. Sprache der Doku und Gespräche: Deutsch.

Sprache der Commits und Kommentare: Deutsch. Persönliche Angaben (Geräte-IDs, Team, Pfade) stehen in `CLAUDE.local.md` und `tools/local.json` (beide gitignoriert).

## Geheimnisse
- API-Keys liegen NUR in der gitignorierten Datei `ios/WatchyText/Secrets.swift` (OpenWeatherMap-Key; Vorlage `Secrets.swift.example`). Auf der Uhr gibt es kein WLAN und keine Geheimnisse mehr (nur `key.bin` zur Laufzeit). Nie committen, nie in Antworten ausgeben.
- Vor jedem Commit den Diff auf Schlüssel/Passwörter prüfen. Der Schlüsselbund-Treffer `kSecClassGenericPassword` ist harmlos.

## Hardware (Watchy V2, ESP32, MicroPython 1.29)
- Display SSD1681 200×200, SPI sck18/mosi23, CS5 DC10 RES9 BUSY19. I2C SDA21/SCL22. Tasten (aktiv HIGH): menu26, back25, up35, down4. RTC PCF8563 (Int 27), Vibration 13, Akku ADC 34 (×2).
- Betrieb: Tiefschlaf, RTC-Alarm zu vollen Vielfachen des Anzeige-Intervalls (1–15 min; die App schickt zwei Zeitfenster `iv` = [von, bis, Minuten im Fenster, Minuten sonst], gespeichert in `data.json`, Standard `MINUTE_STEP`; die Anzeige geht vor: bei 5 min wird aus 12:01 12:05; kein Nachtmodus), Wecken per ext0 (RTC) + ext1 (Tasten), 80 MHz, partielles Refresh, alle 30 Updates ein volles. RTC-Speicher: Byte 0 Zähler, Byte 1–4 Minute des letzten Abgleichs.
- Tasten physisch: oben links BACK (25), unten links MENU (26), oben rechts UP (35), unten rechts DOWN (4). Die unteren Tasten MENU + DOWN 3 s gleichzeitig = Display aus/an (`app.py`: `lower_buttons_held`, `display_off`; Marke `aus.on`, Bild `aus.bin`).
- Bildspeicher `framebuf.MONO_HLSB`, 8×8-Schrift, `big_text` skaliert. Icons (MDI, Apache 2.0) in `icons.bin`.
- Dateien auf der Uhr: boot.py main.py (nur `import app`) und vorübersetzt app.mpy config.mpy hw.mpy epd.mpy pcf8563.mpy ui.mpy ble.mpy store.mpy discharge.mpy, dazu icons.bin. Der Upload (`tools/install.py upload`) übersetzt mit `mpy-cross` (in der venv) und löscht alte `.py` auf der Uhr; neue Module in `MODULES` in `tools/install.py` eintragen. `data.json`, `key.bin`, `ble.log` entstehen zur Laufzeit (`*.bin` außer `icons.bin` ist gitignoriert).

## Uhr flashen / testen
- Werkzeuge in `.venv` (mpremote, esptool). Seriell: `/dev/cu.usbserial-*`.
- Die Uhr schläft fast immer: erst eine Taste drücken, dann hat man ca. 8 s (`DEV_WINDOW_S`) bis zum REPL. Fehler „could not enter raw repl“ = Uhr schläft → Taste, nochmal versuchen.
- Hochladen: `.venv/bin/python tools/install.py upload` (kopiert alles und resettet). Uhrzeit stellen: `... time`.
- Nach JEDEM Test `mpremote ... reset`, sonst bleibt die Uhr im Entwicklungsmodus hängen.
- Nur ein Prozess darf den Port halten: vorher `pkill -f tools/install.py; pkill -f "mpremote connect"`.
- macOS hat kein `timeout`. PIL gibt es nur im System-`python3`, nicht in der venv.
- Bilder in `docs/` neu erzeugen: `python3 tools/render.py` (am Mac, System-Python mit PIL): `ui.py` zeichnet mit Beispieldaten in einen nachgebildeten Bildspeicher, die Schrift steht in `tools/font8x8.json` (nur die bisher benötigten Zeichen; für neue Zeichen ergänzen).

## Bluetooth und Sicherheit
- GATT-Dienst `5a1c0001-7a1c-4e5e-9a3b-0a7c4e570001`; DATA (…0002) schreiben, INFO (…0003) lesen. Werbung mit 128-Bit-Dienst-UUID (nötig für iOS-Hintergrundsuche), Name „WatchyPy“ in der Scan-Antwort.
- Nachrichten in Stücken: `[1,len_hi,len_lo,daten]`, dann `[0,daten]`; max. 8192 Byte.
- Koppeln: Uhr zeigt 6-stelligen Code, App sendet ihn, Uhr erzeugt 16-Byte-Schlüssel (`key.bin`, in iOS im Schlüsselbund `AfterFirstUnlockThisDeviceOnly`). Max. 5 Versuche.
- Abgleich: Uhr nennt pro Verbindung eine Nonce (INFO-Feld `n`, `p` = Akku-%). App stellt 64 Hex-Zeichen HMAC-SHA256(Schlüssel, Nonce + JSON) voran; Uhr prüft in konstanter Zeit, Nonce wird danach neu gewürfelt. Koppelnachricht erkennt man daran, dass sie mit `{` beginnt.
- Die Funkstrecke ist NICHT verschlüsselt (bewusster Kompromiss): Mitlesen in Reichweite möglich, Schreiben/Ändern ohne Schlüssel nicht.
- Eingabeprüfung in `store.py` (`clean_now/sync/weather/events`): nicht passende Werte werden still verworfen – bei Wetter z. B. Nicht-Ganzzahlen!
- Datenformat: `t0` = lokale Sekunden seit 2000; `T` Zehntelgrad; `R` Zehntel-mm; `C` Codes 0 Sonne, 1 teils, 2 wolkig, 3 Regen, 4 Gewitter, 5 Schnee, 6 Nebel, 7 Starkregen, 8 Schauer, 9 Schneeregen, +10 Nacht. Termine `[start,ende,titel,ganztag]`.

## Zifferblatt (ui.py)
Oben Datum und Akku (Zeile 0, kein Rand), große Uhrzeit ohne führende Null, darunter 3 Terminzeilen (Titel max. 21 Zeichen, rechts 24h-Symbol für Ganztägiges), Wetter unten bis zur letzten Pixelzeile: aktuelle Temperatur, Max 12 h, Regen heute, 4 Spalten jetzt/+3/+6/+9 h. Weitere Bildschirme: Menü, Termine, Status, Koppeln.

## iPhone-App (`ios/`, SwiftUI, xcodegen)
- Projekt: `ios/project.yml` → `xcodegen`; `ios/WatchyText.xcodeproj` ist gitignoriert und hat KEIN Team gesetzt, deshalb beim Bauen `DEVELOPMENT_TEAM` mitgeben.
- Team-ID, Geräte-ID des iPhones und Simulator-ID: siehe `CLAUDE.local.md`.
- Bauen und installieren:
```bash
cd ios && xcodebuild -project WatchyText.xcodeproj -scheme WatchyText -destination 'id=<GERAETE-ID>' -derivedDataPath build -allowProvisioningUpdates DEVELOPMENT_TEAM=<TEAM-ID> APP_BUNDLE_ID=<BUNDLE-ID> build
xcrun devicectl device install app --device <GERAETE-ID> build/Build/Products/Debug-iphoneos/WatchyText.app
```
- Automatisches Erneuern: `tools/app_refresh.py` läuft als launchd-Dienst `watchypy.app-refresh` (alle 3 h, erneuert < 3 Tage vor Ablauf; Stand in `~/Library/Application Support/WatchyPy/refresh.json`, Log `~/Library/Logs/watchy-refresh.log`). Nach Installation von Hand darf die Stand-Datei veraltet sein, dann erneuert der Dienst nur früher als nötig. Der Dienst verweist auf den Pfad dieses Repos: nach einem Umzug erneut `install`.
- Dateien: `WatchLink.swift` (CoreBluetooth-Zentrale mit Restore-ID, Hintergrundsuche nach der Dienst-UUID plus ausstehende Verbindung, Koppel- und Abgleichablauf, Protokoll), `KeyStore.swift` (Keychain, HMAC), `SyncPayload.swift`, `WeatherStore.swift` (OWM One Call 3.0), `CalendarSource.swift` (EventKit), `LocationSource.swift`, `CitySearch.swift`, `Settings.swift`, Views (`ContentView`, `SetupView`, `CalendarView`, `WeatherView`), `WatchyTextApp.swift` (BGAppRefresh).
- Die App protokolliert persistent (Setup → Debug → Protokoll), u. a. „Akku der Uhr: N %“ bei jedem Abgleich. Daraus lässt sich die Akkulaufzeit berechnen.

## Stand und offene Punkte
- Bestätigt am echten Gerät: Abgleich im Hintergrund bei gesperrtem iPhone, HMAC-Sicherheit, Wetterspalten, Bluetooth endet nach fertigem Abgleich, App merkt sich Ladestand. Akku: ca. 0,3 %/h; Kennlinie in `hw.py` (VOLT: unten 85 gleich lange Zeitfenster aus der Alltags-Entladung 10.–22.11., oben 15 Stufen 4,0–4,14 V nur geschätzt, weil die Messung bei 4,0 V begann; nach der nächsten vollen Entladung ersetzen) (`docs/akku_alltag.csv`, Grafik `docs/entladekurve_alltag.png`; 100 % ≥ 4,14 V, 0 % < 3,34 V, Abschaltung ca. 3,2 V, Warnschwelle `LOW_BATT_V` 3,3 V). Die ältere Messung mit 40 mA Last steht in `docs/entladekurve.csv`. Anzeige aus geglätteter Spannung (`battery_shown`, RTC-Speicher Byte 5–10). Stündliches Protokoll `akku.csv` auf der Uhr (`tools/discharge.py log`): bei Bedarf nach einer vollen Entladung die VOLT-Tabelle daraus neu bauen (laufendes Minimum der Spannung, Zwischenladungen und Bildschirmschoner-Lücken beachten).
- Bild für das ausgeschaltete Display: App-Menü „Bild“ (`ImageView.swift`, `WatchImage.swift`: 200×200, Floyd-Steinberg, 1 Bit, MSB links, 1 = weiß, 5000 Byte), Feld `img` (base64) im Abgleich, Watch speichert `aus.bin`; MAX_MSG 8192. Bei Bild im Abgleich fehlen Wetter/Termine in dieser einen Nachricht.
- Messmodus: Menü „Messmodus“ (Game of Life, schreibt `discharge.csv`; BACK halten beendet), am Mac `tools/discharge.py start|read|stop`. Die Watchy hat keinen Reset-Knopf.
- WLAN ist entfernt. Hochladen löscht alte `net.py`/`secrets.py` auf der Uhr.
- Offen: Kurzbefehl „Uhr abgleichen“; Signal durch das Metallgehäuse ist schwach (−62…−100 dBm); ADC eventuell ungenau (Multimeter: 4,05 V am Ladeende).
- README ist deutsch; Credits: Material Design Icons (Apache 2.0), Wetter-Code-Zuordnung aus esphome-for-watchy (MIT). Keine Ausblicke/Zukunft/HA-Inhalte darin.

## Arbeitsweise
- Commits nur auf Wunsch des Nutzers; Trailer `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`.
- Code im Stil der Umgebung halten: deutsche Kommentare, knapp, keine Zusatzbibliotheken auf der Uhr.
