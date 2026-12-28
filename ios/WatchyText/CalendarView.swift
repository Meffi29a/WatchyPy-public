import SwiftUI

/// Kalender: abzurufende Tage, Untermenü „Welche Kalender“, abgerufene Termine.
struct CalendarView: View {
    @ObservedObject private var calendar = CalendarSource.shared

    private var activeCount: Int { calendar.available.filter { calendar.isOn($0.id) }.count }

    var body: some View {
        Form {
            if !calendar.allowed {
                Section {
                    Button("Kalenderzugriff erlauben") { Task { await calendar.requestAccess() } }
                }
            }
            Section("Zeitraum") {
                Picker("Abzurufende Tage", selection: $calendar.days) {
                    ForEach([1, 2, 3, 5, 7, 14, 30], id: \.self) { Text($0 == 1 ? "1 Tag" : "\($0) Tage").tag($0) }
                }
                Text("Gilt ab dem nächsten Abgleich. Die Uhr speichert bis zu 20 Termine.")
                    .font(.footnote).foregroundStyle(.secondary)
            }
            Section {
                NavigationLink { CalendarPickerView() } label: {
                    LabeledContent("Welche Kalender", value: "\(activeCount) von \(calendar.available.count)")
                }
            }
            Section("Abgerufene Termine") {
                if calendar.allowed && calendar.upcoming.isEmpty {
                    Text("Keine Termine in den gewählten Kalendern").foregroundStyle(.secondary)
                }
                ForEach(calendar.upcoming) { e in
                    VStack(alignment: .leading) {
                        Text(e.title)
                        Text("\(e.allDay ? e.start.formatted(date: .abbreviated, time: .omitted) + " · ganztägig" : e.start.formatted(date: .abbreviated, time: .shortened)) · \(e.calendar)")
                            .font(.footnote).foregroundStyle(.secondary)
                    }
                }
            }
        }
        .navigationTitle("Kalender")
        .onAppear { calendar.reload() }
    }
}

/// Untermenü: einzelne Kalender an- und abwählen.
struct CalendarPickerView: View {
    @ObservedObject private var calendar = CalendarSource.shared

    var body: some View {
        Form {
            Section("Kalender für die Uhr") {
                ForEach(calendar.available) { cal in
                    Toggle(isOn: Binding(get: { calendar.isOn(cal.id) }, set: { calendar.set(cal.id, on: $0) })) {
                        VStack(alignment: .leading) {
                            Text(cal.title)
                            Text("\(cal.source) · \(cal.count) Termine in \(calendar.days) \(calendar.days == 1 ? "Tag" : "Tagen")")
                                .font(.footnote).foregroundStyle(.secondary)
                        }
                    }
                }
            }
            Section {
                Text("Neue Kalender sind automatisch dabei.").font(.footnote).foregroundStyle(.secondary)
            }
        }
        .navigationTitle("Welche Kalender")
    }
}
