import EventKit
import Foundation

struct CalEntry: Identifiable {
    let id = UUID()
    let start: Date, end: Date, title: String, allDay: Bool, calendar: String
}

struct CalInfo: Identifiable {
    let id: String
    let title: String
    let source: String
    let count: Int      // Termine im gewaehlten Zeitraum
}

/// Liest die naechsten Termine aus den gewaehlten Kalendern des iPhones (auch ganztaegige).
@MainActor
final class CalendarSource: ObservableObject {
    static let shared = CalendarSource()
    @Published private(set) var upcoming: [CalEntry] = []
    @Published private(set) var available: [CalInfo] = []
    @Published private(set) var allowed = EKEventStore.authorizationStatus(for: .event) == .fullAccess
    @Published private(set) var excluded = Settings.excludedCalendars
    /// Abzurufende Tage; eine Aenderung laedt die Termine sofort neu.
    @Published var days = Settings.calendarDays {
        didSet { Settings.calendarDays = days; reload() }
    }
    private let store = EKEventStore()

    func requestAccess() async {
        allowed = (try? await store.requestFullAccessToEvents()) ?? false
        reload()
    }

    func isOn(_ id: String) -> Bool { !excluded.contains(id) }

    func set(_ id: String, on: Bool) {
        if on { excluded.remove(id) } else { excluded.insert(id) }
        Settings.excludedCalendars = excluded
        reload()
    }

    /// Alle gewaehlten Kalender, Termine der naechsten `days` Tage, bis zu 20.
    func reload() {
        guard allowed else { return }
        let now = Date()
        let calendars = store.calendars(for: .event)
        let predicate = store.predicateForEvents(withStart: now.addingTimeInterval(-3600),
                                                 end: now.addingTimeInterval(Double(days) * 24 * 3600), calendars: calendars)
        let events = store.events(matching: predicate).filter { $0.endDate > now }
        var counts: [String: Int] = [:]
        for e in events { counts[e.calendar.calendarIdentifier, default: 0] += 1 }
        available = calendars
            .map { CalInfo(id: $0.calendarIdentifier, title: $0.title, source: $0.source.title, count: counts[$0.calendarIdentifier] ?? 0) }
            .sorted { ($0.source, $0.title) < ($1.source, $1.title) }
        upcoming = events
            .filter { isOn($0.calendar.calendarIdentifier) }
            .sorted { $0.startDate < $1.startDate }
            .prefix(20)
            .map { CalEntry(start: $0.startDate, end: $0.endDate, title: $0.title ?? "", allDay: $0.isAllDay, calendar: $0.calendar.title) }
    }

    /// Die Schrift der Uhr kennt nur ASCII.
    static func ascii(_ s: String) -> String {
        var t = s
        for (a, b) in [("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("Ä", "Ae"), ("Ö", "Oe"), ("Ü", "Ue"), ("ß", "ss")] {
            t = t.replacingOccurrences(of: a, with: b)
        }
        t = t.folding(options: .diacriticInsensitive, locale: nil)
        return String(t.map { $0.isASCII && !$0.isNewline ? $0 : "?" }.prefix(22))
    }
}
