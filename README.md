# WatchyPy

Firmware in **MicroPython** für die **Watchy V2** (ESP32, 1,54"-E-Paper, 200 × 200 Pixel) und eine kleine **iPhone-App**, die der Uhr Uhrzeit, Termine und Wetter schickt. Auf der Uhr ist alles Python, es braucht keinen Compiler.

<p align="center">
  <img src="docs/watchface.png" width="260" alt="Zifferblatt">
  <img src="docs/menu.png" width="260" alt="Menü">
  <img src="docs/termine.png" width="260" alt="Terminliste">
</p>
<p align="center">
  <img src="docs/status.png" width="260" alt="Status">
  <img src="docs/koppeln.png" width="260" alt="Kopplungscode">
</p>

Die Daten in den Bildern sind Beispieldaten.

## Funktionen

**Zifferblatt**
- Datum, große Uhrzeit (die Stunde rechtsbündig vor dem Doppelpunkt) und Akkustand (Prozent und Symbol).
- Die nächsten drei **Termine mit Uhrzeit**. Läuft heute ein **ganztägiger** Termin (Geburtstag, Feiertag, Urlaub), steht dafür das Symbol **„24“ im Kreispfeil** am rechten Rand der Terminzeile.
- **Wetter:** aktuelle Temperatur, Höchsttemperatur der nächsten 12 Stunden, Regenmenge des ganzen Tages, dazu vier Spalten (jetzt, +3 h, +6 h, +9 h) mit Wetterbild, Temperatur und Regenmenge. Bei klarem und heiterem Wetter gibt es Tag- und Nachtbilder (Sonne, Mond).
- Aktualisierung im einstellbaren Intervall (1–15 Minuten), in der App für zwei Zeitfenster getrennt einstellbar (zum Beispiel 0–4 Uhr alle 15 Minuten, sonst alle 5). Die Anzeige geht vor: bei 5 Minuten wird aus 12:01 also 12:05.
- Wetter und Termine rechnet die Uhr aus den gespeicherten Daten selbst neu, auch ohne neuen Abgleich.

**Menü** (beliebige Taste)
- **Termine:** alle abgerufenen Termine (Zeitraum in der App einstellbar), auch die ganztägigen (mit dem 24h-Symbol), blätterbar.
- **Sync jetzt:** sofortiger Abgleich mit dem iPhone, mit Countdown.
- **Koppeln:** zeigt einen 6-stelligen Code für die App.
- **Display aus:** nicht im Menü, sondern per Tastenkombination: die beiden unteren Tasten (MENU unten links, DOWN unten rechts) 3 Sekunden gleichzeitig halten. Die Uhr vibriert und zeigt das in der App gewählte Bild (ohne Bild: „Display aus“), danach wacht sie nur noch durch dieselbe Kombination auf. Der Zustand bleibt auch nach einem Neustart.
- **Messmodus:** lässt die Uhr mit Game of Life entladen und schreibt die Spannung mit (für die Akkukurve, siehe `tools/discharge.py`).
- **Status:** Akku, Kopplung, Abgleich- und Anzeige-Intervall (das gerade gültige), letzter Abgleich, letzter Versuch und die Bluetooth-Ereignisse des letzten Fensters.

**iPhone-App „Watchy“**: eine Startseite mit dem Zustand der Uhr (Verbindung, Akku, letzter Abgleich) und vier Menüpunkten (Setup, Kalender, Wetter, Bild). Das App-Symbol ist das Zifferblatt der Uhr.

- **Setup**
  - *Verbindung:* mit der Uhr koppeln (6-stelliger Code, den die Uhr zeigt), sofort abgleichen, Kopplung entfernen.
  - *Synchronisation:* Abgleich-Intervall (15, 30, 60, 120 oder 240 Minuten). Er überträgt Uhrzeit, Termine und Wetter.
  - *Bild* (eigener Menüpunkt): Foto aus der Foto-App wählen, Ausschnitt mit Zwei-Finger-Zoom und Verschieben festlegen, in 200 × 200 Punkte schwarz/weiß umwandeln (gerastert oder hart, Helligkeit, Farben tauschen) und zur Uhr schicken. Das Bild geht beim nächsten Abgleich mit (Wetter und Termine dann beim übernächsten).
  - *Anzeige der Uhr:* zwei Zeitfenster (von/bis Uhr) mit eigenem Intervall von 1 bis 15 Minuten. Gilt ab dem nächsten Abgleich.
  - *Debug (Untermenü):* Protokoll aller Verbindungen (bleibt erhalten, auch wenn iOS die App beendet), Protokoll löschen, Testnachricht an die Uhr.
- **Kalender**
  - *Zeitraum:* abzurufende Tage (1 bis 30). Die Uhr speichert bis zu 20 Termine, auch ganztägige.
  - *Welche Kalender (Untermenü):* jeder Kalender des iPhones einzeln an- oder abwählbar, neue Kalender sind automatisch dabei.
  - *Abgerufene Termine:* genau die Liste, die zur Uhr geht.
- **Wetter**
  - *Intervall:* Abruf alle 1, 3, 6 oder 12 Stunden. Die App behält auch die vergangenen Stunden, damit die Tagesregenmenge stimmt.
  - *API:* OpenWeatherMap One Call 3.0. Der Schlüssel lässt sich in der App eingeben (liegt im Schlüsselbund, ersetzt den beim Bauen eingetragenen) und per Knopf prüfen.
  - *Standort:* aktueller Standort oder beliebig viele gespeicherte Städte. Die Suche vervollständigt beim Tippen (Ortssuche des iPhones) und gleicht über die Schnittstelle von OpenWeatherMap ab.

**Strom und Schutz**
- Tiefschlaf zwischen den Updates, Wecken durch den Alarm der Echtzeituhr.
- Tiefentladeschutz: unter 3,3 V Hinweis und nur noch auf Tasten warten.

## Bluetooth: Stand und Probleme

Die Uhr sendet im Abgleich-Fenster (15 s im eingestellten Intervall oder 30 s nach „Sync jetzt“) ein Bluetooth-Low-Energy-Signal mit einer eigenen Dienstkennung. Das iPhone verbindet sich, liest eine Zufallszahl und schreibt die Daten in Stücken von bis zu 180 Byte.

**Verschlüsselung und Kopplung.** Zuerst habe ich echtes Bluetooth-Bonding mit Code (Passkey) verwendet. Direkt nach dem Koppeln klappte das, später nicht mehr: Das iPhone wechselt seine Zufallsadresse etwa alle 15 Minuten, die Uhr fand den gespeicherten Schlüssel nicht wieder, und iOS meldete „Peer removed pairing information“. Der Abgleich brach nach kurzer Zeit ab, nur erneutes Koppeln half. Die Ursache ist vermutet (Adresswechsel), nicht bewiesen.

Deshalb gibt es jetzt ein eigenes Verfahren:
- Beim Koppeln zeigt die Uhr einen 6-stelligen Code, du gibst ihn **in der App** ein. Stimmt er, erzeugt die Uhr einen Zufallsschlüssel und gibt ihn einmal an die App (iOS-Schlüsselbund).
- Bei jedem Abgleich nennt die Uhr eine neue Zufallszahl, die App stellt ihrer Nachricht einen Beweis voran: HMAC-SHA256(Schlüssel, Zahl + Nachricht). Der Beweis deckt den ganzen Inhalt ab und gilt nur einmal. Ohne gültigen Beweis ignoriert die Uhr alles, Mitgeschnittenes lässt sich weder wiederverwenden noch verändern. Die Uhr prüft außerdem alle Werte (Format, Wertebereiche, höchstens 8 KB pro Nachricht), bevor sie sie speichert.
- **Die Funkverbindung ist nicht verschlüsselt.** Wer in wenigen Metern Reichweite mitliest, kann Termine und Wetter sehen und beim Koppeln (wenige Sekunden) den Schlüssel erfahren. Schreiben kann er ohne Schlüssel nichts.

**Abgleich im Hintergrund.** Eine dauerhaft wartende Verbindungsanfrage der App kam bei der Uhr im Hintergrund nicht zustande. Deshalb sucht die App zusätzlich gezielt nach der Dienstkennung im Funksignal der Uhr, iOS weckt sie dann. Das funktioniert auch bei gesperrtem iPhone. Die App sollte nicht aus dem App-Wechsler weggewischt werden, die Hintergrundaktualisierung für „Watchy“ muss an sein, der Stromsparmodus sollte aus sein.

**Signal.** Im Metallgehäuse kommt das Signal beim iPhone schwach an (gemessen etwa −65 dBm direkt am Mac, −76 bis −80 dBm beim iPhone im Hintergrund). Wenn ein Fenster verpasst wird, versucht die Uhr es nach 15 Minuten erneut. Ob ein Abgleich geklappt hat, zeigt **Menü → Status**.

### Zahlen in den Protokollen

**Uhr, Menü → Status, Zeile „Fenster-Ereignisse“:** Das sind die Bluetooth-Ereignisse im letzten Abgleich-Fenster, in der Reihenfolge, in der sie kamen.

| Zahl | Bedeutung |
|---|---|
| 1 | Ein Gerät hat sich **verbunden** |
| 2 | Die Verbindung wurde **getrennt** |
| 3 | Das iPhone hat **Daten geschrieben** (ein Stück der Nachricht) |

Am Ende steht `ok=True`, wenn die Uhr gültige Daten übernommen hat, sonst `ok=False`. Beispiele:
- `1 3 3 3 3 3 2 ok=True`: verbunden, die Nachricht kam in 5 Stücken an, getrennt. Alles gut.
- `ok=False` ohne Zahlen: Das iPhone hat sich im Fenster gar nicht gemeldet (außer Reichweite, App beendet oder Signal zu schwach).
- `1 2 ok=False`: Es verband sich jemand, schrieb aber nichts. Das passiert, wenn die App ihren Abgleich überspringt, weil gerade erst einer lief, oder wenn der Beweis falsch war.

**App, Abschnitt „Protokoll“:** Dort stehen zwei Zustände als Zahl.
- **„Zustand“ hinter „Verbindungsanfrage gestellt“** ist der Zustand der Verbindung zur Uhr: `0` nicht verbunden, **`1` verbindet (die Anfrage wartet, bis die Uhr funkt)**, **`2` verbunden**, `3` trennt gerade. Eine Zeile mit „Zustand 1“ ist normal: Die App wartet auf die Uhr.
- **„Bluetooth-Zustand“** ist der Zustand des Bluetooth im iPhone: `5` an und bereit, `4` aus, `3` nicht erlaubt (Berechtigung fehlt), `2` nicht unterstützt, `1` setzt sich gerade zurück, `0` unbekannt. Alles außer `5` hindert den Abgleich.

## Stand der Tests

Auf einer echten Watchy V2 und einem iPhone bestätigt: MicroPython, Hochladen per USB, Display, Akkuanzeige, RTC-Alarm jede Minute, Kopplung mit Code, Abgleich von Zeit, Wetter und Terminen (Protokoll der App: „Abgleich fertig“ mit 775 bis 779 Byte), Kalender abwählen, Wetter-Ort per Suche wählen, Austausch der Wetterdaten, alle Anzeigen der Uhr.

Akkuanzeige: 100 Stufen (`hw.py`). Die unteren 85 sind gleich lange Zeitfenster einer Entladung im Alltag (10. bis 22. November: 284 Stunden, ca. 0,35 % pro Stunde, `docs/akku_alltag.csv`, Grafik `docs/entladekurve_alltag.png`), die Anzeige soll dadurch über die Zeit gleichmäßig fallen. Die oberen 15 Stufen (4,0 bis 4,14 V) sind geschätzt, weil die Messung nicht ganz voll begann. Die Spannung wird über die Zeit geglättet. Die Uhr schreibt stündlich `akku.csv` (`tools/discharge.py log` holt sie). Die Tabelle ist noch nicht über eine volle Entladung geprüft.

<p align="center"><img src="docs/entladekurve_alltag.png" width="640" alt="Entladekurve im Alltag"></p>

Ebenfalls bestätigt: Abgleich bei gesperrtem iPhone im Hintergrund, Akkukurve (Messmodus mit etwa 40 mA in 3,9 h, `docs/entladekurve.csv`, und eine Alltags-Entladung, `docs/akku_alltag.csv`).

Noch nicht bestätigt: die Zeitfenster-Intervalle über mehrere Tage, der Gewinn durch den vorübersetzten Code (nicht gemessen), der Bildversand nach der letzten App-Änderung.

## Dateien

| Datei | Aufgabe |
|---|---|
| `main.py` | Startpunkt, lädt nur `app` |
| `app.py` | Ablauf bei jedem Aufwachen: Zeit lesen, Abgleich falls fällig, Wecker stellen, zeichnen, schlafen (liegt als `app.mpy` auf der Uhr) |
| `config.py` | Alle Einstellungen und Pins |
| `ui.py` | Zifferblatt, Menü, Terminliste, Status, Meldungen |
| `ble.py` | Bluetooth: Kopplung, Beweis, Datenempfang, Abgleich-Fenster |
| `store.py` | Speicher für Wetter und Termine (`data.json`), Schlüssel, Auswertung |
| `epd.py` | Display-Treiber (SSD1681) |
| `pcf8563.py` | Echtzeituhr (läuft weiter, während der ESP schläft) |
| `hw.py` | Akku, Tasten, Vibration, Tiefschlaf |
| `discharge.py` | Messmodus für die Akkukurve (Game of Life als Last) |
| `icons.bin` | Wetterbilder 32 × 32, erzeugt mit `tools/make_icons.py` aus den Material-Design-Icons |
| `tools/install.py` | Übersetzt die Module zu `.mpy` (`mpy-cross`), lädt hoch und stellt die Zeit, vom Mac aus |
| `tools/make_icons.py` | Erzeugt `icons.bin` aus den Material Design Icons (Symbolschrift aus dem Projekt `esphome-for-watchy`) |
| `tools/render.py` | Erzeugt die Bilder in `docs/` am Mac aus `ui.py` (mit `tools/font8x8.json`) |
| `tools/discharge.py` | Messmodus starten, Messwerte und `akku.csv` holen |
| `tools/app_refresh.py` | Dienst auf dem Mac, der die iPhone-App vor Ablauf neu installiert |
| `tools/ble_test.py` | Prüft vom Mac aus, ob die Uhr per Bluetooth zu sehen ist |
| `docs/` | Bilder der Bildschirme, Akkumessungen als CSV und Grafik |
| `ios/` | iPhone-App (SwiftUI, Xcode-Projekt per `xcodegen`) |

## Installation der Uhr (Mac)

```bash
cd WatchyPy
python3 -m venv .venv && .venv/bin/pip install mpremote esptool mpy-cross
```

1. Firmware `ESP32_GENERIC` (`.bin`) laden: https://micropython.org/download/ESP32_GENERIC/ (getestet mit MicroPython 1.29).
2. Uhr per USB anschließen, dann:

```bash
.venv/bin/python tools/install.py flash ~/Downloads/ESP32_GENERIC-xxxx.bin
.venv/bin/python tools/install.py upload
.venv/bin/python tools/install.py time
```

`flash` ist nur beim ersten Mal nötig. `time` überträgt die Zeit des Macs. Danach stellt die App die Zeit bei jedem Abgleich.

Die Uhr schläft die meiste Zeit. Wach ist sie 8 s nach Strom-an und ca. 15 s nach einem Tastendruck. In dieser Zeit `upload` starten. `icons.bin` (Wetterbilder) wird mit hochgeladen. Neu erzeugen: `python3 tools/make_icons.py <Pfad zu esphome-for-watchy>` (braucht `pip install pillow`).

## Installation der iPhone-App

Voraussetzungen: Mac mit Xcode, `xcodegen` (`brew install xcodegen`), Apple-ID (kostenlos reicht, die App läuft dann 7 Tage und muss danach neu installiert werden), OpenWeatherMap-Schlüssel mit One Call 3.0.

```bash
cd ios
cp WatchyText/Secrets.swift.example WatchyText/Secrets.swift   # Schlüssel eintragen (steht in .gitignore)
xcodegen generate
open WatchyText.xcodeproj
```

In `ios/project.yml` bei `APP_BUNDLE_ID` eine eigene Bundle-ID eintragen (oder sie `xcodebuild` mitgeben), in Xcode unter „Signing“ das eigene Team wählen und auf das iPhone starten. Wenn das iPhone im gleichen WLAN hängt und in Xcode „Connect via network“ aktiviert ist, geht das Installieren auch ohne Kabel.

**Automatisch erneuern.** Damit die 7 Tage nicht von Hand verlängert werden müssen, kann der Mac das übernehmen:

```bash
python3 tools/app_refresh.py install     # einrichten
python3 tools/app_refresh.py status      # Ablaufdatum und ob das iPhone erreichbar ist
python3 tools/app_refresh.py uninstall   # entfernen
```

Der Dienst (`launchd`) prüft alle 3 Stunden. Bleiben weniger als 3 Tage, baut er die App mit neuem Profil und installiert sie über die bestehende, die Kopplung bleibt. Dafür muss der Mac an und angemeldet, die Apple-ID in Xcode angemeldet und das iPhone im selben Netz sein. Klappt es nicht, meldet er sich mit einer Mitteilung. Protokoll: `~/Library/Logs/watchy-refresh.log`. Geräte-ID, Team-ID und Bundle-ID gehören in `tools/local.json` (Vorlage: `tools/local.json.example`).

Erste Schritte: App öffnen, Kalender- und Standortzugriff erlauben, unter **Setup → „Mit Uhr koppeln“** tippen, an der Uhr **Menü → Koppeln**, den angezeigten Code in der App eingeben.

## Bildnachweis

- **Wetterbilder** (`icons.bin`): *Material Design Icons* der [Pictogrammers](https://pictogrammers.com/library/mdi/), veröffentlicht unter der **Apache License 2.0**. Ich habe sie aus dem Projekt `esphome-for-watchy` übernommen (dort als Symbolschrift enthalten) und für die Uhr auf 32 × 32 Pixel in Schwarz-Weiß umgerechnet (`tools/make_icons.py`). Die Zuordnung der OpenWeatherMap-Wettercodes zu den Symbolen orientiert sich an `esphome-for-watchy` (MIT-Lizenz).
- **Symbol für ganztägige Termine** („24“ im Kreispfeil): eigene Zeichnung für dieses Projekt.
- **Schriftzeichen** in `tools/font8x8.json`: aus MicroPython (MIT-Lizenz).

Die Lizenztexte der Fremdbestandteile stehen in [`licenses/`](licenses/THIRD_PARTY.md).

## Lizenz

Der Code steht unter der [MIT-Lizenz](LICENSE).

## Fehlersuche Bluetooth

- Die Antenne ist eine kleine Platinenantenne, ein **Metallgehäuse schirmt 2,4 GHz stark ab**.
- Zeit lässt sich immer per USB stellen: `tools/install.py time`.

## Warum das wenig Strom braucht

E-Paper braucht **nur beim Umschalten Strom**, das stehende Bild kostet nichts. Verbrauchen tun der ESP32 und das Umschalten. Deshalb:

1. **Tiefschlaf** zwischen den Updates, Wecken durch den Alarm der Echtzeituhr zu vollen Vielfachen des eingestellten Intervalls (in zwei Zeitfenstern einstellbar).
2. **80 MHz statt 240 MHz** (`CPU_MHZ`).
3. **Teil-Update** des Displays (schnell, kein Blinken), nur alle 30 Updates ein volles Blinken gegen Geisterbilder.
4. **Bluetooth nur im Abgleich-Fenster** (15 s je Abgleich-Intervall) und danach sofort beendet.
5. **Vorübersetzter Code (`.mpy`):** kein Übersetzen des Quelltexts bei jedem Aufwachen.
6. **Tiefentladeschutz** bei ca. 3,2 V (Warnung der Uhr ab 3,3 V).

Messung im Alltag mit Bluetooth-Abgleich: etwa 0,3 % pro Stunde (rund 7 % pro Tag, etwa zwei Wochen). Ein längeres Anzeige-Intervall (in der App einstellbar) spart zusätzlich Strom.
