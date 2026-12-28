import MapKit

/// Staedte-Vorschlaege waehrend des Tippens (Apple-Ortssuche). Gewaehlte Vorschlaege werden zu Koordinaten aufgeloest.
@MainActor
final class CitySearch: NSObject, ObservableObject, MKLocalSearchCompleterDelegate {
    @Published var completions: [MKLocalSearchCompletion] = []
    private let completer = MKLocalSearchCompleter()

    override init() {
        super.init()
        completer.delegate = self
        completer.resultTypes = .address
    }

    func update(_ query: String) {
        if query.trimmingCharacters(in: .whitespaces).count < 2 {
            completions = []
            completer.queryFragment = ""
        } else {
            completer.queryFragment = query
        }
    }

    /// Nur Orte, keine Strassen: keine Hausnummer im Titel, im Untertitel kein Komma.
    private static func isPlace(_ c: MKLocalSearchCompletion) -> Bool {
        !c.title.contains(where: \.isNumber) && !c.subtitle.contains(",") && !c.title.contains(",")
    }

    nonisolated func completerDidUpdateResults(_ completer: MKLocalSearchCompleter) {
        let results = completer.results
        Task { @MainActor in self.completions = Array(results.filter(Self.isPlace).prefix(6)) }
    }

    nonisolated func completer(_ completer: MKLocalSearchCompleter, didFailWithError error: Error) {}

    func resolve(_ completion: MKLocalSearchCompletion) async -> City? {
        let request = MKLocalSearch.Request(completion: completion)
        request.resultTypes = .address
        guard let item = try? await MKLocalSearch(request: request).start().mapItems.first else { return nil }
        let p = item.placemark
        return City(name: p.locality ?? p.name ?? completion.title, state: p.administrativeArea,
                    country: p.isoCountryCode ?? "", lat: p.coordinate.latitude, lon: p.coordinate.longitude)
    }
}
