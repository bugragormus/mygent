import SwiftUI

/// Minimal native macOS workspace for Phase 6.7B:
/// - Priority C: Dataset Studio (versioned datasets, splits, duplicate detection, real Qwen2.5-VL captioning)
/// - Priority B: LoRA Registry (safetensors-only local adapters, SHA-256, dependency-safe deletion)
/// - Priority D: Training Studio (validated config & explicit owner authorization notice; zero fake metrics)
public struct DatasetTrainingStudioView: View {
    @Environment(\.theme) private var theme
    @ObservedObject var vm: StudioViewModel

    enum Tab: String, CaseIterable, Identifiable {
        case datasets
        case loras
        case training
        var id: String { rawValue }
        var label: String {
            switch self {
            case .datasets: return AppStrings.t("Datasets", tr: "Veri Setleri")
            case .loras: return AppStrings.t("LoRA Registry", tr: "LoRA Kayıtları")
            case .training: return AppStrings.t("Training", tr: "Eğitim")
            }
        }
    }

    @State private var tab: Tab = .datasets
    @State private var datasets: [DatasetRecord] = []
    @State private var selectedDatasetID: String?
    @State private var items: [DatasetItemRecord] = []
    @State private var loras: [LoraAdapterRecord] = []
    @State private var readiness: TrainingReadinessResponse?
    @State private var newDatasetName: String = ""
    @State private var newDatasetTrigger: String = ""
    @State private var rightsConfirmed: Bool = false
    @State private var isWorking: Bool = false
    @State private var statusMsg: String?
    @State private var errMsg: String?

    public init(vm: StudioViewModel) {
        self.vm = vm
    }

    public var body: some View {
        VStack(spacing: 0) {
            WorkspaceHeader(
                AppStrings.t("Dataset & LoRA Studio", tr: "Veri Seti & LoRA Stüdyosu"),
                subtitle: AppStrings.t("Local safetensors adapters, versioned character datasets & Qwen2.5-VL captioning", tr: "Yerel safetensors adaptörleri, sürümlü karakter veri setleri ve Qwen2.5-VL etiketleme")
            ) {
                Picker("", selection: $tab) {
                    ForEach(Tab.allCases) { t in Text(t.label).tag(t) }
                }
                .pickerStyle(.segmented)
                .frame(width: 280)
                if isWorking { ProgressView().controlSize(.small) }
            }

            if let errMsg {
                ErrorBanner(message: errMsg) { self.errMsg = nil }
            }
            if let statusMsg {
                HStack {
                    Image(systemName: "info.circle").foregroundStyle(theme.accent)
                    Text(statusMsg).font(AppTypography.secondary).foregroundStyle(theme.textSecondary)
                    Spacer()
                }
                .padding(.horizontal, Spacing.lg)
                .padding(.vertical, Spacing.xs)
                .background(theme.elevated)
            }

            switch tab {
            case .datasets: datasetsPane
            case .loras: lorasPane
            case .training: trainingPane
            }
        }
        .background(theme.canvas)
        .task { await reloadAll() }
    }

    private var datasetsPane: some View {
        HSplitView {
            VStack(alignment: .leading, spacing: Spacing.sm) {
                VStack(alignment: .leading, spacing: 6) {
                    TextField(AppStrings.t("Dataset name", tr: "Veri seti adı"), text: $newDatasetName)
                        .textFieldStyle(.roundedBorder)
                    TextField(AppStrings.t("Trigger token (e.g. mygent_mila)", tr: "Tetikleyici token"), text: $newDatasetTrigger)
                        .textFieldStyle(.roundedBorder)
                    Toggle(AppStrings.t("Synthetic / authorized rights confirmed", tr: "Sentetik / yetkili haklar onaylandı"), isOn: $rightsConfirmed)
                        .font(AppTypography.metadata)
                    Button(AppStrings.t("Create Dataset", tr: "Veri Seti Oluştur")) {
                        Task { await createDataset() }
                    }
                    .buttonStyle(.borderedProminent)
                    .tint(theme.accent)
                    .disabled(newDatasetName.trimmingCharacters(in: .whitespaces).isEmpty || isWorking)
                }
                .padding(Spacing.sm)
                Divider()
                List(datasets, selection: $selectedDatasetID) { ds in
                    VStack(alignment: .leading, spacing: 2) {
                        HStack {
                            Text(ds.name).font(AppTypography.body).lineLimit(1)
                            Spacer()
                            Text("v\(ds.version)").font(AppTypography.mono).foregroundStyle(theme.textMuted)
                        }
                        Text("\(ds.itemCount) items · \(ds.triggerToken)")
                            .font(AppTypography.metadata).foregroundStyle(theme.textSecondary)
                    }
                    .tag(ds.id)
                }
                .onChange(of: selectedDatasetID) { _, id in
                    Task { await loadItems(id) }
                }
            }
            .frame(minWidth: 260, maxWidth: 320)

            VStack(alignment: .leading, spacing: Spacing.sm) {
                if let ds = datasets.first(where: { $0.id == selectedDatasetID }) {
                    HStack {
                        VStack(alignment: .leading) {
                            Text(ds.name).font(AppTypography.sectionTitle)
                            Text("Trigger: \(ds.triggerToken) · Rights: \(ds.rightsConfirmed ? "Confirmed" : "Unconfirmed")")
                                .font(AppTypography.secondary).foregroundStyle(theme.textSecondary)
                        }
                        Spacer()
                    }
                    .padding(Spacing.md)
                    if items.isEmpty {
                        ContentUnavailableView(
                            AppStrings.t("No dataset items", tr: "Veri seti öğesi yok"),
                            systemImage: "photo.stack",
                            description: Text(AppStrings.t("Add local synthetic or authorized images via backend API.", tr: "Backend API üzerinden yerel sentetik veya yetkili görseller ekleyin."))
                        )
                    } else {
                        List(items) { item in
                            HStack(alignment: .top, spacing: Spacing.sm) {
                                VStack(alignment: .leading, spacing: 4) {
                                    HStack {
                                        Text(item.split.uppercased())
                                            .font(AppTypography.mono)
                                            .padding(.horizontal, 6).padding(.vertical, 2)
                                            .background(theme.elevated)
                                            .cornerRadius(4)
                                        Text("\(item.width)×\(item.height)").font(AppTypography.mono).foregroundStyle(theme.textMuted)
                                        Text(String(item.sha256.prefix(10))).font(AppTypography.mono).foregroundStyle(theme.textMuted)
                                    }
                                    Text(item.caption.isEmpty ? AppStrings.t("(no caption)", tr: "(etiket yok)") : item.caption)
                                        .font(AppTypography.secondary)
                                        .foregroundStyle(item.caption.isEmpty ? theme.textMuted : theme.textPrimary)
                                }
                                Spacer()
                                Button(AppStrings.t("Caption (VL)", tr: "Etiketle (VL)")) {
                                    Task { await captionItem(datasetID: ds.id, itemID: item.id) }
                                }
                                .disabled(isWorking)
                            }
                            .padding(.vertical, 4)
                        }
                    }
                } else {
                    ContentUnavailableView(
                        AppStrings.t("Select a dataset", tr: "Bir veri seti seçin"),
                        systemImage: "folder.badge.person.crop"
                    )
                }
            }
            .frame(maxWidth: .infinity, maxHeight: .infinity)
        }
    }

    private var lorasPane: some View {
        VStack(alignment: .leading, spacing: Spacing.sm) {
            if loras.isEmpty {
                ContentUnavailableView(
                    AppStrings.t("No local LoRA adapters", tr: "Yerel LoRA adaptörü yok"),
                    systemImage: "puzzlepiece.extension",
                    description: Text(AppStrings.t("Register verified .safetensors adapters locally. External downloads are disabled.", tr: "Doğrulanmış .safetensors adaptörlerini yerel olarak kaydedin. Harici indirme kapalıdır."))
                )
            } else {
                List(loras) { lora in
                    HStack {
                        VStack(alignment: .leading, spacing: 3) {
                            HStack(spacing: 8) {
                                Text(lora.name).font(AppTypography.body)
                                Text("v\(lora.version)").font(AppTypography.mono).foregroundStyle(theme.textMuted)
                                StatusBadge(
                                    lora.commercialAllowed ? "COMMERCIAL" : "RESEARCH-ONLY",
                                    tone: lora.commercialAllowed ? .success : .warning
                                )
                            }
                            Text("\(lora.baseModelID) (\(lora.baseArchitecture)) · strength \(String(format: "%.2f", lora.recommendedStrength)) · \(String(lora.sha256.prefix(12)))")
                                .font(AppTypography.mono).foregroundStyle(theme.textMuted)
                        }
                        Spacer()
                        Button(role: .destructive) {
                            Task { await deleteLora(lora.id) }
                        } label: {
                            Image(systemName: "trash")
                        }
                        .disabled(isWorking)
                    }
                }
            }
        }
        .padding(Spacing.md)
    }

    private var trainingPane: some View {
        VStack(alignment: .leading, spacing: Spacing.md) {
            VStack(alignment: .leading, spacing: Spacing.xs) {
                Text(AppStrings.t("Authorized Local LoRA Training (mflux-train)", tr: "Yetkili Yerel LoRA Eğitimi (mflux-train)"))
                    .font(AppTypography.sectionTitle)
                Text(AppStrings.t("Target runtime: z-image-turbo-q4 · 512px · rank 4 · batch 1 · --low-ram --mlx-cache-limit-gb 8 --vae-tiling.", tr: "Hedef çalışma zamanı: z-image-turbo-q4 · 512px · rank 4 · batch 1 · --low-ram --mlx-cache-limit-gb 8 --vae-tiling."))
                    .font(AppTypography.secondary).foregroundStyle(theme.textSecondary)
                Text(AppStrings.t("Pause/resume is not advertised as supported until verified. Longer training runs require explicit owner approval.", tr: "Duraklatma/devam etme doğrulanana kadar destekleniyor olarak gösterilmez. Uzun eğitim çalıştırmaları açık sahip onayı gerektirir."))
                    .font(AppTypography.metadata).foregroundStyle(theme.warning)
            }
            .padding(Spacing.md)
            .background(theme.surface)
            .overlay(RoundedRectangle(cornerRadius: Radii.panel).stroke(theme.border, lineWidth: 1))
            .cornerRadius(Radii.panel)

            if let r = readiness {
                VStack(alignment: .leading, spacing: Spacing.xs) {
                    HStack {
                        Text(AppStrings.t("Live Training Readiness", tr: "Canlı Eğitim Hazırlık Durumu")).font(AppTypography.body.weight(.semibold))
                        Spacer()
                        StatusBadge(r.readyZimageTurbo ? "READY" : "BLOCKED", tone: r.readyZimageTurbo ? .success : .warning)
                    }
                    Text("mflux-train: \(r.mfluxTrainAvailable ? "OK" : "MISSING") · Free disk: \(String(format: "%.2f", r.diskFreeGib)) GiB / min \(String(format: "%.0f", r.minDiskReserveGib)) GiB · Assistant LoRA cached: \(r.zimageAssistantAdapterCached ? "YES" : "NO")")
                        .font(AppTypography.mono).foregroundStyle(theme.textSecondary)
                    ForEach(r.blockers, id: \.self) { b in
                        HStack(alignment: .top, spacing: 6) {
                            Image(systemName: "exclamationmark.triangle.fill").foregroundStyle(theme.warning)
                            Text(b).font(AppTypography.metadata).foregroundStyle(theme.textPrimary)
                        }
                    }
                }
                .padding(Spacing.md)
                .background(theme.surface)
                .overlay(RoundedRectangle(cornerRadius: Radii.panel).stroke(theme.border, lineWidth: 1))
                .cornerRadius(Radii.panel)
            }

            Text(AppStrings.t("See docs/phase6/LORA_TRAINING_RETRY_PLAN.md and docs/phase6/PHASE67C1_ACCEPTANCE_REPORT.md for root-cause analysis and approval options.", tr: "Kök neden analizi ve onay seçenekleri için docs/phase6/LORA_TRAINING_RETRY_PLAN.md ve docs/phase6/PHASE67C1_ACCEPTANCE_REPORT.md dosyalarına bakın."))
                .font(AppTypography.secondary).foregroundStyle(theme.textMuted)
            Spacer()
        }
        .padding(Spacing.lg)
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    private func reloadAll() async {
        guard let client = vm.makeClient() else { return }
        do {
            datasets = try await client.listDatasets()
            loras = try await client.listLoras()
            readiness = try? await client.getTrainingReadiness()
            if selectedDatasetID == nil { selectedDatasetID = datasets.first?.id }
            await loadItems(selectedDatasetID)
        } catch {
            errMsg = error.localizedDescription
        }
    }

    private func loadItems(_ id: String?) async {
        guard let id, let client = vm.makeClient() else { items = []; return }
        do {
            items = try await client.listDatasetItems(datasetID: id)
        } catch {
            errMsg = error.localizedDescription
        }
    }

    private func createDataset() async {
        guard let client = vm.makeClient() else { return }
        isWorking = true
        defer { isWorking = false }
        do {
            let created = try await client.createDataset(
                name: newDatasetName.trimmingCharacters(in: .whitespaces),
                triggerToken: newDatasetTrigger.trimmingCharacters(in: .whitespaces),
                rightsConfirmed: rightsConfirmed
            )
            newDatasetName = ""
            newDatasetTrigger = ""
            datasets.insert(created, at: 0)
            selectedDatasetID = created.id
            statusMsg = "Created dataset \(created.name) v\(created.version)"
        } catch {
            errMsg = error.localizedDescription
        }
    }

    private func captionItem(datasetID: String, itemID: String) async {
        guard let client = vm.makeClient() else { return }
        isWorking = true
        defer { isWorking = false }
        do {
            let res = try await client.captionDatasetItem(datasetID: datasetID, itemID: itemID)
            statusMsg = "Qwen2.5-VL caption saved (\(res.inferenceS)s)"
            await loadItems(datasetID)
        } catch {
            errMsg = error.localizedDescription
        }
    }

    private func deleteLora(_ id: String) async {
        guard let client = vm.makeClient() else { return }
        isWorking = true
        defer { isWorking = false }
        do {
            try await client.deleteLora(id)
            loras.removeAll { $0.id == id }
            statusMsg = "Deleted LoRA adapter"
        } catch {
            errMsg = error.localizedDescription
        }
    }
}

public struct LoraAdapterRecord: Codable, Identifiable, Sendable {
    public let id: String
    public let name: String
    public let version: Int
    public let sha256: String
    public let baseModelID: String
    public let baseArchitecture: String
    public let recommendedStrength: Double
    public let commercialAllowed: Bool
    public let archived: Bool

    enum CodingKeys: String, CodingKey {
        case id, name, version, sha256, archived
        case baseModelID = "base_model_id"
        case baseArchitecture = "base_architecture"
        case recommendedStrength = "recommended_strength"
        case commercialAllowed = "commercial_allowed"
    }
}

public struct DatasetRecord: Codable, Identifiable, Sendable {
    public let id: String
    public let name: String
    public let triggerToken: String
    public let version: Int
    public let rightsConfirmed: Bool
    public let itemCount: Int

    enum CodingKeys: String, CodingKey {
        case id, name, version
        case triggerToken = "trigger_token"
        case rightsConfirmed = "rights_confirmed"
        case itemCount = "item_count"
    }
}

public struct DatasetItemRecord: Codable, Identifiable, Sendable {
    public let id: String
    public let datasetID: String
    public let sha256: String
    public let width: Int
    public let height: Int
    public let caption: String
    public let split: String

    enum CodingKeys: String, CodingKey {
        case id, sha256, width, height, caption, split
        case datasetID = "dataset_id"
    }
}

public struct CaptionResponse: Codable, Sendable {
    public let caption: String
    public let inferenceS: Double
    enum CodingKeys: String, CodingKey {
        case caption
        case inferenceS = "inference_s"
    }
}

public struct TrainingReadinessResponse: Codable, Sendable {
    public let readyZimageTurbo: Bool
    public let mfluxTrainAvailable: Bool
    public let diskFreeGib: Double
    public let minDiskReserveGib: Double
    public let zimageAssistantAdapterCached: Bool
    public let flux2SupportsModelPathWithoutAssistant: Bool
    public let authorizationRequiredForDownloads: Bool
    public let pauseResumeSupported: Bool
    public let blockers: [String]

    enum CodingKeys: String, CodingKey {
        case blockers
        case readyZimageTurbo = "ready_zimage_turbo"
        case mfluxTrainAvailable = "mflux_train_available"
        case diskFreeGib = "disk_free_gib"
        case minDiskReserveGib = "min_disk_reserve_gib"
        case zimageAssistantAdapterCached = "zimage_assistant_adapter_cached"
        case flux2SupportsModelPathWithoutAssistant = "flux2_supports_model_path_without_assistant"
        case authorizationRequiredForDownloads = "authorization_required_for_downloads"
        case pauseResumeSupported = "pause_resume_supported"
    }
}
