import Foundation

/// Baut die Nachricht an die Uhr. Alle Zeiten sind "lokale Sekunden seit 2000-01-01".
enum SyncPayload {
    static func localOffset(_ date: Date) -> Int {
        TimeZone.current.secondsFromGMT(for: date) - 946_684_800
    }

    static func local2000(_ date: Date) -> Int { Int(date.timeIntervalSince1970) + localOffset(date) }

    @MainActor
    static func build(text: String? = nil) -> Data {
        let now = Date()
        let c = Calendar.current.dateComponents([.year, .month, .day, .hour, .minute, .second], from: now)
        var msg: [String: Any] = [
            "now": [c.year!, c.month!, c.day!, c.hour!, c.minute!, c.second!],
            "sync": Settings.syncMinutes,
            "iv": [Settings.ivFrom, Settings.ivTo, Settings.ivInner, Settings.ivOuter],
        ]
        if Settings.imageDirty, let image = Settings.watchImage {
            msg["img"] = image.base64EncodedString()      // groß: Wetter und Termine kommen dann beim nächsten Abgleich
        } else if let w = WeatherStore.shared.payload(now: now, localOffset: localOffset(now)) {
            msg["w"] = w
        }
        if !(Settings.imageDirty && Settings.watchImage != nil), CalendarSource.shared.allowed {
            msg["c"] = CalendarSource.shared.upcoming.map {
                [local2000($0.start), local2000($0.end), CalendarSource.ascii($0.title), $0.allDay ? 1 : 0] as [Any]
            }
        }
        if let text { msg["t"] = String(CalendarSource.ascii(text).prefix(100)) }
        return (try? JSONSerialization.data(withJSONObject: msg)) ?? Data()
    }
}
