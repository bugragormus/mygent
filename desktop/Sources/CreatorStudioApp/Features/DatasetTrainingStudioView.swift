import AppKit
import SwiftUI
import UniformTypeIdentifiers

/// Complete native macOS workspace for:
/// - Dataset Studio: create/delete datasets, add images via NSOpenPanel, thumbnails, caption/split/exclude editing, Qwen2.5-VL auto-captioning, snapshots
/// - LoRA Registry: import local .safetensors via NSOpenPanel, edit strength/triggers/archive, dependency-safe deletion
/// - Training Studio: live readiness & explicit owner authorization notice (zero fake metrics)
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
    @State private var versions: [DatasetVersionRecord] = []
    @State private var itemDraftCaptions: [String: String] = [:]
    @State private var itemDraftSplits: [String: String] = [:]
    @State private var itemThumbnails: [String: NSImage] = [:]
    @State private var newItemSplit: String = "train"
    @State private var newItemCaption: String = ""

    @State private var loras: [LoraAdapterRecord] = []
    @State private var showArchivedLoras: Bool = false
    @State private var showImportLoraForm: Bool = false
    @State private var loraFilePath: String = ""
    @State private var loraName: String = ""
    @State private var loraDescription: String = ""
    @State private var loraBaseModelID: String = "flux2-klein-4b-q4"
    @State private var loraArchitecture: String = "flux2"
    @State private var loraRevision: String = "unpinned"
    @State private var loraTriggersText: String = ""
    @State private var loraStrength: Double = 0.8
    @State private var loraLicense: String = "research-only"
    @State private var loraCommercialAllowed: Bool = false
    @State private var selectedLoraID: String?
    @State private var editLoraStrength: Double = 0.8
    @State private var editLoraTriggers: String = ""

    @State private var readiness: TrainingReadinessResponse?
    @State private var newDatasetName: String = ""
    @State private var newDatasetTrigger: String = ""
    @State private var rightsConfirmed: Bool = false
    @State private var datasetCommercialAllowed: Bool = false
    @State private var isWorking: Bool = false
    @State private var statusMsg: String?
    @State private var errMsg: String?

    private let splits = ["train", "validation", "held_out_eval"]
    private let baseModels = [
        ("flux2-klein-4b-q4", "flux2"),
        ("z-image-turbo-q4", "zimage"),
    ]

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
                .frame(width: 290)
                if isWorking { ProgressView().controlSize(.small) }
            }

            if let errMsg {
                ErrorBanner(message: friendlyAPIError(errMsg)) { self.errMsg = nil }
            }
            if let statusMsg {
                HStack {
                    Image(systemName: "checkmark.circle").foregroundStyle(theme.success)
                    Text(statusMsg).font(AppTypography.secondary).foregroundStyle(theme.textSecondary)
                    Spacer()
                    Button { self.statusMsg = nil } label: { Image(systemName: "xmark") }.buttonStyle(.plain)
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
        .task(id: vm.isConnected) {
            guard vm.isConnected else { return }
            await reloadAll()
        }
    }

    // MARK: - Datasets Pane

    private var datasetsPane: some View {
        HSplitView {
            // Left: Dataset list & create form
            VStack(alignment: .leading, spacing: Spacing.sm) {
                VStack(alignment: .leading, spacing: 6) {
                    TextField(AppStrings.t("Dataset name", tr: "Veri seti adı"), text: $newDatasetName)
                        .textFieldStyle(.roundedBorder)
                    TextField(AppStrings.t("Trigger token (e.g. mygent_mila)", tr: "Tetikleyici token"), text: $newDatasetTrigger)
                        .textFieldStyle(.roundedBorder)
                    Toggle(AppStrings.t("Synthetic / authorized rights confirmed", tr: "Sentetik / yetkili haklar onaylandı"), isOn: $rightsConfirmed)
                        .font(AppTypography.metadata)
                    Toggle(AppStrings.t("Commercial rights allowed", tr: "Ticari kullanım izni var"), isOn: $datasetCommercialAllowed)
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
                        HStack {
                            Text("\(ds.itemCount) items · \(ds.triggerToken)")
                                .font(AppTypography.metadata).foregroundStyle(theme.textSecondary)
                            Spacer()
                            if ds.rightsConfirmed {
                                Image(systemName: "checkmark.shield.fill").font(.caption2).foregroundStyle(theme.success)
                            }
                        }
                    }
                    .tag(ds.id)
                }
                .onChange(of: selectedDatasetID) { _, id in
                    Task { await loadDatasetDetails(id) }
                }
            }
            .frame(minWidth: 260, maxWidth: 320)

            // Right: Item & Caption Editor
            VStack(alignment: .leading, spacing: Spacing.sm) {
                if let ds = datasets.first(where: { $0.id == selectedDatasetID }) {
                    // Header bar with actions
                    HStack(alignment: .center, spacing: Spacing.sm) {
                        VStack(alignment: .leading, spacing: 2) {
                            HStack(spacing: 8) {
                                Text(ds.name).font(AppTypography.sectionTitle)
                                Text("v\(ds.version)").font(AppTypography.mono).foregroundStyle(theme.textMuted)
                                StatusBadge(ds.rightsConfirmed ? "RIGHTS OK" : "UNCONFIRMED", tone: ds.rightsConfirmed ? .success : .warning)
                            }
                            Text("Trigger: \(ds.triggerToken.isEmpty ? "—" : ds.triggerToken) · \(items.count) items · \(versions.count) snapshots")
                                .font(AppTypography.metadata).foregroundStyle(theme.textSecondary)
                        }
                        Spacer()
                        Picker("", selection: $newItemSplit) {
                            ForEach(splits, id: \.self) { Text($0.uppercased()).tag($0) }
                        }
                        .labelsHidden()
                        .frame(width: 82)
                        Button {
                            pickAndAddDatasetImages(datasetID: ds.id)
                        } label: {
                            Label(AppStrings.t("Add Images…", tr: "Görsel Ekle…"), systemImage: "plus.rectangle.on.folder")
                        }
                        .buttonStyle(.borderedProminent)
                        .tint(theme.accent)
                        .disabled(isWorking)

                        Button {
                            Task { await snapshotDataset(ds.id) }
                        } label: {
                            Label(AppStrings.t("Snapshot", tr: "Anlık Görüntü"), systemImage: "camera.metering.spot")
                        }
                        .buttonStyle(.bordered)
                        .disabled(isWorking || items.isEmpty)

                        Button(role: .destructive) {
                            Task { await deleteDataset(ds.id) }
                        } label: {
                            Image(systemName: "trash")
                        }
                        .buttonStyle(.bordered)
                        .help(AppStrings.t("Delete Dataset", tr: "Veri Setini Sil"))
                        .disabled(isWorking)
                    }
                    .padding(.horizontal, Spacing.md)
                    .padding(.top, Spacing.md)

                    if !versions.isEmpty {
                        ScrollView(.horizontal, showsIndicators: false) {
                            HStack(spacing: 6) {
                                Text(AppStrings.t("Snapshots:", tr: "Sürümler:")).font(AppTypography.metadata).foregroundStyle(theme.textMuted)
                                ForEach(versions) { v in
                                    StatusBadge("v\(v.version) · \(v.itemCount) items", tone: .neutral)
                                }
                            }
                            .padding(.horizontal, Spacing.md)
                        }
                    }

                    Divider()

                    if items.isEmpty {
                        ContentUnavailableView(
                            AppStrings.t("No dataset items", tr: "Veri seti öğesi yok"),
                            systemImage: "photo.stack",
                            description: Text(AppStrings.t("Click 'Add Images…' to import local PNG/JPG/WebP files for captioning and training.", tr: "Etiketleme ve eğitim için yerel PNG/JPG/WebP görselleri eklemek üzere 'Görsel Ekle…' düğmesine tıklayın."))
                        )
                    } else {
                        ScrollView {
                            LazyVStack(spacing: Spacing.sm) {
                                ForEach(items) { item in
                                    datasetItemCard(datasetID: ds.id, item: item)
                                }
                            }
                            .padding(Spacing.md)
                        }
                    }
                } else {
                    ContentUnavailableView(
                        AppStrings.t("Select or create a dataset", tr: "Bir veri seti seçin veya oluşturun"),
                        systemImage: "folder.badge.person.crop"
                    )
                }
            }
            .frame(maxWidth: .infinity, maxHeight: .infinity)
        }
    }

    private func datasetItemCard(datasetID: String, item: DatasetItemRecord) -> some View {
        let capBinding = Binding<String>(
            get: { itemDraftCaptions[item.id] ?? item.caption },
            set: { itemDraftCaptions[item.id] = $0 }
        )
        let splitBinding = Binding<String>(
            get: { itemDraftSplits[item.id] ?? item.split },
            set: { newVal in
                itemDraftSplits[item.id] = newVal
                Task { await saveDatasetItem(datasetID: datasetID, itemID: item.id, caption: nil, split: newVal, excluded: nil) }
            }
        )
        let isDirty = (itemDraftCaptions[item.id] ?? item.caption) != item.caption
        let isExcluded = item.excluded == 1

        return HStack(alignment: .top, spacing: Spacing.md) {
            // Real thumbnail preview
            ZStack {
                if let nsImg = itemThumbnails[item.id] {
                    Image(nsImage: nsImg)
                        .resizable()
                        .scaledToFill()
                } else {
                    Color.black.opacity(0.15)
                    Image(systemName: "photo").foregroundStyle(theme.textMuted)
                }
            }
            .frame(width: 96, height: 96)
            .clipped()
            .cornerRadius(Radii.control)
            .overlay(RoundedRectangle(cornerRadius: Radii.control).stroke(isExcluded ? theme.warning : theme.border, lineWidth: 1))
            .opacity(isExcluded ? 0.5 : 1.0)

            VStack(alignment: .leading, spacing: 6) {
                HStack(spacing: 8) {
                    Picker("", selection: splitBinding) {
                        ForEach(splits, id: \.self) { Text($0.uppercased()).tag($0) }
                    }
                    .labelsHidden()
                    .frame(width: 82)
                    Text("\(item.width)×\(item.height)").font(AppTypography.mono).foregroundStyle(theme.textMuted)
                    Text(String(item.sha256.prefix(10))).font(AppTypography.mono).foregroundStyle(theme.textMuted)
                    if isExcluded {
                        StatusBadge("EXCLUDED", tone: .warning)
                    }
                    Spacer()
                    Toggle(AppStrings.t("Exclude", tr: "Hariç tut"), isOn: Binding(
                        get: { isExcluded },
                        set: { val in
                            Task { await saveDatasetItem(datasetID: datasetID, itemID: item.id, caption: nil, split: nil, excluded: val) }
                        }
                    ))
                    .toggleStyle(.checkbox)
                    .font(AppTypography.metadata)
                }

                TextEditor(text: capBinding)
                    .font(AppTypography.secondary)
                    .frame(minHeight: 54, maxHeight: 84)
                    .scrollContentBackground(.hidden)
                    .padding(4)
                    .background(theme.canvas)
                    .overlay(RoundedRectangle(cornerRadius: 6).stroke(isDirty ? theme.accent : theme.border, lineWidth: 1))
                    .cornerRadius(6)

                HStack(spacing: 8) {
                    Button(AppStrings.t("Save Caption", tr: "Etiketi Kaydet")) {
                        Task { await saveDatasetItem(datasetID: datasetID, itemID: item.id, caption: capBinding.wrappedValue, split: nil, excluded: nil) }
                    }
                    .buttonStyle(.borderedProminent)
                    .tint(theme.accent)
                    .controlSize(.small)
                    .disabled(isWorking || !isDirty)

                    Button(AppStrings.t("Auto-Caption (VL)", tr: "Otomatik Etiket (VL)")) {
                        Task { await captionItem(datasetID: datasetID, itemID: item.id) }
                    }
                    .buttonStyle(.bordered)
                    .controlSize(.small)
                    .disabled(isWorking)

                    Spacer()

                    Button(role: .destructive) {
                        Task { await deleteDatasetItem(datasetID: datasetID, itemID: item.id) }
                    } label: {
                        Label(AppStrings.t("Remove", tr: "Kaldır"), systemImage: "trash")
                    }
                    .buttonStyle(.bordered)
                    .controlSize(.small)
                    .disabled(isWorking)
                }
            }
        }
        .padding(Spacing.sm)
        .background(theme.surface)
        .overlay(RoundedRectangle(cornerRadius: Radii.panel).stroke(theme.border, lineWidth: 1))
        .cornerRadius(Radii.panel)
    }

    // MARK: - LoRA Registry Pane

    private var lorasPane: some View {
        HSplitView {
            // Left: LoRA List + Import Button
            VStack(alignment: .leading, spacing: Spacing.sm) {
                HStack {
                    Button {
                        showImportLoraForm.toggle()
                    } label: {
                        Label(AppStrings.t("Import .safetensors", tr: ".safetensors İçe Aktar"), systemImage: "plus")
                    }
                    .buttonStyle(.borderedProminent)
                    .tint(theme.accent)
                    Spacer()
                    Toggle(AppStrings.t("Archived", tr: "Arşiv"), isOn: $showArchivedLoras)
                        .toggleStyle(.checkbox)
                        .font(AppTypography.metadata)
                        .onChange(of: showArchivedLoras) { _, _ in
                            Task { await reloadLoras() }
                        }
                }
                .padding(.horizontal, Spacing.sm)
                .padding(.top, Spacing.sm)

                Divider()

                if loras.isEmpty {
                    ContentUnavailableView(
                        AppStrings.t("No local LoRA adapters", tr: "Yerel LoRA adaptörü yok"),
                        systemImage: "puzzlepiece.extension",
                        description: Text(AppStrings.t("Import a verified local .safetensors file. External downloads are disabled.", tr: "Doğrulanmış yerel .safetensors dosyası içe aktarın. Harici indirme kapalıdır."))
                    )
                } else {
                    List(loras, selection: $selectedLoraID) { lora in
                        VStack(alignment: .leading, spacing: 3) {
                            HStack {
                                Text(lora.name).font(AppTypography.body).lineLimit(1)
                                Spacer()
                                if lora.archived {
                                    StatusBadge("ARCHIVED", tone: .neutral)
                                } else {
                                    StatusBadge(lora.commercialAllowed ? "COMM" : "RESEARCH", tone: lora.commercialAllowed ? .success : .warning)
                                }
                            }
                            Text("\(lora.baseModelID) · v\(lora.version) · \(String(format: "%.2f", lora.recommendedStrength))")
                                .font(AppTypography.mono).foregroundStyle(theme.textMuted)
                        }
                        .tag(lora.id)
                    }
                    .onChange(of: selectedLoraID) { _, id in
                        if let l = loras.first(where: { $0.id == id }) {
                            editLoraStrength = l.recommendedStrength
                            editLoraTriggers = (l.triggerTokens ?? []).joined(separator: ", ")
                        }
                    }
                }
            }
            .frame(minWidth: 280, maxWidth: 360)

            // Right: Import Form OR Selected LoRA Management Inspector
            ScrollView {
                VStack(alignment: .leading, spacing: Spacing.md) {
                    if showImportLoraForm {
                        InspectorSection(AppStrings.t("Register Local LoRA (.safetensors)", tr: "Yerel LoRA Kaydet (.safetensors)")) {
                            HStack {
                                TextField(AppStrings.t("Local .safetensors path", tr: "Yerel .safetensors dosya yolu"), text: $loraFilePath)
                                    .textFieldStyle(.roundedBorder)
                                Button(AppStrings.t("Choose File…", tr: "Dosya Seç…")) {
                                    pickLoraFile()
                                }
                                .buttonStyle(.bordered)
                            }
                            TextField(AppStrings.t("Adapter name", tr: "Adaptör adı"), text: $loraName)
                                .textFieldStyle(.roundedBorder)
                            TextField(AppStrings.t("Description (optional)", tr: "Açıklama (isteğe bağlı)"), text: $loraDescription)
                                .textFieldStyle(.roundedBorder)
                            HStack {
                                Picker(AppStrings.t("Base Model", tr: "Temel Model"), selection: $loraBaseModelID) {
                                    ForEach(baseModels, id: \.0) { pair in
                                        Text(pair.0).tag(pair.0)
                                    }
                                }
                                .onChange(of: loraBaseModelID) { _, val in
                                    if let pair = baseModels.first(where: { $0.0 == val }) {
                                        loraArchitecture = pair.1
                                    }
                                }
                                TextField(AppStrings.t("Architecture", tr: "Mimari"), text: $loraArchitecture)
                                    .textFieldStyle(.roundedBorder)
                                    .frame(width: 110)
                            }
                            HStack {
                                TextField(AppStrings.t("Trigger tokens (comma-separated)", tr: "Tetikleyici tokenlar (virgülle)"), text: $loraTriggersText)
                                    .textFieldStyle(.roundedBorder)
                                TextField(AppStrings.t("License", tr: "Lisans"), text: $loraLicense)
                                    .textFieldStyle(.roundedBorder)
                                    .frame(width: 140)
                            }
                            HStack {
                                Text(String(format: "Default Strength: %.2f", loraStrength)).font(AppTypography.mono)
                                Slider(value: $loraStrength, in: 0.0...2.0, step: 0.05)
                            }
                            Toggle(AppStrings.t("Commercial usage verified & allowed", tr: "Ticari kullanım doğrulandı ve izinli"), isOn: $loraCommercialAllowed)
                                .font(AppTypography.metadata)
                            HStack {
                                Button(AppStrings.t("Validate & Register", tr: "Doğrula ve Kaydet")) {
                                    Task { await registerLora() }
                                }
                                .buttonStyle(.borderedProminent)
                                .tint(theme.accent)
                                .disabled(isWorking || loraFilePath.trimmingCharacters(in: .whitespaces).isEmpty || loraName.trimmingCharacters(in: .whitespaces).isEmpty)
                                Button(AppStrings.t("Cancel", tr: "İptal")) { showImportLoraForm = false }
                                    .buttonStyle(.bordered)
                            }
                        }
                    }

                    if let lora = loras.first(where: { $0.id == selectedLoraID }) {
                        InspectorSection(AppStrings.t("Adapter Details & Settings", tr: "Adaptör Detayları ve Ayarlar")) {
                            HStack {
                                Text(lora.name).font(AppTypography.sectionTitle)
                                StatusBadge("v\(lora.version)", tone: .neutral)
                                StatusBadge(lora.commercialAllowed ? "COMMERCIAL" : "RESEARCH-ONLY", tone: lora.commercialAllowed ? .success : .warning)
                                if lora.archived { StatusBadge("ARCHIVED", tone: .warning) }
                            }
                            Text("Base: \(lora.baseModelID) (\(lora.baseArchitecture)) · SHA-256: \(lora.sha256)")
                                .font(AppTypography.mono).foregroundStyle(theme.textMuted).textSelection(.enabled)
                            if let fp = lora.filePath {
                                Text("Path: \(fp)").font(AppTypography.mono).foregroundStyle(theme.textMuted).lineLimit(2).textSelection(.enabled)
                            }
                            Divider()
                            VStack(alignment: .leading, spacing: 4) {
                                Text(String(format: "Recommended Strength: %.2f", editLoraStrength)).font(AppTypography.mono)
                                Slider(value: $editLoraStrength, in: 0.0...2.0, step: 0.05)
                            }
                            TextField(AppStrings.t("Trigger tokens (comma-separated)", tr: "Tetikleyici tokenlar (virgülle)"), text: $editLoraTriggers)
                                .textFieldStyle(.roundedBorder)
                            HStack(spacing: 8) {
                                Button(AppStrings.t("Save Changes", tr: "Değişiklikleri Kaydet")) {
                                    Task { await updateLora(lora) }
                                }
                                .buttonStyle(.borderedProminent)
                                .tint(theme.accent)
                                .disabled(isWorking)

                                Button(lora.archived ? AppStrings.t("Unarchive", tr: "Arşivden Çıkar") : AppStrings.t("Archive", tr: "Arşivle")) {
                                    Task { await toggleArchiveLora(lora) }
                                }
                                .buttonStyle(.bordered)
                                .disabled(isWorking)

                                Spacer()

                                Button(role: .destructive) {
                                    Task { await deleteLora(lora.id) }
                                } label: {
                                    Label(AppStrings.t("Delete", tr: "Sil"), systemImage: "trash")
                                }
                                .buttonStyle(.bordered)
                                .disabled(isWorking)
                            }
                        }
                    } else if !showImportLoraForm {
                        ContentUnavailableView(
                            AppStrings.t("Select a LoRA adapter or import one", tr: "Bir LoRA adaptörü seçin veya içe aktarın"),
                            systemImage: "slider.horizontal.3"
                        )
                    }
                }
                .padding(Spacing.md)
            }
            .frame(maxWidth: .infinity, maxHeight: .infinity)
        }
    }

    // MARK: - Training Pane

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
            Spacer()
        }
        .padding(Spacing.lg)
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    // MARK: - Actions

    private func reloadAll() async {
        guard let client = vm.makeClient() else { return }
        do {
            datasets = try await client.listDatasets()
            loras = try await client.listLoras(includeArchived: showArchivedLoras)
            readiness = try? await client.getTrainingReadiness()
            if selectedDatasetID == nil { selectedDatasetID = datasets.first?.id }
            if selectedLoraID == nil, let first = loras.first {
                selectedLoraID = first.id
                editLoraStrength = first.recommendedStrength
                editLoraTriggers = (first.triggerTokens ?? []).joined(separator: ", ")
            }
            await loadDatasetDetails(selectedDatasetID)
        } catch {
            errMsg = error.localizedDescription
        }
    }

    private func reloadLoras() async {
        guard let client = vm.makeClient() else { return }
        do {
            loras = try await client.listLoras(includeArchived: showArchivedLoras)
        } catch {
            errMsg = error.localizedDescription
        }
    }

    private func loadDatasetDetails(_ id: String?) async {
        guard let id, let client = vm.makeClient() else { items = []; versions = []; return }
        do {
            items = try await client.listDatasetItems(datasetID: id)
            versions = (try? await client.listDatasetVersions(datasetID: id)) ?? []
            itemDraftCaptions = Dictionary(uniqueKeysWithValues: items.map { ($0.id, $0.caption) })
            itemDraftSplits = Dictionary(uniqueKeysWithValues: items.map { ($0.id, $0.split) })
            for item in items where itemThumbnails[item.id] == nil {
                if let data = try? await client.fetchRawData(path: "/datasets/\(id)/items/\(item.id)/file"),
                   let img = NSImage(data: data) {
                    itemThumbnails[item.id] = img
                }
            }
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
                rightsConfirmed: rightsConfirmed,
                commercialAllowed: datasetCommercialAllowed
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

    private func deleteDataset(_ id: String) async {
        guard let client = vm.makeClient() else { return }
        isWorking = true
        defer { isWorking = false }
        do {
            try await client.deleteDataset(id)
            datasets.removeAll { $0.id == id }
            if selectedDatasetID == id { selectedDatasetID = datasets.first?.id }
            statusMsg = "Dataset deleted"
            await loadDatasetDetails(selectedDatasetID)
        } catch {
            errMsg = error.localizedDescription
        }
    }

    private func pickAndAddDatasetImages(datasetID: String) {
        let panel = NSOpenPanel()
        panel.allowsMultipleSelection = true
        panel.canChooseDirectories = false
        panel.allowedContentTypes = [.png, .jpeg, .webP]
        guard panel.runModal() == .OK, !panel.urls.isEmpty else { return }
        Task {
            guard let client = vm.makeClient() else { return }
            isWorking = true
            defer { isWorking = false }
            var added = 0
            for url in panel.urls {
                do {
                    _ = try await client.addDatasetItem(datasetID: datasetID, imagePath: url.path, caption: newItemCaption, split: newItemSplit)
                    added += 1
                } catch {
                    errMsg = error.localizedDescription
                }
            }
            datasets = (try? await client.listDatasets()) ?? datasets
            await loadDatasetDetails(datasetID)
            statusMsg = "Added \(added) image(s) to dataset"
        }
    }

    private func saveDatasetItem(datasetID: String, itemID: String, caption: String?, split: String?, excluded: Bool?) async {
        guard let client = vm.makeClient() else { return }
        isWorking = true
        defer { isWorking = false }
        do {
            let updated = try await client.updateDatasetItem(datasetID: datasetID, itemID: itemID, caption: caption, split: split, excluded: excluded)
            if let idx = items.firstIndex(where: { $0.id == itemID }) {
                items[idx] = updated
            }
            itemDraftCaptions[itemID] = updated.caption
            itemDraftSplits[itemID] = updated.split
            statusMsg = "Saved item changes"
        } catch {
            errMsg = error.localizedDescription
        }
    }

    private func deleteDatasetItem(datasetID: String, itemID: String) async {
        guard let client = vm.makeClient() else { return }
        isWorking = true
        defer { isWorking = false }
        do {
            try await client.deleteDatasetItem(datasetID: datasetID, itemID: itemID)
            items.removeAll { $0.id == itemID }
            itemThumbnails.removeValue(forKey: itemID)
            datasets = (try? await client.listDatasets()) ?? datasets
            statusMsg = "Removed dataset item"
        } catch {
            errMsg = error.localizedDescription
        }
    }

    private func snapshotDataset(_ datasetID: String) async {
        guard let client = vm.makeClient() else { return }
        isWorking = true
        defer { isWorking = false }
        do {
            let v = try await client.snapshotDatasetVersion(datasetID: datasetID)
            versions.insert(v, at: 0)
            statusMsg = "Created snapshot v\(v.version) (\(v.itemCount) items)"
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
            itemDraftCaptions[itemID] = res.caption
            statusMsg = "Qwen2.5-VL caption saved (\(res.inferenceS)s)"
            await loadDatasetDetails(datasetID)
        } catch {
            errMsg = error.localizedDescription
        }
    }

    private func pickLoraFile() {
        let panel = NSOpenPanel()
        panel.allowsMultipleSelection = false
        panel.canChooseDirectories = false
        if let st = UTType(filenameExtension: "safetensors") {
            panel.allowedContentTypes = [st]
        }
        guard panel.runModal() == .OK, let url = panel.url else { return }
        loraFilePath = url.path
        if loraName.trimmingCharacters(in: .whitespaces).isEmpty {
            loraName = url.deletingPathExtension().lastPathComponent
        }
    }

    private func registerLora() async {
        guard let client = vm.makeClient() else { return }
        isWorking = true
        defer { isWorking = false }
        do {
            let tokens = loraTriggersText.split(separator: ",").map { $0.trimmingCharacters(in: .whitespaces) }.filter { !$0.isEmpty }
            let created = try await client.registerLora(
                name: loraName.trimmingCharacters(in: .whitespaces),
                description: loraDescription.trimmingCharacters(in: .whitespaces),
                filePath: loraFilePath.trimmingCharacters(in: .whitespaces),
                baseModelID: loraBaseModelID,
                baseArchitecture: loraArchitecture,
                baseRevision: loraRevision,
                triggerTokens: tokens,
                recommendedStrength: loraStrength,
                license: loraLicense,
                commercialAllowed: loraCommercialAllowed
            )
            loras.insert(created, at: 0)
            selectedLoraID = created.id
            editLoraStrength = created.recommendedStrength
            editLoraTriggers = (created.triggerTokens ?? []).joined(separator: ", ")
            loraFilePath = ""
            loraName = ""
            loraDescription = ""
            showImportLoraForm = false
            statusMsg = "Registered LoRA \(created.name) (SHA-256 verified)"
        } catch {
            errMsg = error.localizedDescription
        }
    }

    private func updateLora(_ lora: LoraAdapterRecord) async {
        guard let client = vm.makeClient() else { return }
        isWorking = true
        defer { isWorking = false }
        do {
            let tokens = editLoraTriggers.split(separator: ",").map { $0.trimmingCharacters(in: .whitespaces) }.filter { !$0.isEmpty }
            let updated = try await client.updateLora(
                id: lora.id,
                recommendedStrength: editLoraStrength,
                triggerTokens: tokens
            )
            if let idx = loras.firstIndex(where: { $0.id == lora.id }) { loras[idx] = updated }
            statusMsg = "Updated \(updated.name)"
        } catch {
            errMsg = error.localizedDescription
        }
    }

    private func toggleArchiveLora(_ lora: LoraAdapterRecord) async {
        guard let client = vm.makeClient() else { return }
        isWorking = true
        defer { isWorking = false }
        do {
            let updated = try await client.updateLora(id: lora.id, archived: !lora.archived)
            await reloadLoras()
            statusMsg = updated.archived ? "Archived \(updated.name)" : "Unarchived \(updated.name)"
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
            if selectedLoraID == id { selectedLoraID = loras.first?.id }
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
    public let filePath: String?
    public let sha256: String
    public let baseModelID: String
    public let baseArchitecture: String
    public let triggerTokens: [String]?
    public let recommendedStrength: Double
    public let commercialAllowed: Bool
    public let archived: Bool

    enum CodingKeys: String, CodingKey {
        case id, name, version, sha256, archived
        case filePath = "file_path"
        case baseModelID = "base_model_id"
        case baseArchitecture = "base_architecture"
        case triggerTokens = "trigger_tokens"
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
    public let excluded: Int?

    enum CodingKeys: String, CodingKey {
        case id, sha256, width, height, caption, split, excluded
        case datasetID = "dataset_id"
    }
}

public struct DatasetVersionRecord: Codable, Identifiable, Sendable {
    public let id: String
    public let version: Int
    public let itemCount: Int

    enum CodingKeys: String, CodingKey {
        case id, version
        case itemCount = "item_count"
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
