import CryptoKit
import Foundation
import Security

/// Der Schluessel der gekoppelten Uhr liegt im iOS-Schluesselbund (auch bei gesperrtem Handy lesbar,
/// damit der Abgleich im Hintergrund klappt).
enum KeyStore {
    private static let service = Bundle.main.bundleIdentifier! + ".key"
    private static let apiService = Bundle.main.bundleIdentifier! + ".weatherapi"

    static func save(_ key: Data) {
        delete()
        let query: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecValueData as String: key,
            kSecAttrAccessible as String: kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly,
        ]
        SecItemAdd(query as CFDictionary, nil)
    }

    static func load() -> Data? {
        let query: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecReturnData as String: true,
            kSecMatchLimit as String: kSecMatchLimitOne,
        ]
        var out: CFTypeRef?
        guard SecItemCopyMatching(query as CFDictionary, &out) == errSecSuccess else { return nil }
        return out as? Data
    }

    static func delete() {
        SecItemDelete([kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: service] as CFDictionary)
    }

    // MARK: Wetter-API-Schluessel (vom Nutzer eingegeben, ersetzt den eingebauten)

    static func saveAPIKey(_ key: String) {
        SecItemDelete([kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: apiService] as CFDictionary)
        guard !key.isEmpty else { return }
        let query: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: apiService,
            kSecValueData as String: Data(key.utf8),
            kSecAttrAccessible as String: kSecAttrAccessibleAfterFirstUnlock,
        ]
        SecItemAdd(query as CFDictionary, nil)
    }

    static func loadAPIKey() -> String? {
        let query: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: apiService,
            kSecReturnData as String: true,
            kSecMatchLimit as String: kSecMatchLimitOne,
        ]
        var out: CFTypeRef?
        guard SecItemCopyMatching(query as CFDictionary, &out) == errSecSuccess, let d = out as? Data else { return nil }
        return String(data: d, encoding: .utf8)
    }

    /// Beweis an die Uhr: HMAC-SHA256(Schluessel, Zufallszahl der Uhr + Nachricht), hexadezimal (64 Zeichen).
    static func proof(key: Data, nonce: String, body: Data) -> String {
        HMAC<SHA256>.authenticationCode(for: Data(nonce.utf8) + body, using: SymmetricKey(data: key))
            .map { String(format: "%02x", $0) }.joined()
    }
}

extension Data {
    init?(hex: String) {
        guard hex.count % 2 == 0 else { return nil }
        var data = Data(capacity: hex.count / 2)
        var index = hex.startIndex
        while index < hex.endIndex {
            let next = hex.index(index, offsetBy: 2)
            guard let byte = UInt8(hex[index..<next], radix: 16) else { return nil }
            data.append(byte)
            index = next
        }
        self = data
    }
}

/// Der Wetter-Schluessel: erst der in der App eingegebene (Schluesselbund), sonst der beim Bauen eingetragene.
enum APIKey {
    static var custom: String? { KeyStore.loadAPIKey() }
    static var current: String { custom ?? Secrets.weatherKey }
    static var isCustom: Bool { custom != nil }
    /// Nur die letzten vier Zeichen, damit der Schluessel nicht auf dem Bildschirm steht.
    static var masked: String {
        let k = current
        return k.isEmpty ? "kein Schlüssel" : "••••" + k.suffix(4)
    }
}
