import SwiftUI

public struct WorkspaceHeader<Trailing: View>: View {
    @Environment(\.theme) private var theme
    let title: String
    let subtitle: String?
    @ViewBuilder let trailing: () -> Trailing

    public init(
        _ title: String,
        subtitle: String? = nil,
        @ViewBuilder trailing: @escaping () -> Trailing = { EmptyView() }
    ) {
        self.title = title
        self.subtitle = subtitle
        self.trailing = trailing
    }

    public var body: some View {
        HStack(alignment: .center, spacing: Spacing.md) {
            VStack(alignment: .leading, spacing: 2) {
                Text(title)
                    .font(AppTypography.workspaceTitle)
                    .foregroundStyle(theme.textPrimary)
                if let subtitle, !subtitle.isEmpty {
                    Text(subtitle)
                        .font(AppTypography.secondary)
                        .foregroundStyle(theme.textSecondary)
                }
            }
            Spacer()
            trailing()
        }
        .padding(.horizontal, Spacing.xl)
        .padding(.vertical, Spacing.md)
        .background(theme.surface)
        .overlay(alignment: .bottom) {
            Rectangle().fill(theme.border).frame(height: 1)
        }
    }
}

public struct InspectorSection<Content: View>: View {
    @Environment(\.theme) private var theme
    let title: String
    @ViewBuilder let content: () -> Content

    public init(_ title: String, @ViewBuilder content: @escaping () -> Content) {
        self.title = title
        self.content = content
    }

    public var body: some View {
        VStack(alignment: .leading, spacing: Spacing.sm) {
            Text(title.uppercased())
                .font(.system(size: 10, weight: .semibold))
                .tracking(0.6)
                .foregroundStyle(theme.textMuted)
            content()
        }
        .padding(Spacing.md)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(theme.surface)
        .overlay(
            RoundedRectangle(cornerRadius: Radii.panel)
                .stroke(theme.border, lineWidth: 1)
        )
        .cornerRadius(Radii.panel)
    }
}

public enum BadgeTone {
    case neutral, accent, success, warning, error
}

public struct StatusBadge: View {
    @Environment(\.theme) private var theme
    let label: String
    let tone: BadgeTone

    public init(_ label: String, tone: BadgeTone = .neutral) {
        self.label = label
        self.tone = tone
    }

    private var color: Color {
        switch tone {
        case .neutral: return theme.textSecondary
        case .accent: return theme.accent
        case .success: return theme.success
        case .warning: return theme.warning
        case .error: return theme.error
        }
    }

    public var body: some View {
        Text(label)
            .font(.system(size: 10, weight: .semibold))
            .padding(.horizontal, 6)
            .padding(.vertical, 2)
            .foregroundStyle(color)
            .background(color.opacity(0.14))
            .overlay(
                RoundedRectangle(cornerRadius: 4)
                    .stroke(color.opacity(0.35), lineWidth: 0.75)
            )
            .cornerRadius(4)
            .accessibilityLabel(label)
    }
}

public struct StatTile: View {
    @Environment(\.theme) private var theme
    let label: String
    let value: String
    let symbol: String
    let tone: BadgeTone

    public init(_ label: String, value: String, symbol: String, tone: BadgeTone = .neutral) {
        self.label = label
        self.value = value
        self.symbol = symbol
        self.tone = tone
    }

    private var tint: Color {
        switch tone {
        case .neutral: return theme.textSecondary
        case .accent: return theme.accent
        case .success: return theme.success
        case .warning: return theme.warning
        case .error: return theme.error
        }
    }

    public var body: some View {
        VStack(alignment: .leading, spacing: Spacing.sm) {
            HStack(spacing: 6) {
                Image(systemName: symbol)
                    .font(.system(size: 12, weight: .medium))
                    .foregroundStyle(tint)
                Text(label)
                    .font(AppTypography.metadata)
                    .foregroundStyle(theme.textSecondary)
                Spacer()
            }
            Text(value)
                .font(.system(size: 18, weight: .semibold, design: .monospaced))
                .foregroundStyle(theme.textPrimary)
                .lineLimit(1)
        }
        .padding(Spacing.md)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(theme.surface)
        .overlay(
            RoundedRectangle(cornerRadius: Radii.panel)
                .stroke(theme.border, lineWidth: 1)
        )
        .cornerRadius(Radii.panel)
        .accessibilityElement(children: .combine)
    }
}

public struct EmptyStateCard: View {
    @Environment(\.theme) private var theme
    let icon: String
    let title: String
    let message: String
    let actionTitle: String?
    let action: (() -> Void)?

    public init(
        icon: String,
        title: String,
        message: String,
        actionTitle: String? = nil,
        action: (() -> Void)? = nil
    ) {
        self.icon = icon
        self.title = title
        self.message = message
        self.actionTitle = actionTitle
        self.action = action
    }

    public var body: some View {
        VStack(spacing: Spacing.md) {
            Image(systemName: icon)
                .font(.system(size: 28, weight: .light))
                .foregroundStyle(theme.textMuted)
            Text(title)
                .font(AppTypography.sectionTitle)
                .foregroundStyle(theme.textPrimary)
            Text(message)
                .font(AppTypography.secondary)
                .foregroundStyle(theme.textSecondary)
                .multilineTextAlignment(.center)
                .frame(maxWidth: 380)
            if let actionTitle, let action {
                Button(actionTitle, action: action)
                    .buttonStyle(.borderedProminent)
                    .tint(theme.accent)
            }
        }
        .padding(Spacing.xxxl)
        .frame(maxWidth: .infinity, maxHeight: .infinity)
    }
}

public struct ErrorBanner: View {
    @Environment(\.theme) private var theme
    let message: String
    let onDismiss: () -> Void

    public init(message: String, onDismiss: @escaping () -> Void) {
        self.message = message
        self.onDismiss = onDismiss
    }

    public var body: some View {
        HStack(spacing: Spacing.sm) {
            Image(systemName: "exclamationmark.triangle.fill")
                .foregroundStyle(theme.error)
            Text(message)
                .font(AppTypography.secondary)
                .foregroundStyle(theme.textPrimary)
                .lineLimit(2)
            Spacer()
            Button(AppStrings.t("Dismiss", tr: "Kapat"), action: onDismiss)
                .buttonStyle(.borderless)
                .foregroundStyle(theme.textSecondary)
        }
        .padding(.horizontal, Spacing.lg)
        .padding(.vertical, Spacing.sm)
        .background(theme.error.opacity(0.12))
        .overlay(alignment: .bottom) {
            Rectangle().fill(theme.error.opacity(0.35)).frame(height: 1)
        }
    }
}

public struct ResourceStatusBar: View {
    @Environment(\.theme) private var theme
    let isConnected: Bool
    let systemInfo: SystemInfo?
    let queuedCount: Int
    let runningCount: Int
    let statusMessage: String

    public init(
        isConnected: Bool,
        systemInfo: SystemInfo?,
        queuedCount: Int,
        runningCount: Int,
        statusMessage: String
    ) {
        self.isConnected = isConnected
        self.systemInfo = systemInfo
        self.queuedCount = queuedCount
        self.runningCount = runningCount
        self.statusMessage = statusMessage
    }

    public var body: some View {
        HStack(spacing: Spacing.md) {
            HStack(spacing: 6) {
                Circle()
                    .fill(isConnected ? theme.success : theme.textMuted)
                    .frame(width: 7, height: 7)
                Text(isConnected ? AppStrings.t("Loopback API", tr: "Yerel API") : AppStrings.t("Offline", tr: "Çevrimdışı"))
                    .font(AppTypography.metadata)
                    .foregroundStyle(theme.textSecondary)
            }
            Divider().frame(height: 12)
            if let owner = systemInfo?.activeResourceOwner, !owner.isEmpty {
                HStack(spacing: 5) {
                    ProgressView().controlSize(.mini)
                    Text(owner).font(AppTypography.mono).foregroundStyle(theme.accent)
                }
            } else if runningCount > 0 {
                HStack(spacing: 5) {
                    ProgressView().controlSize(.mini)
                    Text(AppStrings.t("Running: \(runningCount)", tr: "Çalışan: \(runningCount)"))
                        .font(AppTypography.mono)
                        .foregroundStyle(theme.accent)
                }
            } else if queuedCount > 0 {
                Text(AppStrings.t("Queued: \(queuedCount)", tr: "Kuyruk: \(queuedCount)"))
                    .font(AppTypography.mono)
                    .foregroundStyle(theme.warning)
            } else {
                Text(AppStrings.t("Idle", tr: "Boşta"))
                    .font(AppTypography.mono)
                    .foregroundStyle(theme.textMuted)
            }
            Spacer()
            if let info = systemInfo {
                Text(String(format: "Disk %.1f GB", info.freeDiskGB))
                    .font(AppTypography.mono)
                    .foregroundStyle(theme.textMuted)
                Text("Mem \(info.memoryFreePct.map { "\($0)%" } ?? "—")")
                    .font(AppTypography.mono)
                    .foregroundStyle(theme.textMuted)
            } else {
                Text(statusMessage)
                    .font(AppTypography.metadata)
                    .foregroundStyle(theme.textMuted)
                    .lineLimit(1)
            }
        }
        .padding(.horizontal, Spacing.md)
        .frame(height: 28)
        .background(theme.sidebar)
        .overlay(alignment: .top) {
            Rectangle().fill(theme.border).frame(height: 1)
        }
    }
}
