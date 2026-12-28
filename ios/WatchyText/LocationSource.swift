import CoreLocation

/// Merkt sich den letzten Standort fuer die Wetterabfrage und dessen Ortsnamen.
final class LocationSource: NSObject, CLLocationManagerDelegate {
    static let shared = LocationSource()
    private let manager = CLLocationManager()

    func update() {
        manager.delegate = self
        manager.desiredAccuracy = kCLLocationAccuracyKilometer
        if manager.authorizationStatus == .notDetermined { manager.requestWhenInUseAuthorization() }
        manager.requestLocation()
    }

    func locationManager(_ m: CLLocationManager, didUpdateLocations l: [CLLocation]) {
        guard let loc = l.last else { return }
        let moved = loc.distance(from: CLLocation(latitude: Settings.lat, longitude: Settings.lon))
        Settings.lat = loc.coordinate.latitude
        Settings.lon = loc.coordinate.longitude
        CLGeocoder().reverseGeocodeLocation(loc) { places, _ in
            Settings.locName = places?.first?.locality ?? ""
        }
        // Mehr als 25 km weiter: das Wetter am alten Ort passt nicht mehr
        if moved > 25_000, Settings.weatherSelection == "current" {
            Task { @MainActor in WeatherStore.shared.locationChanged() }
        }
    }

    func locationManager(_ m: CLLocationManager, didFailWithError error: Error) {}

    func locationManagerDidChangeAuthorization(_ m: CLLocationManager) {
        if m.authorizationStatus == .authorizedWhenInUse || m.authorizationStatus == .authorizedAlways { m.requestLocation() }
    }
}
