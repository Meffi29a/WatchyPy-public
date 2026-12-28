import SwiftUI

/// Startseite: Zustand der Uhr oben, darunter die Menüpunkte.
struct ContentView: View {
    @Environment(\.scenePhase) private var scenePhase
    @ObservedObject private var link = WatchLink.shared
    @ObservedObject private var weather = WeatherStore.shared
    @ObservedObject private var calendar = CalendarSource.shared

    var body: some View {
        NavigationStack {
            List {
                Section {
                    LabeledContent("Uhr", value: link.paired ? link.status : "Nicht gekoppelt")
                    if let b = link.battery { LabeledContent("Akku der Uhr", value: "\(b) %") }
                    if let p = link.chargedPct, let t = link.chargedAt {
                        LabeledContent("Zuletzt geladen", value: "\(p) % · \(t.formatted(date: .abbreviated, time: .shortened))")
                        if let b = link.battery, p > b, t.timeIntervalSinceNow < -6 * 3600 {
                            LabeledContent("Verbrauch", value: String(format: "%.1f %% pro Tag", Double(p - b) / (-t.timeIntervalSinceNow / 86400)))
                        }
                    }
                    if let t = link.lastSync {
                        LabeledContent("Letzter Abgleich", value: t.formatted(date: .abbreviated, time: .shortened))
                    }
                }
                Section {
                    NavigationLink { SetupView() } label: {
                        Label("Setup", systemImage: "gearshape")
                    }
                    NavigationLink { CalendarView() } label: {
                        Label("Kalender", systemImage: "calendar")
                    }
                    NavigationLink { WeatherView() } label: {
                        Label("Wetter", systemImage: "cloud.sun")
                    }
                    NavigationLink { ImageView() } label: {
                        Label("Bild", systemImage: "photo")
                    }
                }
            }
            .navigationTitle("Watchy")
            .onChange(of: scenePhase) {
                link.note("App: \(scenePhase == .active ? "aktiv" : scenePhase == .background ? "Hintergrund" : "inaktiv")")
                if scenePhase == .background { link.rearm() }
            }
            .task {
                WatchyTextApp.scheduleWeather()     // erst jetzt: der Handler ist dann registriert
                LocationSource.shared.update()
                await calendar.requestAccess()
                calendar.reload()
                if weather.isStale { await weather.refresh() }
            }
        }
    }
}
