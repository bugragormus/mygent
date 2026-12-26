import SwiftUI

/// User-friendly first-launch runtime readiness wizard (Phase 8.1 / V1 UI polish).
/// Displays clean status cards instead of raw shell output; raw logs live inside Technical Details.
public struct FirstLaunchSetupView: View {
    @Environment(\.theme) private var theme
    @State private var parsed: [String: String] = [:]
    @State private var outputLines: [String] = []
    @State private var isRunning: Bool = false
    @State private var statusText: String = ""
    @State private var statusTone: BadgeTone = .neutral
    @State private var showTechnicalLog: Bool = false

    public init() {}

    public var body: some View {
        VStack(alignment: .leading, spacing: Spacing.md) {
            WorkspaceHeader(
                AppStrings.t("Runtime Setup", tr: "Kurulum"),
                subtitle: AppStrings.t(
                    "Isolated local AI environment under ~/Library/Application Support/MyGent/ (model caches are preserved)",
                    tr: "~/Library/Application Support/MyGent/ altında yalıtılmış yerel AI ortamı (model önbellekleri korunur)"
                )
            ) {
                if isRunning { ProgressView().controlSize(.small) }
            }

            ScrollView {
                VStack(alignment: .leading, spacing: Spacing.lg) {
                    if !statusText.isEmpty {
                        HStack(spacing: Spacing.sm) {
                            StatusBadge(statusText, tone: statusTone)
                            Spacer()
                        }
                    }

                    // Friendly status cards
                    LazyVGrid(columns: [GridItem(.adaptive(minimum: 190), spacing: Spacing.md)], spacing: Spacing.md) {
                        readinessTile(
                            title: AppStrings.t("Apple Silicon", tr: "Apple Silicon"),
                            value: parsed["ARCH"] == "arm64" ? "arm64 OK" : (parsed["ARCH"] ?? "—"),
                            ok: parsed["ARCH"] == "arm64",
                            symbol: "cpu"
                        )
                        readinessTile(
                            title: AppStrings.t("Unified Memory", tr: "Birleşik Bellek"),
                            value: parsed["RAM_GB"].map { "\($0) GB" } ?? "—",
                            ok: (Int(parsed["RAM_GB"] ?? "0") ?? 0) >= 16,
                            symbol: "memorychip"
                        )
                        readinessTile(
                            title: AppStrings.t("Free Disk", tr: "Boş Disk"),
                            value: parsed["FREE_GIB"].map { "\($0) GiB" } ?? "—",
                            ok: (Int(parsed["FREE_GIB"] ?? "0") ?? 0) >= 30,
                            symbol: "internaldrive"
                        )
                        readinessTile(
                            title: AppStrings.t("Managed uv & Python", tr: "Yönetilen uv & Python"),
                            value: flagLabel(parsed["UV_MANAGED"] == "YES" && parsed["PYTHON_MANAGED"] == "YES"),
                            ok: parsed["UV_MANAGED"] == "YES" && parsed["PYTHON_MANAGED"] == "YES",
                            symbol: "shippingbox"
                        )
                        readinessTile(
                            title: AppStrings.t("Local Backend", tr: "Yerel Backend"),
                            value: flagLabel(parsed["VENV_PRESENT"] == "YES"),
                            ok: parsed["VENV_PRESENT"] == "YES",
                            symbol: "server.rack"
                        )
                        readinessTile(
                            title: AppStrings.t("Image & LLM Tools", tr: "Görsel & LLM Araçları"),
                            value: flagLabel(parsed["MFLUX_PRESENT"] == "YES" && parsed["MLX_LM_PRESENT"] == "YES" && parsed["MLX_VLM_PRESENT"] == "YES"),
                            ok: parsed["MFLUX_PRESENT"] == "YES" && parsed["MLX_LM_PRESENT"] == "YES" && parsed["MLX_VLM_PRESENT"] == "YES",
                            symbol: "sparkles"
                        )
                        readinessTile(
                            title: AppStrings.t("Audio Engine", tr: "Ses Motoru"),
                            value: flagLabel(parsed["AUDIO_ENV_PRESENT"] == "YES"),
                            ok: parsed["AUDIO_ENV_PRESENT"] == "YES",
                            symbol: "waveform"
                        )
                        readinessTile(
                            title: AppStrings.t("LGPL FFmpeg", tr: "LGPL FFmpeg"),
                            value: flagLabel(parsed["FFMPEG_MANAGED"] == "YES"),
                            ok: parsed["FFMPEG_MANAGED"] == "YES",
                            symbol: "film"
                        )
                    }

                    HStack(spacing: Spacing.sm) {
                        Button(AppStrings.t("Check System", tr: "Sistemi Kontrol Et")) { runBootstrapper("--check") }
                            .buttonStyle(.borderedProminent).tint(theme.accent).disabled(isRunning)
                        Button(AppStrings.t("Install / Sync Runtimes", tr: "Çalışma Zamanlarını Kur")) { runBootstrapper("--install") }
                            .buttonStyle(.bordered).disabled(isRunning)
                        Button(AppStrings.t("Repair", tr: "Onar")) { runBootstrapper("--repair") }
                            .buttonStyle(.bordered).disabled(isRunning)
                        Spacer()
                        Button(AppStrings.t("Uninstall Runtime", tr: "Kaldır"), role: .destructive) { runBootstrapper("--uninstall") }
                            .disabled(isRunning)
                    }

                    DisclosureGroup(
                        AppStrings.t("Technical Details", tr: "Teknik Detaylar"),
                        isExpanded: $showTechnicalLog
                    ) {
                        VStack(alignment: .leading, spacing: 4) {
                            if outputLines.isEmpty {
                                Text(AppStrings.t("No diagnostic output yet.", tr: "Henüz tanılama çıktısı yok."))
                                    .font(AppTypography.metadata)
                                    .foregroundStyle(theme.textMuted)
                            } else {
                                ForEach(Array(outputLines.enumerated()), id: \.offset) { _, line in
                                    Text(line)
                                        .font(AppTypography.mono)
                                        .foregroundStyle(theme.textSecondary)
                                        .frame(maxWidth: .infinity, alignment: .leading)
                                }
                            }
                        }
                        .padding(Spacing.md)
                        .background(theme.surface)
                        .overlay(RoundedRectangle(cornerRadius: Radii.panel).stroke(theme.border, lineWidth: 1))
                        .cornerRadius(Radii.panel)
                        .padding(.top, Spacing.xs)
                    }
                    .font(AppTypography.secondary.weight(.semibold))
                }
                .padding(Spacing.xl)
            }
        }
        .background(theme.canvas)
        .onAppear { runBootstrapper("--check") }
    }

    private func flagLabel(_ ok: Bool) -> String {
        if parsed.isEmpty { return "—" }
        return ok ? AppStrings.t("Ready", tr: "Hazır") : AppStrings.t("Missing", tr: "Eksik")
    }

    private func readinessTile(title: String, value: String, ok: Bool, symbol: String) -> some View {
        let tone: BadgeTone = parsed.isEmpty ? .neutral : (ok ? .success : .warning)
        return StatTile(title, value: value, symbol: symbol, tone: tone)
    }

    private func runBootstrapper(_ flag: String) {
        guard let scriptURL = Bundle.main.resourceURL?.appendingPathComponent("bootstrap_mygent.sh"),
              FileManager.default.isExecutableFile(atPath: scriptURL.path) else {
            statusText = AppStrings.t("DEVELOPER MODE · PACKAGED SCRIPT NOT FOUND", tr: "GELİŞTİRİCİ MODU · PAKET BETİĞİ BULUNAMADI")
            statusTone = .warning
            return
        }
        isRunning = true
        outputLines = []
        statusText = AppStrings.t("CHECKING…", tr: "KONTROL EDİLİYOR…")
        statusTone = .accent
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
            var kv: [String: String] = [:]
            for line in lines {
                if let eq = line.firstIndex(of: "=") {
                    let k = String(line[..<eq]).trimmingCharacters(in: .whitespaces)
                    let v = String(line[line.index(after: eq)...]).trimmingCharacters(in: .whitespaces)
                    kv[k] = v
                }
            }
            let exitCode = proc.terminationStatus
            await MainActor.run {
                outputLines = lines
                if !kv.isEmpty { parsed = kv }
                if exitCode == 0 {
                    statusText = AppStrings.t("ALL CHECKS PASSED", tr: "TAMAMLANDI")
                    statusTone = .success
                } else {
                    statusText = AppStrings.t("ACTION REQUIRED (CODE \(exitCode))", tr: "HATA / MÜDAHALE GEREKİYOR (\(exitCode))")
                    statusTone = .error
                }
                isRunning = false
            }
        }
    }
}
