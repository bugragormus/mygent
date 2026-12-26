import SwiftUI

/// Native macOS Enhancement Studio powered by local SeedVR2 3B (`mflux-upscale-seedvr2`).
public struct EnhancementStudioView: View {
    @Environment(\.theme) private var theme
    @ObservedObject var vm: StudioViewModel

    @State private var targetResolution: Int = 1024
    @State private var softness: Double = 0.0
    @State private var quantize: Int = 4
    @State private var lowRAM: Bool = true
    @State private var seed: Int = 42
    @State private var isUpscaling: Bool = false
    @State private var statusMessage: String?
    @State private var errorMessage: String?
    @State private var lastEnhancedAssetID: String?
    @State private var splitRatio: Double = 0.5

    private let presets = [1024, 1536, 2048, 2160]

    public init(vm: StudioViewModel) {
        self.vm = vm
    }

    private var imageAssets: [AssetRecord] {
        vm.assets.filter { a in
            let p = a.relativePath.lowercased()
            return !p.hasSuffix(".wav") && !p.hasSuffix(".mp3") && !p.hasSuffix(".mp4")
        }
    }

    private var selectedAsset: AssetRecord? {
        imageAssets.first(where: { $0.id == vm.selectedAssetID }) ?? imageAssets.first
    }

    public var body: some View {
        VStack(spacing: 0) {
            WorkspaceHeader(
                AppStrings.t("Enhancement Studio", tr: "İyileştirme Stüdyosu"),
                subtitle: AppStrings.t("Local SeedVR2 3B super-resolution preserving parent provenance", tr: "Kaynak izini koruyan yerel SeedVR2 3B süper çözünürlük")
            ) {
                if isUpscaling {
                    ProgressView().controlSize(.small)
                }
            }

            HSplitView {
                // Left: Source Asset Picker (images only)
                List(imageAssets, selection: $vm.selectedAssetID) { asset in
                    HStack(spacing: Spacing.sm) {
                        if let img = vm.thumbnails[asset.id] {
                            Image(nsImage: img).resizable().scaledToFill().frame(width: 40, height: 40).clipped().cornerRadius(4)
                        } else {
                            RoundedRectangle(cornerRadius: 4).fill(theme.elevated).frame(width: 40, height: 40)
                                .task(id: asset.id) { await vm.loadThumbnail(for: asset.id) }
                        }
                        VStack(alignment: .leading, spacing: 2) {
                            Text(asset.prompt).font(AppTypography.secondary).lineLimit(1)
                            Text("\(asset.width)×\(asset.height) · \(asset.modelID)")
                                .font(AppTypography.mono).foregroundStyle(theme.textMuted).lineLimit(1)
                        }
                    }
                    .tag(asset.id)
                }
                .frame(minWidth: 230, maxWidth: 300)

                // Center: Preview / Side-by-Side Comparison
                ZStack {
                    theme.canvas
                    if let src = selectedAsset {
                        VStack(spacing: Spacing.md) {
                            HStack(spacing: Spacing.md) {
                                previewCard(title: AppStrings.t("Original", tr: "Orijinal"), asset: src)
                                if let enhID = lastEnhancedAssetID, let enh = vm.assets.first(where: { $0.id == enhID }) {
                                    previewCard(title: AppStrings.t("Enhanced", tr: "İyileştirilmiş"), asset: enh)
                                } else {
                                    VStack(spacing: Spacing.sm) {
                                        Image(systemName: "arrow.up.left.and.arrow.down.right")
                                            .font(.title2).foregroundStyle(theme.textMuted)
                                        Text(AppStrings.t("Enhanced output will appear here", tr: "İyileştirilmiş çıktı burada görünür"))
                                            .font(AppTypography.secondary).foregroundStyle(theme.textSecondary)
                                    }
                                    .frame(maxWidth: .infinity, minHeight: 280, maxHeight: 420)
                                    .background(theme.surface)
                                    .overlay(RoundedRectangle(cornerRadius: Radii.panel).stroke(theme.border, lineWidth: 1))
                                    .cornerRadius(Radii.panel)
                                }
                            }
                            .frame(maxHeight: 460)
                            .padding(Spacing.lg)
                            if let msg = statusMessage {
                                Text(msg).font(AppTypography.mono).foregroundStyle(theme.success)
                            }
                            if let err = errorMessage {
                                Text(err).font(AppTypography.secondary).foregroundStyle(theme.error)
                            }
                        }
                    } else {
                        EmptyStateCard(
                            icon: "wand.and.stars",
                            title: AppStrings.t("No Source Asset", tr: "Kaynak Görsel Yok"),
                            message: AppStrings.t("Generate or import an image first to enhance with SeedVR2 3B.", tr: "SeedVR2 3B ile iyileştirmek için önce bir görsel üretin.")
                        )
                    }
                }
                .frame(minWidth: 420)

                // Right: Enhancement Inspector
                ScrollView {
                    VStack(alignment: .leading, spacing: Spacing.md) {
                        InspectorSection(AppStrings.t("Target Resolution", tr: "Hedef Çözünürlük")) {
                            Picker("", selection: $targetResolution) {
                                ForEach(presets, id: \.self) { p in
                                    Text("\(p) px").tag(p)
                                }
                            }
                            .pickerStyle(.segmented)
                            Text(AppStrings.t("Bounded to safe 256–2160 px shortest side.", tr: "Güvenli 256–2160 px aralığı ile sınırlıdır."))
                                .font(AppTypography.metadata).foregroundStyle(theme.textMuted)
                        }

                        InspectorSection(AppStrings.t("SeedVR2 Parameters", tr: "SeedVR2 Parametreleri")) {
                            VStack(alignment: .leading, spacing: 4) {
                                Text("Softness: \(String(format: "%.2f", softness))").font(AppTypography.mono)
                                Slider(value: $softness, in: 0...1, step: 0.05)
                            }
                            Picker(AppStrings.t("Quantization", tr: "Kuantizasyon"), selection: $quantize) {
                                Text("4-bit (Recommended)").tag(4)
                                Text("8-bit").tag(8)
                            }
                            Toggle(AppStrings.t("Low-RAM Mode", tr: "Düşük Bellek Modu"), isOn: $lowRAM)
                            Stepper("Seed: \(seed)", value: $seed, in: 0...999999)
                        }

                        Button {
                            guard let src = selectedAsset else { return }
                            Task { await runUpscale(assetID: src.id) }
                        } label: {
                            HStack {
                                if isUpscaling { ProgressView().controlSize(.small) }
                                Text(isUpscaling ? AppStrings.t("Enhancing…", tr: "İyileştiriliyor…") : AppStrings.t("Enhance with SeedVR2 3B", tr: "SeedVR2 3B ile İyileştir"))
                            }
                            .frame(maxWidth: .infinity)
                        }
                        .buttonStyle(.borderedProminent)
                        .tint(theme.accent)
                        .disabled(selectedAsset == nil || isUpscaling || !vm.isConnected)
                    }
                    .padding(Spacing.md)
                }
                .frame(minWidth: 250, idealWidth: 290, maxWidth: 330)
                .background(theme.sidebar)
            }
        }
        .background(theme.canvas)
    }

    private func previewCard(title: String, asset: AssetRecord) -> some View {
        VStack(alignment: .leading, spacing: Spacing.sm) {
            HStack {
                Text(title).font(AppTypography.secondary.weight(.semibold))
                Spacer()
                Text("\(asset.width)×\(asset.height)").font(AppTypography.mono).foregroundStyle(theme.textMuted)
            }
            if let img = vm.thumbnails[asset.id] {
                Image(nsImage: img)
                    .resizable()
                    .scaledToFit()
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
                    .background(Color.black.opacity(0.2))
                    .cornerRadius(Radii.panel)
            } else {
                ProgressView()
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
                    .task(id: asset.id) { await vm.loadThumbnail(for: asset.id) }
            }
            Text("Model: \(asset.modelID) · Rev: \(asset.modelRevision.prefix(10))")
                .font(AppTypography.mono).foregroundStyle(theme.textMuted)
        }
        .padding(Spacing.sm)
        .background(theme.surface)
        .overlay(RoundedRectangle(cornerRadius: Radii.panel).stroke(theme.border, lineWidth: 1))
        .cornerRadius(Radii.panel)
    }

    private func runUpscale(assetID: String) async {
        isUpscaling = true
        statusMessage = nil
        errorMessage = nil
        defer { isUpscaling = false }
        do {
            let enhanced = try await vm.upscaleAsset(
                assetID: assetID,
                resolution: targetResolution,
                softness: softness,
                seed: seed,
                quantize: quantize,
                lowRAM: lowRAM
            )
            lastEnhancedAssetID = enhanced.id
            statusMessage = "Created \(enhanced.width)×\(enhanced.height) asset \(enhanced.id.prefix(8))"
        } catch {
            errorMessage = error.localizedDescription
        }
    }
}
