import Foundation

/// Ein Ort fuer das Wetter (fest gewaehlt oder aus der Suche).
struct City: Codable, Identifiable, Equatable {
    var name: String
    var state: String?
    var country: String
    var lat: Double
    var lon: Double
    var id: String { String(format: "%.3f,%.3f", lat, lon) }
    var title: String { [name, state, country].compactMap { $0 }.filter { !$0.isEmpty }.joined(separator: ", ") }
}

/// Einstellungen der App (UserDefaults).
enum Settings {
    private static let d = UserDefaults.standard

    static var syncMinutes: Int {
        get { d.object(forKey: "syncMinutes") as? Int ?? 60 }
        set { d.set(newValue, forKey: "syncMinutes") }
    }
    /// Zwei Zeitfenster fuer die Anzeige der Uhr: von..bis (Stunden) alle `ivInner` Minuten, sonst alle `ivOuter`.
    static var ivFrom: Int {
        get { d.object(forKey: "ivFrom") as? Int ?? 0 }
        set { d.set(newValue, forKey: "ivFrom") }
    }
    static var ivTo: Int {
        get { d.object(forKey: "ivTo") as? Int ?? 4 }
        set { d.set(newValue, forKey: "ivTo") }
    }
    static var ivInner: Int {
        get { d.object(forKey: "ivInner") as? Int ?? 15 }
        set { d.set(newValue, forKey: "ivInner") }
    }
    static var ivOuter: Int {
        get { d.object(forKey: "ivOuter") as? Int ?? 5 }
        set { d.set(newValue, forKey: "ivOuter") }
    }
    /// Bild für die ausgeschaltete Uhr (5000 Byte, siehe WatchImage) und ob es noch zur Uhr muss.
    static var watchImage: Data? {
        get { d.data(forKey: "watchImage") }
        set { d.set(newValue, forKey: "watchImage") }
    }
    static var imageDirty: Bool {
        get { d.bool(forKey: "imageDirty") }
        set { d.set(newValue, forKey: "imageDirty") }
    }
    static var watchID: UUID? {
        get { d.string(forKey: "watchID").flatMap(UUID.init) }
        set { d.set(newValue?.uuidString, forKey: "watchID") }
    }

    // MARK: Standort und Wetter-Ort

    /// Letzter bekannter Standort des iPhones.
    static var lat: Double {
        get { d.object(forKey: "lat") as? Double ?? Secrets.defaultLat }
        set { d.set(newValue, forKey: "lat") }
    }
    static var lon: Double {
        get { d.object(forKey: "lon") as? Double ?? Secrets.defaultLon }
        set { d.set(newValue, forKey: "lon") }
    }
    /// Name des aktuellen Standorts (aus der Rueckwaertssuche), nur zur Anzeige.
    static var locName: String {
        get { d.string(forKey: "locName") ?? "" }
        set { d.set(newValue, forKey: "locName") }
    }
    /// Gespeicherte feste Staedte.
    static var cities: [City] {
        get { (d.data(forKey: "cities")).flatMap { try? JSONDecoder().decode([City].self, from: $0) } ?? [] }
        set { d.set(try? JSONEncoder().encode(newValue), forKey: "cities") }
    }
    /// "current" = aktueller Standort, sonst die id einer gespeicherten Stadt.
    static var weatherSelection: String {
        get { d.string(forKey: "weatherSelection") ?? "current" }
        set { d.set(newValue, forKey: "weatherSelection") }
    }

    /// Koordinaten und Name, fuer die gerade das Wetter geholt wird.
    static var weatherPlace: (lat: Double, lon: Double, name: String) {
        if weatherSelection != "current", let c = cities.first(where: { $0.id == weatherSelection }) {
            return (c.lat, c.lon, c.title)
        }
        return (lat, lon, locName.isEmpty ? "Aktueller Standort" : "Aktueller Standort (\(locName))")
    }

    // MARK: Kalender

    /// Wie oft das Wetter neu abgerufen wird (Stunden).
    static var weatherHours: Int {
        get { d.object(forKey: "weatherHours2") as? Int ?? 3 }
        set { d.set(newValue, forKey: "weatherHours2") }
    }

    /// Wie viele Tage im Voraus Termine abgerufen werden.
    static var calendarDays: Int {
        get { d.object(forKey: "calendarDays") as? Int ?? 7 }
        set { d.set(newValue, forKey: "calendarDays") }
    }

    /// IDs der Kalender, die NICHT zur Uhr gehen sollen. So sind neue Kalender automatisch dabei.
    static var excludedCalendars: Set<String> {
        get { Set(d.stringArray(forKey: "excludedCalendars") ?? []) }
        set { d.set(Array(newValue), forKey: "excludedCalendars") }
    }
}
