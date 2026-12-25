import Foundation

public enum AppLanguage: String, CaseIterable, Identifiable, Sendable {
    case system
    case en
    case tr

    public var id: String { rawValue }

    public var label: String {
        switch self {
        case .system: return "System"
        case .en: return "English"
        case .tr: return "Türkçe"
        }
    }
}

/// Lightweight TR/EN localization table supporting system locale or persisted override.
public enum AppStrings {
    nonisolated(unsafe) public static var overrideLanguage: AppLanguage = .system

    public static var isTurkish: Bool {
        switch overrideLanguage {
        case .en: return false
        case .tr: return true
        case .system:
            return Locale.preferredLanguages.first?.lowercased().hasPrefix("tr") == true
        }
    }

    public static func t(_ en: String, tr: String) -> String {
        isTurkish ? tr : en
    }
}
