import SwiftUI

/// Setup: Verbindung zur Uhr und Abgleich-Intervall. Untermenü: Debug.
struct SetupView: View {
    @ObservedObject private var link = WatchLink.shared
    @State private var code = ""
    @State private var interval = Settings.syncMinutes
    @State private var ivFrom = Settings.ivFrom
    @State private var ivTo = Settings.ivTo
    @State private var ivInner = Settings.ivInner
    @State private var ivOuter = Settings.ivOuter

    var body: some View {
        Form {
            Section("Verbindung") {
                LabeledContent("Status", value: link.status)
                if let b = link.battery { LabeledContent("Akku der Uhr", value: "\(b) %") }
                if let t = link.lastSync {
                    LabeledContent("Letzter Abgleich", value: t.formatted(date: .abbreviated, time: .shortened))
                }
                if link.paired {
                    Button("Jetzt abgleichen") { link.syncNow() }
                    Button("Kopplung entfernen", role: .destructive) { link.unpair() }
                } else {
                    Button("Mit Uhr koppeln") { link.startPairing() }
                    if link.awaitingCode {
                        TextField("6-stelliger Code von der Uhr", text: $code)
                            .keyboardType(.numberPad)
                        Button("Code bestätigen") { link.submitCode(code); code = "" }
                            .disabled(code.count != 6)
                    }
                    Text("An der Uhr: Taste → Menü → Koppeln. Dann zeigt die Uhr einen 6-stelligen Code, den du hier eingibst.")
                        .font(.footnote).foregroundStyle(.secondary)
                }
            }
            Section("Synchronisation") {
                Picker("Abgleich alle", selection: $interval) {
                    ForEach([15, 30, 60, 120, 240], id: \.self) { Text("\($0) Minuten").tag($0) }
                }
                .onChange(of: interval) { Settings.syncMinutes = interval }
                Text("Gilt ab dem nächsten Abgleich. Kürzer heißt mehr Akkuverbrauch an der Uhr.")
                    .font(.footnote).foregroundStyle(.secondary)
            }
            Section("Anzeige der Uhr") {
                Picker("Zeitraum von", selection: $ivFrom) {
                    ForEach(0..<24, id: \.self) { Text("\($0) Uhr").tag($0) }
                }
                Picker("bis", selection: $ivTo) {
                    ForEach(0...24, id: \.self) { Text("\($0) Uhr").tag($0) }
                }
                Picker("Im Zeitraum alle", selection: $ivInner) {
                    ForEach(1...15, id: \.self) { Text("\($0) Minuten").tag($0) }
                }
                Picker("Sonst alle", selection: $ivOuter) {
                    ForEach(1...15, id: \.self) { Text("\($0) Minuten").tag($0) }
                }
                Text("So oft ändert sich die Anzeige. Die Uhr geht vor: bei 5 Minuten wird aus 12:01 also 12:05. Längere Abstände sparen Strom. Gilt ab dem nächsten Abgleich.")
                    .font(.footnote).foregroundStyle(.secondary)
            }
            .onChange(of: ivFrom) { Settings.ivFrom = ivFrom }
            .onChange(of: ivTo) { Settings.ivTo = ivTo }
            .onChange(of: ivInner) { Settings.ivInner = ivInner }
            .onChange(of: ivOuter) { Settings.ivOuter = ivOuter }
            Section {
                NavigationLink { DebugView() } label: { Label("Debug", systemImage: "ladybug") }
            }
        }
        .navigationTitle("Setup")
    }
}

/// Debug: Protokoll, Protokoll löschen, Testnachricht.
struct DebugView: View {
    @ObservedObject private var link = WatchLink.shared
    @State private var text = "Hello World"

    var body: some View {
        Form {
            Section("Testnachricht") {
                TextField("Text", text: $text)
                Button("An die Uhr senden") { link.syncNow(text: text) }
                    .disabled(!link.paired || text.isEmpty)
            }
            Section("Protokoll (\(link.log.count) Einträge)") {
                Button("Protokoll löschen", role: .destructive) { link.clearLog() }
                    .disabled(link.log.isEmpty)
                ForEach(Array(link.log.enumerated()), id: \.offset) { Text($1).font(.footnote) }
            }
        }
        .navigationTitle("Debug")
    }
}
