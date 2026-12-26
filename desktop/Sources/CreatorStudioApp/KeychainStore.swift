import Foundation

/// Non-blocking local session token store for the loopback API.
/// Stores the token in a `0600` owner-only file under Application Support so ad-hoc signed
/// rebuilds never deadlock the main thread on a macOS Keychain ACL prompt.
public enum KeychainStore {
    private static var tokenFileURL: URL {
        let home = ProcessInfo.processInfo.environment["MYGENT_HOME"]
            ?? "\(NSHomeDirectory())/Library/Application Support/MyGent"
        let dir = URL(fileURLWithPath: home, isDirectory: true)
        try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        return dir.appendingPathComponent(".session_token")
    }

    public static func saveToken(_ token: String) -> Bool {
        let trimmed = token.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty, let data = trimmed.data(using: .utf8) else { return false }
        let url = tokenFileURL
        do {
            try data.write(to: url, options: .atomic)
            try FileManager.default.setAttributes([.posixPermissions: 0o600], ofItemAtPath: url.path)
            return true
        } catch {
            return false
        }
    }

    public static func loadToken() -> String? {
        let url = tokenFileURL
        guard FileManager.default.fileExists(atPath: url.path),
              let data = try? Data(contentsOf: url),
              let value = String(data: data, encoding: .utf8)?.trimmingCharacters(in: .whitespacesAndNewlines),
              !value.isEmpty
        else { return nil }
        return value
    }

    public static func deleteToken() {
        try? FileManager.default.removeItem(at: tokenFileURL)
    }
}
