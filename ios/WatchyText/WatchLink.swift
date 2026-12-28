import CoreBluetooth
import Foundation
import UIKit

/// Verbindung zur Uhr.
///  - Koppeln: App sucht "WatchyPy", verbindet, die Uhr zeigt einen 6-stelligen Code, den man in der App eingibt.
///    Danach gibt die Uhr einen Schluessel, der im Schluesselbund landet.
///  - Abgleich: Die Uhr nennt bei jeder Verbindung eine Zufallszahl; die App beweist mit HMAC-SHA256(Schluessel, Zahl + Nachricht),
///    dass sie die gekoppelte ist (der Beweis deckt die ganze Nachricht ab), und sendet Zeit, Wetter und Termine.
///  - Hintergrund: Die App sucht dauerhaft nach dem Dienst der Uhr (iOS weckt sie dafuer) und haelt zusaetzlich
///    eine wartende Verbindungsanfrage.
final class WatchLink: NSObject, ObservableObject, CBCentralManagerDelegate, CBPeripheralDelegate {
    static let shared = WatchLink()

    static let watchName = "WatchyPy"
    static let service = CBUUID(string: "5A1C0001-7A1C-4E5E-9A3B-0A7C4E570001")
    static let dataUUID = CBUUID(string: "5A1C0002-7A1C-4E5E-9A3B-0A7C4E570001")
    static let infoUUID = CBUUID(string: "5A1C0003-7A1C-4E5E-9A3B-0A7C4E570001")

    private enum Stage { case info, afterCode }

    @Published var status = "Bluetooth aus oder nicht erlaubt"
    @Published var battery: Int?
    @Published var lastSync: Date?
    @Published var chargedPct: Int? = UserDefaults.standard.object(forKey: "chargedPct") as? Int
    @Published var chargedAt: Date? = UserDefaults.standard.object(forKey: "chargedAt") as? Date
    @Published var log: [String] = UserDefaults.standard.stringArray(forKey: "watchLog") ?? []
    @Published var paired = Settings.watchID != nil && KeyStore.load() != nil
    @Published var awaitingCode = false

    private var central: CBCentralManager!
    private var watch: CBPeripheral?
    private var dataChar: CBCharacteristic?
    private var infoChar: CBCharacteristic?
    private var pairingMode = false
    private var stage = Stage.info
    private var pairWritePending = false
    private var nonce = ""
    private var pendingText: String?
    private var sendsImage = false          // diese Nachricht enthält das Bild für die Uhr
    private var chunks: [Data] = []
    private var chunkIndex = 0
    private var bgTask = UIBackgroundTaskIdentifier.invalid

    override init() {
        super.init()
        central = CBCentralManager(delegate: self, queue: .main,
                                   options: [CBCentralManagerOptionRestoreIdentifierKey: Bundle.main.bundleIdentifier! + ".restore"])
    }

    func note(_ line: String) { add(line) }

    /// Merkt sich den Akkustand bei der letzten Ladung (Anzeige stieg um mind. 10 Punkte; beim ersten Wert gilt dieser als Start).
    private func noteBattery(_ b: Int) {
        let d = UserDefaults.standard
        let last = d.object(forKey: "batteryLast") as? Int
        add("Akku der Uhr: \(b) %")
        if chargedAt == nil || (last.map { b >= $0 + 10 } ?? false) {
            chargedPct = b
            chargedAt = Date()
            d.set(b, forKey: "chargedPct")
            d.set(chargedAt, forKey: "chargedAt")
            if let last { add("Akku geladen: \(last) % → \(b) %") }
        }
        d.set(b, forKey: "batteryLast")
    }

    func clearLog() {
        log = []
        UserDefaults.standard.removeObject(forKey: "watchLog")
    }

    /// Verbindungsanfrage erneuern, z. B. wenn die App in den Hintergrund geht.
    func rearm() { armConnect() }

    // MARK: Bedienung

    func startPairing() {
        guard central.state == .poweredOn else { return }
        pairingMode = true
        disconnect()
        status = "Suche Uhr … (an der Uhr: Menü → Koppeln)"
        add("Suche Uhr zum Koppeln")
        central.scanForPeripherals(withServices: [Self.service])
    }

    /// Der 6-stellige Code, den die Uhr anzeigt.
    func submitCode(_ code: String) {
        guard let watch, let dataChar,
              let json = try? JSONSerialization.data(withJSONObject: ["p": code.trimmingCharacters(in: .whitespaces)]) else { return }
        awaitingCode = false
        pairWritePending = true
        watch.writeValue(Self.frame(json)[0], for: dataChar, type: .withResponse)
    }

    func syncNow(text: String? = nil) {
        pendingText = text
        if watch?.state == .connected, dataChar != nil {
            runSync()
        } else if Settings.watchID != nil {
            armConnect()
            status = "Warte auf die Uhr (Menü → Sync jetzt)"
        } else {
            add("Noch nicht gekoppelt")
        }
    }

    func unpair() {
        disconnect()
        Settings.watchID = nil
        KeyStore.delete()
        paired = false
        watch = nil
        status = "Nicht gekoppelt"
        add("Kopplung entfernt")
    }

    // MARK: intern

    private func add(_ line: String) {
        let stamp = Date().formatted(date: .omitted, time: .standard)
        print("WATCHY:", line)
        log.insert("\(stamp)  \(line)", at: 0)
        if log.count > 100 { log.removeLast() }
        UserDefaults.standard.set(log, forKey: "watchLog")      // bleibt erhalten, auch wenn iOS die App im Hintergrund beendet
    }

    private func disconnect() {
        if let watch { central.cancelPeripheralConnection(watch) }
        central.stopScan()
        dataChar = nil
        infoChar = nil
    }

    /// Im Hintergrund gezielt nach dem Dienst der Uhr suchen (iOS weckt die App, sobald die Uhr funkt)
    /// und zusaetzlich eine dauerhaft wartende Verbindungsanfrage halten.
    private func armConnect() {
        guard let id = Settings.watchID else { return }
        if watch == nil { watch = central.retrievePeripherals(withIdentifiers: [id]).first }
        guard let watch else { return }
        watch.delegate = self
        if !pairingMode { central.scanForPeripherals(withServices: [Self.service]) }
        if watch.state != .connected {
            central.connect(watch, options: nil)
            add("Warte auf die Uhr (Verbindungsanfrage gestellt, Zustand \(watch.state.rawValue))")
        }
    }

    private func beginBackground() {
        if bgTask == .invalid {
            bgTask = UIApplication.shared.beginBackgroundTask { [weak self] in self?.endBackground() }
        }
    }

    private func endBackground() {
        if bgTask != .invalid { UIApplication.shared.endBackgroundTask(bgTask) }
        bgTask = .invalid
    }

    /// Nachricht in Stuecke teilen: [1, laenge_hi, laenge_lo, daten…], danach [0, daten…].
    private static func frame(_ payload: Data, size: Int = 180) -> [Data] {
        var out: [Data] = []
        var head = Data([1, UInt8(payload.count >> 8), UInt8(payload.count & 255)])
        head.append(payload.prefix(size - 3))
        out.append(head)
        var pos = size - 3
        while pos < payload.count {
            var c = Data([0])
            c.append(payload[pos..<min(pos + size - 1, payload.count)])
            out.append(c)
            pos += size - 1
        }
        return out
    }

    private func runSync() {
        guard let watch, let dataChar else { return }
        guard let key = KeyStore.load() else {
            add("Kein Schlüssel – bitte neu koppeln")
            status = "Bitte neu koppeln"
            return
        }
        if let last = lastSync, Date().timeIntervalSince(last) < 60, pendingText == nil, !Settings.imageDirty {
            add("Abgleich übersprungen (gerade erst erfolgt)")
            return
        }
        beginBackground()
        status = "Gleiche ab …"
        let text = pendingText
        pendingText = nil
        let nonce = self.nonce
        Task { @MainActor in
            if WeatherStore.shared.isStale { await WeatherStore.shared.refresh(); self.add(WeatherStore.shared.message) }
            CalendarSource.shared.reload()
            self.sendsImage = Settings.imageDirty && Settings.watchImage != nil
            let body = SyncPayload.build(text: text)
            let payload = Data(KeyStore.proof(key: key, nonce: nonce, body: body).utf8) + body   // Beweis (64 Zeichen) + JSON
            let size = min(watch.maximumWriteValueLength(for: .withResponse), 180)
            self.chunks = Self.frame(payload, size: size)
            self.chunkIndex = 0
            self.add("Sende \(payload.count) Bytes in \(self.chunks.count) Teilen")
            watch.writeValue(self.chunks[0], for: dataChar, type: .withResponse)
        }
    }

    // MARK: CBCentralManagerDelegate

    func centralManagerDidUpdateState(_ central: CBCentralManager) {
        add("Bluetooth-Zustand: \(central.state.rawValue) (\(UIApplication.shared.applicationState == .background ? "Hintergrund" : "aktiv"))")
        if central.state == .poweredOn {
            status = paired ? "Warte auf die Uhr" : "Nicht gekoppelt"
            armConnect()
        } else {
            status = "Bluetooth aus oder nicht erlaubt"
        }
    }

    func centralManager(_ central: CBCentralManager, willRestoreState dict: [String: Any]) {
        add("iOS hat die App für die Uhr neu gestartet (Wiederherstellung)")
        if let p = (dict[CBCentralManagerRestoredStatePeripheralsKey] as? [CBPeripheral])?.first {
            watch = p
            p.delegate = self
        }
    }

    func centralManager(_ central: CBCentralManager, didDiscover peripheral: CBPeripheral,
                        advertisementData: [String: Any], rssi RSSI: NSNumber) {
        let name = (advertisementData[CBAdvertisementDataLocalNameKey] as? String) ?? peripheral.name
        if pairingMode {
            guard name == Self.watchName else { return }
        } else {
            guard peripheral.identifier == Settings.watchID, peripheral.state != .connected else { return }
        }
        central.stopScan()
        add("Uhr gefunden (\(RSSI) dBm)\(pairingMode ? "" : " – im Hintergrund erkannt")")
        watch = peripheral
        peripheral.delegate = self
        status = "Verbinde …"
        central.connect(peripheral)
    }

    func centralManager(_ central: CBCentralManager, didConnect peripheral: CBPeripheral) {
        add("Verbunden")
        beginBackground()
        peripheral.delegate = self
        peripheral.discoverServices([Self.service])
    }

    func centralManager(_ central: CBCentralManager, didFailToConnect peripheral: CBPeripheral, error: Error?) {
        add("Verbindung fehlgeschlagen: \(error?.localizedDescription ?? "?")")
        armConnect()
    }

    func centralManager(_ central: CBCentralManager, didDisconnectPeripheral peripheral: CBPeripheral, error: Error?) {
        add("Getrennt\(error.map { ": \($0.localizedDescription)" } ?? "")")
        dataChar = nil
        infoChar = nil
        awaitingCode = false
        pairWritePending = false
        endBackground()
        if paired {
            status = "Warte auf die Uhr"
            armConnect()
        } else {
            status = pairingMode ? "Kopplung abgebrochen" : "Nicht gekoppelt"
        }
    }

    // MARK: CBPeripheralDelegate

    func peripheral(_ peripheral: CBPeripheral, didDiscoverServices error: Error?) {
        guard let s = peripheral.services?.first else { add("Dienst nicht gefunden"); return }
        peripheral.discoverCharacteristics([Self.dataUUID, Self.infoUUID], for: s)
    }

    func peripheral(_ peripheral: CBPeripheral, didDiscoverCharacteristicsFor service: CBService, error: Error?) {
        for c in service.characteristics ?? [] {
            if c.uuid == Self.dataUUID { dataChar = c }
            if c.uuid == Self.infoUUID { infoChar = c }
        }
        guard let infoChar else { add("Info-Eintrag fehlt"); return }
        stage = .info
        peripheral.readValue(for: infoChar)       // liefert die Zufallszahl der Uhr (und den Akkustand)
    }

    func peripheral(_ peripheral: CBPeripheral, didUpdateValueFor characteristic: CBCharacteristic, error: Error?) {
        if let error {
            add("Lesen fehlgeschlagen: \(error.localizedDescription)")
            return
        }
        guard let data = characteristic.value,
              let json = try? JSONSerialization.jsonObject(with: data) as? [String: Any] else {
            add("Info der Uhr unlesbar")
            return
        }
        nonce = json["n"] as? String ?? ""
        battery = json["p"] as? Int
        switch stage {
        case .info:
            if let b = battery { noteBattery(b) }
            if pairingMode {
                awaitingCode = true
                status = "Code der Uhr eingeben"
                add("Bitte den 6-stelligen Code eingeben, den die Uhr zeigt")
            } else {
                runSync()
            }
        case .afterCode:
            if let hex = json["k"] as? String, let key = Data(hex: hex), key.count == 16 {
                KeyStore.save(key)
                Settings.watchID = peripheral.identifier
                paired = true
                pairingMode = false
                add("Gekoppelt ✓")
                central.scanForPeripherals(withServices: [Self.service])
                runSync()
            } else {
                awaitingCode = true
                add("Code falsch – bitte noch einmal eingeben")
            }
        }
    }

    func peripheral(_ peripheral: CBPeripheral, didWriteValueFor characteristic: CBCharacteristic, error: Error?) {
        if pairWritePending {
            pairWritePending = false
            if let error { add("Code senden fehlgeschlagen: \(error.localizedDescription)"); return }
            stage = .afterCode
            if let infoChar { peripheral.readValue(for: infoChar) }
            return
        }
        if let error {
            add("Senden fehlgeschlagen: \(error.localizedDescription)")
            chunks = []
            return
        }
        chunkIndex += 1
        if chunkIndex < chunks.count {
            peripheral.writeValue(chunks[chunkIndex], for: characteristic, type: .withResponse)
        } else if !chunks.isEmpty {
            chunks = []
            lastSync = Date()
            if sendsImage { Settings.imageDirty = false; sendsImage = false; add("Bild übertragen") }
            status = "Abgleich fertig"
            add("Abgleich fertig ✓")
        }
    }
}
