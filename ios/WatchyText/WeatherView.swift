import SwiftUI

/// Wetter: aktueller Stand, Intervall, API (Schlüssel) und Standort.
struct WeatherView: View {
    @ObservedObject private var weather = WeatherStore.shared
    @StateObject private var citySearch = CitySearch()
    // Intervall
    @State private var hours = Settings.weatherHours
    // API
    @State private var keyInput = ""
    @State private var keyResult = ""
    @State private var checking = false
    @State private var keyIsCustom = APIKey.isCustom
    // Standort
    @State private var selection = Settings.weatherSelection
    @State private var cities = Settings.cities
    @State private var query = ""
    @State private var suggestions: [City] = []
    @State private var searching = false
    @State private var searchTask: Task<Void, Never>?

    var body: some View {
        Form {
            currentSection
            intervalSection
            apiSection
            placeSection
        }
        .navigationTitle("Wetter")
    }

    // MARK: Abschnitte

    private var currentSection: some View {
        Section("Aktuell") {
            LabeledContent("Ort", value: Settings.weatherPlace.name)
            LabeledContent("Temperatur", value: weather.current.map { String(format: "%.1f °C", $0.temp) } ?? "–")
            LabeledContent("Abgerufen", value: weather.lastFetch.map { $0.formatted(date: .abbreviated, time: .shortened) } ?? "noch nie")
            Button("Jetzt abrufen") { Task { LocationSource.shared.update(); await weather.refresh() } }
            if !weather.message.isEmpty { Text(weather.message).font(.footnote).foregroundStyle(.secondary) }
        }
    }

    private var intervalSection: some View {
        Section("Intervall") {
            Picker("Abrufen alle", selection: $hours) {
                ForEach([1, 3, 6, 12], id: \.self) { Text($0 == 1 ? "1 Stunde" : "\($0) Stunden").tag($0) }
            }
            .onChange(of: hours) { Settings.weatherHours = hours; WatchyTextApp.scheduleWeather() }
            Text("Die Uhr bekommt beim nächsten Abgleich die zuletzt abgerufenen Daten. Häufigeres Abrufen verbraucht Abfragen beim Wetterdienst.")
                .font(.footnote).foregroundStyle(.secondary)
        }
    }

    private var apiSection: some View {
        Section("API") {
            LabeledContent("Dienst", value: "OpenWeatherMap")
            LabeledContent("Schnittstelle", value: "One Call 3.0")
            LabeledContent("Schlüssel", value: APIKey.masked)
            LabeledContent("Quelle", value: keyIsCustom ? "In der App eingegeben" : "Beim Bauen eingetragen")
            SecureField("Neuen Schlüssel eingeben", text: $keyInput)
                .textInputAutocapitalization(.never)
                .autocorrectionDisabled()
            Button("Schlüssel speichern") {
                KeyStore.saveAPIKey(keyInput.trimmingCharacters(in: .whitespacesAndNewlines))
                keyInput = ""
                keyIsCustom = APIKey.isCustom
                keyResult = ""
                weather.locationChanged()       // mit dem neuen Schlüssel sofort neu abrufen
            }
            .disabled(keyInput.trimmingCharacters(in: .whitespaces).isEmpty)
            if keyIsCustom {
                Button("Eingegebenen Schlüssel entfernen", role: .destructive) {
                    KeyStore.saveAPIKey("")
                    keyIsCustom = APIKey.isCustom
                    keyResult = ""
                }
            }
            Button(checking ? "Prüfe …" : "Schlüssel prüfen") {
                checking = true
                Task {
                    keyResult = await WeatherStore.checkKey(APIKey.current)
                    checking = false
                }
            }
            .disabled(checking)
            if !keyResult.isEmpty { Text(keyResult).font(.footnote).foregroundStyle(.secondary) }
        }
    }

    private var placeSection: some View {
        Section("Standort") {
            placeRow(title: "Aktueller Standort", subtitle: Settings.locName, id: "current")
            ForEach(cities) { city in
                placeRow(title: city.title, subtitle: nil, id: city.id)
            }
            .onDelete { offsets in
                let removed = offsets.map { cities[$0].id }
                cities.remove(atOffsets: offsets)
                Settings.cities = cities
                if removed.contains(selection) { choose("current") }
            }
            TextField("Stadt suchen, z. B. Hamburg", text: $query)
                .autocorrectionDisabled()
                .onChange(of: query) { search() }
            // Vorschläge beim Tippen (Apple-Ortssuche), danach die Treffer des Wetterdienstes
            ForEach(citySearch.completions, id: \.self) { c in
                Button {
                    Task { if let city = await citySearch.resolve(c) { add(city) } }
                } label: {
                    VStack(alignment: .leading) {
                        Text(c.title)
                        if !c.subtitle.isEmpty { Text(c.subtitle).font(.footnote).foregroundStyle(.secondary) }
                    }
                }
                .foregroundStyle(.primary)
            }
            if searching { ProgressView() }
            ForEach(suggestions) { s in
                Button { add(s) } label: {
                    VStack(alignment: .leading) {
                        Text(s.title)
                        Text("Wetterdienst · " + String(format: "%.2f, %.2f", s.lat, s.lon)).font(.footnote).foregroundStyle(.secondary)
                    }
                }
                .foregroundStyle(.primary)
            }
            if query.count >= 2 && !searching && suggestions.isEmpty && citySearch.completions.isEmpty {
                Text("Nichts gefunden").font(.footnote).foregroundStyle(.secondary)
            }
        }
    }

    private func placeRow(title: String, subtitle: String?, id: String) -> some View {
        Button { choose(id) } label: {
            HStack {
                VStack(alignment: .leading) {
                    Text(title)
                    if let subtitle, !subtitle.isEmpty { Text(subtitle).font(.footnote).foregroundStyle(.secondary) }
                }
                Spacer()
                if selection == id { Image(systemName: "checkmark").foregroundStyle(.tint) }
            }
        }
        .foregroundStyle(.primary)
    }

    // MARK: Aktionen

    private func choose(_ id: String) {
        guard selection != id else { return }
        selection = id
        Settings.weatherSelection = id
        if id == "current" { LocationSource.shared.update() }
        weather.locationChanged()
    }

    private func add(_ city: City) {
        if !cities.contains(city) {
            cities.append(city)
            Settings.cities = cities
        }
        query = ""
        suggestions = []
        citySearch.update("")
        choose(city.id)
    }

    /// Autovervollständigung: kurz warten, bis nicht mehr getippt wird, dann die Schnittstelle fragen.
    private func search() {
        searchTask?.cancel()
        citySearch.update(query)
        let q = query
        guard q.trimmingCharacters(in: .whitespaces).count >= 2 else {
            suggestions = []
            searching = false
            return
        }
        searching = true
        searchTask = Task {
            try? await Task.sleep(nanoseconds: 350_000_000)
            if Task.isCancelled { return }
            let found = await WeatherStore.search(q)
            if Task.isCancelled { return }
            suggestions = found
            searching = false
        }
    }
}
