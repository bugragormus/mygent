import SwiftUI

public enum AppAppearance: String, CaseIterable, Identifiable, Sendable {
    case system
    case dark
    case light

    public var id: String { rawValue }

    public var colorScheme: ColorScheme? {
        switch self {
        case .system: return nil
        case .dark: return .dark
        case .light: return .light
        }
    }

    public var label: String {
        switch self {
        case .system: return AppStrings.t("System", tr: "Sistem")
        case .dark: return AppStrings.t("Dark", tr: "Koyu")
        case .light: return AppStrings.t("Light", tr: "Açık")
        }
    }
}

public extension Color {
    init(hex: UInt32, alpha: Double = 1.0) {
        self.init(
            .sRGB,
            red: Double((hex >> 16) & 0xFF) / 255.0,
            green: Double((hex >> 8) & 0xFF) / 255.0,
            blue: Double(hex & 0xFF) / 255.0,
            opacity: alpha
        )
    }
}

/// Graphite + Electric Violet semantic design tokens (MYGENT_PHASE4_DESIGN_GUIDE §2).
public struct ThemeTokens: Sendable {
    public let canvas: Color
    public let sidebar: Color
    public let surface: Color
    public let elevated: Color
    public let border: Color
    public let textPrimary: Color
    public let textSecondary: Color
    public let textMuted: Color
    public let accent: Color
    public let onAccent: Color
    public let success: Color
    public let warning: Color
    public let error: Color

    public static let dark = ThemeTokens(
        canvas: Color(hex: 0x101114),
        sidebar: Color(hex: 0x15161A),
        surface: Color(hex: 0x191B20),
        elevated: Color(hex: 0x242730),
        border: Color(hex: 0x30333C),
        textPrimary: Color(hex: 0xF1F2F5),
        textSecondary: Color(hex: 0xA9ADB8),
        textMuted: Color(hex: 0x858995),
        accent: Color(hex: 0x8B7CF6),
        onAccent: Color(hex: 0x101114),
        success: Color(hex: 0x65C998),
        warning: Color(hex: 0xE8B65D),
        error: Color(hex: 0xF08080)
    )

    public static let light = ThemeTokens(
        canvas: Color(hex: 0xF5F6F8),
        sidebar: Color(hex: 0xECEEF2),
        surface: Color(hex: 0xFFFFFF),
        elevated: Color(hex: 0xE8EAF0),
        border: Color(hex: 0xD4D7E0),
        textPrimary: Color(hex: 0x191B24),
        textSecondary: Color(hex: 0x505565),
        textMuted: Color(hex: 0x626879),
        accent: Color(hex: 0x5745C5),
        onAccent: Color(hex: 0xFFFFFF),
        success: Color(hex: 0x16734C),
        warning: Color(hex: 0x865500),
        error: Color(hex: 0xB42332)
    )

    public static func forScheme(_ scheme: ColorScheme) -> ThemeTokens {
        scheme == .dark ? .dark : .light
    }
}

public enum Spacing {
    public static let xs: CGFloat = 4
    public static let sm: CGFloat = 8
    public static let md: CGFloat = 12
    public static let lg: CGFloat = 16
    public static let xl: CGFloat = 20
    public static let xxl: CGFloat = 24
    public static let xxxl: CGFloat = 32
}

public enum Radii {
    public static let control: CGFloat = 6
    public static let panel: CGFloat = 8
    public static let preview: CGFloat = 10
}

public enum AppTypography {
    public static let workspaceTitle = Font.system(size: 24, weight: .semibold)
    public static let sectionTitle = Font.system(size: 17, weight: .semibold)
    public static let body = Font.system(size: 13, weight: .regular)
    public static let secondary = Font.system(size: 12, weight: .regular)
    public static let metadata = Font.system(size: 11, weight: .regular)
    public static let mono = Font.system(size: 11, weight: .regular, design: .monospaced)
    public static let monoBody = Font.system(size: 12, weight: .regular, design: .monospaced)
}

private struct ThemeKey: EnvironmentKey {
    static let defaultValue: ThemeTokens = .dark
}

public extension EnvironmentValues {
    var theme: ThemeTokens {
        get { self[ThemeKey.self] }
        set { self[ThemeKey.self] = newValue }
    }
}
