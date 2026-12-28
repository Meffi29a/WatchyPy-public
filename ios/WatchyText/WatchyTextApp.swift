import BackgroundTasks
import SwiftUI

@main
struct WatchyTextApp: App {
    static let weatherTask = Bundle.main.bundleIdentifier! + ".weather"

    init() {
        _ = WatchLink.shared                 // startet Bluetooth (und stellt die Verbindung wieder her)
    }

    var body: some Scene {
        WindowGroup { ContentView() }
            .backgroundTask(.appRefresh(Self.weatherTask)) {
                await WeatherStore.shared.refresh()
                Self.scheduleWeather()
            }
    }

    static func scheduleWeather() {
        let request = BGAppRefreshTaskRequest(identifier: weatherTask)
        request.earliestBeginDate = Date(timeIntervalSinceNow: Double(Settings.weatherHours) * 3600)
        try? BGTaskScheduler.shared.submit(request)
    }
}
