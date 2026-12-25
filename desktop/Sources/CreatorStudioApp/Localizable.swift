import Foundation

/// Lightweight TR/EN localization table for Phase 3 native infrastructure.
public enum AppStrings {
    public static var isTurkish: Bool {
        Locale.preferredLanguages.first?.lowercased().hasPrefix("tr") == true
    }

    public static func t(_ en: String, tr: String) -> String {
        isTurkish ? tr : en
    }
}
