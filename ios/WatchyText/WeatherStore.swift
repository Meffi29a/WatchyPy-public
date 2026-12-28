import Foundation

struct HourPoint: Codable {
    var temp: Double
    var rain: Double      // mm in dieser Stunde
    var id: Int           // OpenWeatherMap-Wettercode
    var night: Bool? = nil  // aus dem OWM-Symbol (…n = Nacht); nil bei alten gespeicherten Daten
}

/// Holt das Wetter von OpenWeatherMap (One Call 3.0) und behaelt die Stundenwerte,
/// auch die schon vergangenen: damit laesst sich die Regenmenge des ganzen Tages bestimmen.
@MainActor
final class WeatherStore: ObservableObject {
    static let shared = WeatherStore()

    @Published private(set) var lastFetch: Date?
    @Published private(set) var message = ""
    private var hours: [Int: HourPoint] = [:]      // Schluessel: Beginn der Stunde (Unix-Zeit)

    private static let hoursKey = "weatherHours", fetchKey = "weatherFetch"

    init() {
        if let data = UserDefaults.standard.data(forKey: Self.hoursKey),
           let saved = try? JSONDecoder().decode([Int: HourPoint].self, from: data) { hours = saved }
        lastFetch = UserDefaults.standard.object(forKey: Self.fetchKey) as? Date
    }

    var isStale: Bool { lastFetch.map { Date().timeIntervalSince($0) > Double(Settings.weatherHours) * 3600 } ?? true }
    var current: HourPoint? { hours[Self.hourStart(Date())] }
    var count: Int { hours.count }

    /// Prueft den Schluessel mit einer echten Abfrage der One-Call-Schnittstelle.
    static func checkKey(_ key: String) async -> String {
        guard !key.isEmpty else { return "Kein Schlüssel eingetragen" }
        var comps = URLComponents(string: "https://api.openweathermap.org/data/3.0/onecall")!
        comps.queryItems = [.init(name: "lat", value: "52.5"), .init(name: "lon", value: "13.4"),
                            .init(name: "exclude", value: "minutely,hourly,daily,alerts"), .init(name: "appid", value: key)]
        var request = URLRequest(url: comps.url!)
        request.timeoutInterval = 8
        guard let (_, response) = try? await URLSession.shared.data(for: request),
              let code = (response as? HTTPURLResponse)?.statusCode else { return "Keine Verbindung zum Wetterdienst" }
        switch code {
        case 200: return "Schlüssel gültig ✓"
        case 401: return "Schlüssel abgelehnt (ungültig oder One Call 3.0 nicht freigeschaltet)"
        case 429: return "Zu viele Abfragen – Limit erreicht"
        default: return "Antwort vom Wetterdienst: \(code)"
        }
    }

    /// Ort wurde gewechselt: alte Werte gehoeren zu einem anderen Ort, also verwerfen und neu laden.
    func locationChanged() {
        hours = [:]
        lastFetch = nil
        UserDefaults.standard.removeObject(forKey: Self.hoursKey)
        UserDefaults.standard.removeObject(forKey: Self.fetchKey)
        message = "Ort gewechselt …"
        Task { await refresh() }
    }

    /// Ortssuche ueber die Geocoding-Schnittstelle von OpenWeatherMap (fuer die Autovervollstaendigung).
    static func search(_ query: String) async -> [City] {
        let q = query.trimmingCharacters(in: .whitespaces)
        guard q.count >= 2, !APIKey.current.isEmpty else { return [] }
        var comps = URLComponents(string: "https://api.openweathermap.org/geo/1.0/direct")!
        comps.queryItems = [.init(name: "q", value: q), .init(name: "limit", value: "6"), .init(name: "appid", value: APIKey.current)]
        var request = URLRequest(url: comps.url!)
        request.timeoutInterval = 6
        guard let (data, response) = try? await URLSession.shared.data(for: request),
              (response as? HTTPURLResponse)?.statusCode == 200,
              let list = try? JSONSerialization.jsonObject(with: data) as? [[String: Any]] else { return [] }
        var seen = Set<String>()
        return list.compactMap { item -> City? in
            guard let name = item["name"] as? String, let lat = item["lat"] as? Double, let lon = item["lon"] as? Double else { return nil }
            let city = City(name: name, state: item["state"] as? String, country: (item["country"] as? String) ?? "", lat: lat, lon: lon)
            return seen.insert(city.id).inserted ? city : nil
        }
    }

    static func hourStart(_ date: Date) -> Int { Int(date.timeIntervalSince1970) / 3600 * 3600 }

    func refresh() async {
        guard !APIKey.current.isEmpty else { message = "Kein Wetter-Schluessel"; return }
        var comps = URLComponents(string: "https://api.openweathermap.org/data/3.0/onecall")!
        comps.queryItems = [
            .init(name: "lat", value: String(Settings.weatherPlace.lat)), .init(name: "lon", value: String(Settings.weatherPlace.lon)),
            .init(name: "exclude", value: "minutely,daily,alerts,current"),
            .init(name: "units", value: "metric"), .init(name: "appid", value: APIKey.current),
        ]
        var request = URLRequest(url: comps.url!)
        request.timeoutInterval = 8
        do {
            let (data, response) = try await URLSession.shared.data(for: request)
            guard (response as? HTTPURLResponse)?.statusCode == 200,
                  let json = try JSONSerialization.jsonObject(with: data) as? [String: Any],
                  let list = json["hourly"] as? [[String: Any]] else {
                message = "Wetter: Antwort ungueltig (\((response as? HTTPURLResponse)?.statusCode ?? 0))"
                return
            }
            for h in list {
                guard let dt = h["dt"] as? Int, let temp = h["temp"] as? Double else { continue }
                let rain = ((h["rain"] as? [String: Any])?["1h"] as? Double) ?? 0
                let id = ((h["weather"] as? [[String: Any]])?.first?["id"] as? Int) ?? 800
                let icon = ((h["weather"] as? [[String: Any]])?.first?["icon"] as? String) ?? ""
                hours[dt / 3600 * 3600] = HourPoint(temp: temp, rain: rain, id: id, night: icon.hasSuffix("n"))
            }
            let cutoff = Self.hourStart(Calendar.current.startOfDay(for: Date())) - 24 * 3600
            hours = hours.filter { $0.key >= cutoff }
            lastFetch = Date()
            message = "Wetter geladen (\(list.count) Stunden)"
            UserDefaults.standard.set(try? JSONEncoder().encode(hours), forKey: Self.hoursKey)
            UserDefaults.standard.set(lastFetch, forKey: Self.fetchKey)
        } catch {
            message = "Wetter: \(error.localizedDescription)"
        }
    }

    /// Wettercode fuer die Uhr (Bild-Nummer): 0 Sonne, 1 heiter, 2 wolkig, 3 Regen, 4 Gewitter, 5 Schnee,
    /// 6 Nebel, 7 Starkregen, 8 Schauer, 9 Schneeregen. +10 = Nacht (gibt es fuer 0 und 1 als Mond-Bilder).
    /// Zuordnung wie im alten esphome-for-watchy-Projekt.
    static func code(_ id: Int, night: Bool = false) -> Int {
        var c: Int
        switch id {
        case 200..<300: c = 4
        case 302, 312, 314, 321, 502, 503, 504: c = 7
        case 300..<400, 500, 501: c = 3
        case 511, 611, 612, 613, 615, 616: c = 9
        case 520..<540: c = 8
        case 600..<700: c = 5
        case 700..<800: c = 6
        case 800, 801: c = 0
        case 802, 803: c = 1
        default: c = 2
        }
        return night ? c + 10 : c
    }

    /// Stundenwerte von heute 00:00 bis 36 Stunden voraus, in der Form, die die Uhr erwartet.
    func payload(now: Date, localOffset: Int) -> [String: Any]? {
        guard !hours.isEmpty else { return nil }
        let t0 = Self.hourStart(Calendar.current.startOfDay(for: now))
        let last = Self.hourStart(now) + 36 * 3600
        var T: [Int] = [], R: [Int] = [], C: [Int] = []
        for t in stride(from: t0, through: last, by: 3600) {
            if let p = hours[t] {
                T.append(Int((p.temp * 10).rounded())); R.append(Int((p.rain * 10).rounded())); C.append(Self.code(p.id, night: p.night ?? false))
            } else {
                T.append(-9999); R.append(0); C.append(0)
            }
        }
        return ["t0": t0 + localOffset, "T": T, "R": R, "C": C]
    }
}
