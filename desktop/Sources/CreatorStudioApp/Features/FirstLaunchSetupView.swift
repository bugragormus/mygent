import SwiftUI

/// Native first-launch setup wizard for Option B (Guided Bootstrapper — Phase 8.1).
/// Runs bundled `bootstrap_mygent.sh --check` / `--repair` / `--uninstall` without requiring repo access.
public struct FirstLaunchSetupView: View {
    @Environment(\.theme) private var theme
    @State private var outputLines: [String] = []
    @State private var isRunning: Bool = false
    @State private var statusText: String = ""

    public init() {}

    public var body: some View {
        VStack(alignment: .leading, spacing: Spacing.md) {
            WorkspaceHeader(
                AppStrings.t("First-Launch Runtime Setup", tr: "İlk Kurulum ve Çalışma Zamanı"),
                subtitle: AppStrings.t("Guided bootstrapper under ~/Library/Application Support/MyGent/ (preserves model caches)", tr: "~/Library/Application Support/MyGent/ altında yalıtılmış kurulum (model önbelleğini korur)")
            ) {
                if isRunning { ProgressView().controlSize(.small) }
            }

            HStack(spacing: Spacing.sm) {
                Button(AppStrings.t("Check System", tr: "Sistemi Kontrol Et")) { runBootstrapper("--check") }
                    .buttonStyle(.borderedProminent).tint(theme.accent).disabled(isRunning)
                Button(AppStrings.t("Prepare Backend", tr: "Backend'i Hazırla")) { runBootstrapper("--install") }
                    .buttonStyle(.bordered).disabled(isRunning)
                Button(AppStrings.t("Repair", tr: "Onar")) { runBootstrapper("--repair") }
                    .buttonStyle(.bordered).disabled(isRunning)
                Spacer()
                Button(AppStrings.t("Safe Uninstall Runtime", tr: "Güvenli Kaldır"), role: .destructive) { runBootstrapper("--uninstall") }
                    .disabled(isRunning)
            }
            .padding(.horizontal, Spacing.lg)

            if !statusText.isEmpty {
                Text(statusText).font(AppTypography.secondary).foregroundStyle(theme.textSecondary)
                    .padding(.horizontal, Spacing.lg)
            }

            ScrollView {
                VStack(alignment: .leading, spacing: 4) {
                    ForEach(Array(outputLines.enumerated()), id: \.offset) { _, line in
                        Text(line).font(AppTypography.mono).foregroundStyle(theme.textPrimary)
                            .frame(maxWidth: .infinity, alignment: .leading)
                    }
                }
                .padding(Spacing.md)
            }
            .background(theme.surface)
            .overlay(RoundedRectangle(cornerRadius: Radii.panel).stroke(theme.border, lineWidth: 1))
            .cornerRadius(Radii.panel)
            .padding(.horizontal, Spacing.lg)
            .padding(.bottom, Spacing.lg)
        }
        .background(theme.canvas)
        .onAppear { runBootstrapper("--check") }
    }

    private func runBootstrapper(_ flag: String) {
        guard let scriptURL = Bundle.main.resourceURL?.appendingPathComponent("bootstrap_mygent.sh"),
              FileManager.default.isExecutableFile(atPath: scriptURL.path) else {
            statusText = AppStrings.t("Bundled bootstrap_mygent.sh not found (running outside packaged app).", tr: "Paket içi bootstrap_mygent.sh bulunamadı (geliştirici modunda çalışıyor).")
            return
        }
        isRunning = true
        outputLines = []
        statusText = "Running \(flag)..."
        Task.detached {
            let proc = Process()
            proc.executableURL = scriptURL
            proc.arguments = [flag]
            let pipe = Pipe()
            proc.standardOutput = pipe
            proc.standardError = pipe
            try? proc.run()
            proc.waitUntilExit()
            let data = pipe.fileHandleForReading.readDataToEndOfFile()
            let text = String(data: data, encoding: .utf8) ?? ""
            let lines = text.split(separator: "\n").map(String.init)
            await MainActor.run {
                outputLines = lines
                statusText = proc.terminationStatus == 0 ? "Completed (\(flag))" : "Exited with status \(proc.terminationStatus)"
                isRunning = false
            }
        }
    }
}
