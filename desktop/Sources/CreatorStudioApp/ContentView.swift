import SwiftUI

public enum SidebarSection: String, CaseIterable, Identifiable {
    case overview
    case projects
    case characters
    case studio
    case production
    case agents
    case workflows
    case enhancement
    case audio
    case video
    case datasets
    case quality
    case models
    case assets
    case setup
    case settings

    public var id: String { rawValue }

    var title: String {
        switch self {
        case .overview: return AppStrings.t("Overview", tr: "Genel Bakış")
        case .projects: return AppStrings.t("Projects", tr: "Projeler")
        case .characters: return AppStrings.t("Characters", tr: "Karakterler")
        case .studio: return AppStrings.t("Image Studio", tr: "Görsel Stüdyosu")
        case .production: return AppStrings.t("Production", tr: "Üretim")
        case .agents: return AppStrings.t("Agent Studio", tr: "Ajan Stüdyosu")
        case .workflows: return AppStrings.t("Workflows", tr: "İş Akışları")
        case .enhancement: return AppStrings.t("Enhancement", tr: "İyileştirme")
        case .audio: return AppStrings.t("Audio Studio", tr: "Ses Stüdyosu")
        case .video: return AppStrings.t("Video Studio", tr: "Video Stüdyosu")
        case .datasets: return AppStrings.t("Datasets & LoRA", tr: "Veri Seti & LoRA")
        case .quality: return AppStrings.t("Quality Lab", tr: "Kalite Lab")
        case .models: return AppStrings.t("Model Hub", tr: "Model Merkezi")
        case .assets: return AppStrings.t("Assets", tr: "Görseller")
        case .setup: return AppStrings.t("Runtime Setup", tr: "Kurulum")
        case .settings: return AppStrings.t("Settings", tr: "Ayarlar")
        }
    }

    var symbol: String {
        switch self {
        case .overview: return "gauge.with.dots.needle.33percent"
        case .projects: return "folder"
        case .characters: return "person.crop.rectangle"
        case .studio: return "photo.badge.plus"
        case .production: return "list.bullet.rectangle"
        case .agents: return "person.3"
        case .workflows: return "point.3.connected.trianglepath.dotted"
        case .enhancement: return "wand.and.stars"
        case .audio: return "waveform"
        case .video: return "film.stack"
        case .datasets: return "folder.badge.person.crop"
        case .quality: return "checkmark.seal"
        case .models: return "shippingbox"
        case .assets: return "square.grid.2x2"
        case .setup: return "wrench.and.screwdriver"
        case .settings: return "gearshape"
        }
    }
}

public struct ContentView: View {
    @Environment(\.colorScheme) private var systemScheme
    @AppStorage("mygent.appearance") private var appearanceRaw: String = AppAppearance.system.rawValue
    @AppStorage("mygent.language") private var languageRaw: String = AppLanguage.system.rawValue
    @StateObject private var vm = StudioViewModel()
    @StateObject private var backend = BackendManager()
    @State private var selection: SidebarSection? = .overview
    @State private var fitZoom: Bool = true
    @State private var assetSearch: String = ""
    @State private var editPrompt: String = ""
    @State private var pendingDeleteAsset: AssetRecord?
    @State private var pendingDeleteWorkflow: WorkflowRunRecord?
    @State private var pendingDeleteCharacter: CharacterRecord?
    @State private var newCharName: String = ""
    @State private var newCharAppearance: String = ""
    @State private var newCharStyle: String = ""
    @State private var selectedCharID: String?
    @State private var refAssetToAttach: String?
    @State private var editCharName: String = ""
    @State private var editCharAppearance: String = ""
    @State private var editCharStyle: String = ""
    @State private var editCharNote: String = ""

    public init() {}

    private var activeAppearance: AppAppearance {
        AppAppearance(rawValue: appearanceRaw) ?? .system
    }

    private var theme: ThemeTokens {
        let effective = activeAppearance.colorScheme ?? systemScheme
        return ThemeTokens.forScheme(effective)
    }

    public var body: some View {
        let _ = { AppStrings.overrideLanguage = AppLanguage(rawValue: languageRaw) ?? .system }()
        NavigationSplitView {
            List(selection: $selection) {
                Section(AppStrings.t("Workspace", tr: "Çalışma Alanı")) {
                    sidebarRow(.overview)
                    sidebarRow(.projects)
                    sidebarRow(.characters)
                }
                Section(AppStrings.t("Create", tr: "Üretim")) {
                    sidebarRow(.studio)
                    sidebarRow(.production)
                }
                Section(AppStrings.t("Intelligence", tr: "Zeka")) {
                    sidebarRow(.agents)
                    sidebarRow(.workflows)
                    sidebarRow(.enhancement)
                    sidebarRow(.audio)
                    sidebarRow(.video)
                    sidebarRow(.datasets)
                    sidebarRow(.quality)
                    sidebarRow(.models)
                }
                Section(AppStrings.t("Library", tr: "Kütüphane")) {
                    sidebarRow(.assets)
                }
                Section {
                    sidebarRow(.setup)
                    sidebarRow(.settings)
                }
            }
            .listStyle(.sidebar)
            .navigationSplitViewColumnWidth(min: 180, ideal: 216, max: 260)
            .scrollContentBackground(.hidden)
            .background(theme.sidebar)
        } detail: {
            VStack(spacing: 0) {
                if let err = vm.errorMessage {
                    ErrorBanner(message: err) { vm.errorMessage = nil }
                }
                detailView
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
                ResourceStatusBar(
                    isConnected: vm.isConnected,
                    systemInfo: vm.systemInfo,
                    queuedCount: vm.jobs.filter { $0.status == "queued" }.count,
                    runningCount: vm.jobs.filter { $0.status == "running" }.count,
                    statusMessage: vm.statusMessage
                )
            }
            .background(theme.canvas)
            .toolbar {
                ToolbarItem(placement: .automatic) {
                    Button {
                        Task { await vm.refreshAll() }
                    } label: {
                        Label(AppStrings.t("Refresh", tr: "Yenile"), systemImage: "arrow.clockwise")
                    }
                    .keyboardShortcut("r", modifiers: .command)
                    .disabled(vm.isLoading)
                    .accessibilityLabel("Refresh workspace")
                }
            }
        }
        .environment(\.theme, theme)
        .preferredColorScheme(activeAppearance.colorScheme)
        .frame(minWidth: 1000, minHeight: 680)
        .onAppear {
            let managedPy = "\(NSHomeDirectory())/Library/Application Support/MyGent/backend/.venv/bin/python"
            if !vm.isConnected && !FileManager.default.isExecutableFile(atPath: managedPy) {
                selection = .setup
            }
        }
        .onDisappear { backend.stop() }
        .confirmationDialog(
            AppStrings.t("Delete asset?", tr: "Görsel silinsin mi?"),
            isPresented: Binding(get: { pendingDeleteAsset != nil }, set: { if !$0 { pendingDeleteAsset = nil } })
        ) {
            if let a = pendingDeleteAsset {
                Button(AppStrings.t("Delete", tr: "Sil"), role: .destructive) {
                    Task { await vm.deleteAsset(a.id) }
                    pendingDeleteAsset = nil
                }
            }
            Button(AppStrings.t("Cancel", tr: "İptal"), role: .cancel) { pendingDeleteAsset = nil }
        }
        .confirmationDialog(
            AppStrings.t("Delete workflow run?", tr: "İş akışı kaydı silinsin mi?"),
            isPresented: Binding(get: { pendingDeleteWorkflow != nil }, set: { if !$0 { pendingDeleteWorkflow = nil } })
        ) {
            if let w = pendingDeleteWorkflow {
                Button(AppStrings.t("Delete", tr: "Sil"), role: .destructive) {
                    Task { await vm.deleteWorkflow(w.id) }
                    pendingDeleteWorkflow = nil
                }
            }
            Button(AppStrings.t("Cancel", tr: "İptal"), role: .cancel) { pendingDeleteWorkflow = nil }
        }
        .confirmationDialog(
            AppStrings.t("Delete character?", tr: "Karakter silinsin mi?"),
            isPresented: Binding(get: { pendingDeleteCharacter != nil }, set: { if !$0 { pendingDeleteCharacter = nil } })
        ) {
            if let c = pendingDeleteCharacter {
                Button(AppStrings.t("Delete", tr: "Sil"), role: .destructive) {
                    Task { await vm.deleteCharacter(c.id) }
                    pendingDeleteCharacter = nil
                }
            }
            Button(AppStrings.t("Cancel", tr: "İptal"), role: .cancel) { pendingDeleteCharacter = nil }
        }
    }

    private func sidebarRow(_ section: SidebarSection) -> some View {
        Label(section.title, systemImage: section.symbol)
            .font(AppTypography.body)
            .tag(section)
    }

    @ViewBuilder
    private var detailView: some View {
        switch selection ?? .overview {
        case .overview:
            OverviewWorkspaceView(vm: vm) { selection = $0 }
        case .projects:
            ProjectsWorkspaceView(vm: vm)
        case .characters:
            charactersView
        case .studio:
            imageStudioView
        case .production:
            productionView
        case .agents:
            AgentStudioView(vm: vm)
        case .workflows:
            VisualWorkflowStudioView(vm: vm)
        case .enhancement:
            EnhancementStudioView(vm: vm)
        case .audio:
            AudioStudioView(vm: vm)
        case .video:
            VideoStudioView(vm: vm)
        case .datasets:
            DatasetTrainingStudioView(vm: vm)
        case .quality:
            QualityLabView(vm: vm)
        case .models:
            ModelHubView(vm: vm)
        case .assets:
            assetsView
        case .setup:
            FirstLaunchSetupView()
        case .settings:
            SettingsWorkspaceView(vm: vm, backend: backend, appearanceRaw: $appearanceRaw, languageRaw: $languageRaw)
        }
    }

    // MARK: - Image Studio
    private var imageStudioView: some View {
        VStack(spacing: 0) {
            WorkspaceHeader(
                AppStrings.t("Image Studio", tr: "Görsel Stüdyosu"),
                subtitle: AppStrings.t("Generate and edit images locally on Apple Silicon", tr: "Apple Silicon üzerinde yerel görsel üretimi ve düzenleme")
            ) {
                Button(fitZoom ? "100%" : AppStrings.t("Fit", tr: "Sığdır")) { fitZoom.toggle() }
                    .buttonStyle(.bordered)
            }
            HSplitView {
                VStack(spacing: 0) {
                    // Canvas
                    ZStack {
                        theme.canvas
                        if let img = vm.previewImage {
                            if fitZoom {
                                Image(nsImage: img).resizable().scaledToFit().cornerRadius(Radii.preview).padding(Spacing.lg)
                            } else {
                                ScrollView([.horizontal, .vertical]) {
                                    Image(nsImage: img).cornerRadius(Radii.preview).padding(Spacing.lg)
                                }
                            }
                        } else {
                            EmptyStateCard(
                                icon: "photo",
                                title: AppStrings.t("No Preview Selected", tr: "Önizleme Yok"),
                                message: AppStrings.t("Enter a prompt below and click Generate, or pick an asset from the filmstrip.", tr: "Aşağıya istem yazıp Üret'e tıklayın veya şeritten görsel seçin.")
                            )
                        }
                    }
                    .frame(maxWidth: .infinity, maxHeight: .infinity)

                    // Filmstrip
                    if !vm.assets.isEmpty {
                        ScrollView(.horizontal, showsIndicators: false) {
                            HStack(spacing: Spacing.sm) {
                                ForEach(vm.assets.prefix(12)) { a in
                                    Group {
                                        if let t = vm.thumbnails[a.id] {
                                            Image(nsImage: t).resizable().scaledToFill()
                                        } else {
                                            theme.elevated.task(id: a.id) { await vm.loadThumbnail(for: a.id) }
                                        }
                                    }
                                    .frame(width: 48, height: 48)
                                    .clipped()
                                    .cornerRadius(6)
                                    .overlay(RoundedRectangle(cornerRadius: 6).stroke(vm.selectedAssetID == a.id ? theme.accent : theme.border, lineWidth: 1.5))
                                    .onTapGesture {
                                        vm.selectedAssetID = a.id
                                        Task { await vm.loadPreview(for: a.id) }
                                    }
                                }
                            }
                            .padding(.horizontal, Spacing.md)
                            .padding(.vertical, Spacing.sm)
                        }
                        .background(theme.sidebar)
                    }

                    // Bottom Prompt Composer
                    HStack(alignment: .bottom, spacing: Spacing.sm) {
                        TextEditor(text: $vm.prompt)
                            .font(AppTypography.body)
                            .frame(height: 58)
                            .padding(4)
                            .background(theme.surface)
                            .overlay(RoundedRectangle(cornerRadius: Radii.control).stroke(theme.border))
                            .accessibilityLabel("Generation prompt")
                        Button {
                            Task { await vm.generateImage() }
                        } label: {
                            HStack(spacing: 6) {
                                if vm.isGenerating { ProgressView().controlSize(.small) }
                                Text(AppStrings.t("Generate", tr: "Üret"))
                            }
                            .frame(minWidth: 96)
                        }
                        .buttonStyle(.borderedProminent)
                        .tint(theme.accent)
                        .keyboardShortcut(.return, modifiers: .command)
                        .disabled(!vm.isConnected || vm.isGenerating)
                    }
                    .padding(Spacing.md)
                    .background(theme.surface)
                    .overlay(alignment: .top) { Rectangle().fill(theme.border).frame(height: 1) }
                }
                .frame(minWidth: 460)

                // Right Inspector
                ScrollView {
                    VStack(alignment: .leading, spacing: Spacing.md) {
                        InspectorSection(AppStrings.t("Parameters", tr: "Parametreler")) {
                            Picker(AppStrings.t("Model", tr: "Model"), selection: $vm.selectedModelID) {
                                ForEach(vm.models.filter { $0.capabilities.contains("text-to-image") }) { m in
                                    Text(m.id).tag(m.id)
                                }
                            }
                            HStack {
                                TextField("W", value: $vm.width, format: .number).textFieldStyle(.roundedBorder)
                                TextField("H", value: $vm.height, format: .number).textFieldStyle(.roundedBorder)
                            }
                            HStack {
                                TextField("Steps", value: $vm.steps, format: .number).textFieldStyle(.roundedBorder)
                                TextField("Seed", value: $vm.seed, format: .number).textFieldStyle(.roundedBorder)
                            }
                        }
                        InspectorSection(AppStrings.t("Queue", tr: "Kuyruk")) {
                            if vm.jobs.isEmpty {
                                Text(AppStrings.t("No jobs yet.", tr: "Henüz iş yok.")).font(AppTypography.secondary).foregroundStyle(theme.textMuted)
                            } else {
                                ForEach(vm.jobs.prefix(12)) { j in
                                    HStack {
                                        VStack(alignment: .leading, spacing: 2) {
                                            Text(String(j.id.prefix(8))).font(AppTypography.mono)
                                            StatusBadge(j.status.uppercased(), tone: j.status == "succeeded" ? .success : (j.status == "running" ? .accent : (j.status == "failed" ? .error : .neutral)))
                                        }
                                        Spacer()
                                        if j.status == "running" || j.status == "queued" {
                                            Button(AppStrings.t("Stop", tr: "Durdur")) { Task { await vm.cancelJob(j.id) } }
                                                .buttonStyle(.bordered)
                                        } else if let aid = j.assetID {
                                            Button(AppStrings.t("View", tr: "Aç")) { Task { await vm.loadPreview(for: aid) } }
                                                .buttonStyle(.bordered)
                                        }
                                    }
                                    .padding(.vertical, 2)
                                }
                            }
                        }
                    }
                    .padding(Spacing.md)
                }
                .frame(minWidth: 260, idealWidth: 300, maxWidth: 360)
                .background(theme.sidebar)
            }
        }
    }

    // MARK: - Production
    private var productionView: some View {
        VStack(spacing: 0) {
            WorkspaceHeader(
                AppStrings.t("Production", tr: "Üretim"),
                subtitle: AppStrings.t("Multi-agent campaign generation and review pipeline", tr: "Çok ajanlı kampanya üretimi ve inceleme hattı")
            )
            ScrollView {
                VStack(alignment: .leading, spacing: Spacing.lg) {
                    InspectorSection(AppStrings.t("Campaign Brief", tr: "Kampanya Özeti")) {
                        TextEditor(text: $vm.brief)
                            .font(AppTypography.body)
                            .frame(height: 80)
                            .overlay(RoundedRectangle(cornerRadius: Radii.control).stroke(theme.border))
                        HStack {
                            Stepper(AppStrings.t("Shots: \(vm.shotCount)", tr: "Kare: \(vm.shotCount)"), value: $vm.shotCount, in: 1...8)
                            Picker(AppStrings.t("Character", tr: "Karakter"), selection: $vm.selectedCharacterID) {
                                Text(AppStrings.t("None", tr: "Yok")).tag(String?.none)
                                ForEach(vm.characters) { c in Text(c.name).tag(Optional(c.id)) }
                            }
                            Button {
                                Task { await vm.runWorkflow() }
                            } label: {
                                HStack(spacing: 6) {
                                    if vm.isRunningWorkflow { ProgressView().controlSize(.small) }
                                    Text(AppStrings.t("Run Workflow", tr: "Çalıştır"))
                                }
                            }
                            .buttonStyle(.borderedProminent)
                            .tint(theme.accent)
                            .disabled(!vm.isConnected || vm.isRunningWorkflow)
                        }
                    }
                    InspectorSection(AppStrings.t("Runs", tr: "Çalışmalar")) {
                        if vm.workflows.isEmpty {
                            Text(AppStrings.t("No workflow runs yet.", tr: "Henüz çalışma yok.")).font(AppTypography.secondary).foregroundStyle(theme.textMuted)
                        } else {
                            ForEach(vm.workflows) { run in
                                HStack(alignment: .top) {
                                    VStack(alignment: .leading, spacing: 4) {
                                        Text(run.brief).font(AppTypography.body.weight(.medium))
                                        HStack(spacing: 6) {
                                            StatusBadge(run.status.uppercased(), tone: run.status == "running" ? .accent : (run.status == "awaiting_human_review" ? .success : .neutral))
                                            Text("retries \(run.retryCount)/\(run.maxRetries) · \(run.id.prefix(8))")
                                                .font(AppTypography.mono)
                                                .foregroundStyle(theme.textMuted)
                                        }
                                    }
                                    Spacer()
                                    if run.status == "running" || run.status == "planned" {
                                        Button(AppStrings.t("Stop", tr: "Durdur")) { Task { await vm.cancelWorkflow(run.id) } }
                                            .buttonStyle(.bordered)
                                    } else {
                                        Button(AppStrings.t("Delete", tr: "Sil"), role: .destructive) { pendingDeleteWorkflow = run }
                                            .buttonStyle(.borderless)
                                    }
                                }
                                .padding(.vertical, 4)
                            }
                        }
                    }
                }
                .padding(Spacing.xl)
            }
        }
    }

    // MARK: - Characters
    private var charactersView: some View {
        VStack(spacing: 0) {
            WorkspaceHeader(
                AppStrings.t("Characters", tr: "Karakterler"),
                subtitle: AppStrings.t("Synthetic profiles, reference galleries, and version history", tr: "Sentetik profiller, referans galerisi ve sürüm geçmişi")
            )
            HSplitView {
                VStack(spacing: 0) {
                    List(vm.characters, selection: $selectedCharID) { c in
                        VStack(alignment: .leading, spacing: 2) {
                            HStack {
                                Text(c.name).font(AppTypography.body.weight(.medium))
                                Spacer()
                                StatusBadge("SYNTHETIC", tone: .accent)
                            }
                            Text("\(c.referenceAssetIDs.count) refs").font(AppTypography.mono).foregroundStyle(theme.textMuted)
                        }
                        .tag(c.id)
                    }
                    Divider()
                    VStack(spacing: Spacing.xs) {
                        TextField(AppStrings.t("Name", tr: "Ad"), text: $newCharName).textFieldStyle(.roundedBorder)
                        TextField(AppStrings.t("Appearance", tr: "Görünüm"), text: $newCharAppearance).textFieldStyle(.roundedBorder)
                        TextField(AppStrings.t("Style", tr: "Stil"), text: $newCharStyle).textFieldStyle(.roundedBorder)
                        Button(AppStrings.t("Create Character", tr: "Karakter Oluştur")) {
                            Task {
                                await vm.createCharacter(name: newCharName, appearance: newCharAppearance, style: newCharStyle)
                                newCharName = ""; newCharAppearance = ""; newCharStyle = ""
                            }
                        }
                        .buttonStyle(.borderedProminent)
                        .tint(theme.accent)
                        .disabled(!vm.isConnected || newCharName.trimmingCharacters(in: .whitespaces).isEmpty)
                        .frame(maxWidth: .infinity, alignment: .trailing)
                    }
                    .padding(Spacing.sm)
                    .background(theme.surface)
                }
                .frame(minWidth: 250, maxWidth: 320)

                ScrollView {
                    if let c = vm.characters.first(where: { $0.id == selectedCharID }) ?? vm.characters.first {
                        VStack(alignment: .leading, spacing: Spacing.lg) {
                            HStack {
                                VStack(alignment: .leading) {
                                    Text(c.name).font(AppTypography.sectionTitle)
                                    Text(c.consentNote).font(AppTypography.metadata).foregroundStyle(theme.textMuted)
                                }
                                Spacer()
                                Button(AppStrings.t("Delete", tr: "Sil"), role: .destructive) { pendingDeleteCharacter = c }
                                    .buttonStyle(.bordered)
                            }
                            InspectorSection(AppStrings.t("Edit Profile", tr: "Profili Düzenle")) {
                                TextField(AppStrings.t("Name", tr: "Ad"), text: $editCharName).textFieldStyle(.roundedBorder)
                                TextField(AppStrings.t("Appearance", tr: "Görünüm"), text: $editCharAppearance).textFieldStyle(.roundedBorder)
                                TextField(AppStrings.t("Style", tr: "Stil"), text: $editCharStyle).textFieldStyle(.roundedBorder)
                                TextField(AppStrings.t("Change Note", tr: "Değişiklik Notu"), text: $editCharNote).textFieldStyle(.roundedBorder)
                                HStack {
                                    Button(AppStrings.t("Save Changes", tr: "Kaydet")) {
                                        Task {
                                            await vm.updateCharacter(
                                                id: c.id,
                                                name: editCharName,
                                                appearance: editCharAppearance,
                                                style: editCharStyle,
                                                note: editCharNote.isEmpty ? "profile updated" : editCharNote
                                            )
                                            editCharNote = ""
                                        }
                                    }
                                    .buttonStyle(.borderedProminent)
                                    .tint(theme.accent)
                                    .disabled(editCharName.trimmingCharacters(in: .whitespaces).isEmpty)
                                    Button(AppStrings.t("Revert", tr: "Geri Al")) {
                                        editCharName = c.name
                                        editCharAppearance = c.appearance
                                        editCharStyle = c.style
                                    }
                                    .buttonStyle(.bordered)
                                }
                            }
                            InspectorSection(AppStrings.t("Reference Images", tr: "Referans Görseller")) {
                                Text("Attached IDs: \(c.referenceAssetIDs.isEmpty ? "none" : c.referenceAssetIDs.map { String($0.prefix(8)) }.joined(separator: ", "))")
                                    .font(AppTypography.mono)
                                HStack {
                                    Picker(AppStrings.t("Asset", tr: "Görsel"), selection: $refAssetToAttach) {
                                        Text("—").tag(String?.none)
                                        ForEach(vm.assets) { a in Text("\(a.prompt.prefix(30)) (\(a.seed))").tag(Optional(a.id)) }
                                    }
                                    Button(AppStrings.t("Attach", tr: "Ekle")) {
                                        if let aid = refAssetToAttach {
                                            Task { await vm.attachCharacterReference(characterID: c.id, assetID: aid) }
                                        }
                                    }
                                    .disabled(refAssetToAttach == nil)
                                }
                            }
                            InspectorSection(AppStrings.t("Version History", tr: "Sürüm Geçmişi")) {
                                let vs = vm.characterVersions[c.id] ?? []
                                if vs.isEmpty {
                                    Text(AppStrings.t("No prior versions recorded yet.", tr: "Önceki sürüm kaydı yok.")).font(AppTypography.secondary).foregroundStyle(theme.textMuted)
                                } else {
                                    ForEach(vs) { v in
                                        Text("v\(v.version) · \(v.changeNote) · \(v.style)").font(AppTypography.mono)
                                    }
                                }
                            }
                        }
                        .padding(Spacing.xl)
                        .task(id: c.id) {
                            editCharName = c.name
                            editCharAppearance = c.appearance
                            editCharStyle = c.style
                            await vm.loadCharacterVersions(c.id)
                        }
                    } else {
                        EmptyStateCard(
                            icon: "person.crop.rectangle",
                            title: AppStrings.t("No Character Selected", tr: "Karakter Seçilmedi"),
                            message: AppStrings.t("Create a synthetic fictional profile to manage references and versions.", tr: "Referans ve sürümleri yönetmek için sentetik karakter oluşturun.")
                        )
                    }
                }
            }
        }
    }

    // MARK: - Assets
    private var filteredAssets: [AssetRecord] {
        if assetSearch.trimmingCharacters(in: .whitespaces).isEmpty { return vm.assets }
        return vm.assets.filter { $0.prompt.localizedCaseInsensitiveContains(assetSearch) || $0.modelID.localizedCaseInsensitiveContains(assetSearch) }
    }

    private var assetsView: some View {
        VStack(spacing: 0) {
            WorkspaceHeader(
                AppStrings.t("Assets", tr: "Görseller"),
                subtitle: AppStrings.t("Browse, inspect provenance, and enforce export policy", tr: "Önizleme, köken doğrulama ve dışa aktarım politikası")
            ) {
                TextField(AppStrings.t("Filter prompt or model…", tr: "İstem veya model ara…"), text: $assetSearch)
                    .textFieldStyle(.roundedBorder)
                    .frame(width: 220)
            }
            HSplitView {
                ScrollView {
                    if filteredAssets.isEmpty {
                        EmptyStateCard(
                            icon: "photo.on.rectangle",
                            title: AppStrings.t("No Assets Found", tr: "Görsel Bulunamadı"),
                            message: AppStrings.t("Generated assets appear here with full provenance.", tr: "Üretilen görseller köken bilgileriyle burada listelenir.")
                        )
                    } else {
                        LazyVGrid(columns: [GridItem(.adaptive(minimum: 165), spacing: Spacing.md)], spacing: Spacing.md) {
                            ForEach(filteredAssets) { asset in
                                let isSel = vm.selectedAssetID == asset.id
                                VStack(alignment: .leading, spacing: 6) {
                                    ZStack(alignment: .topTrailing) {
                                        if let img = vm.thumbnails[asset.id] {
                                            Image(nsImage: img).resizable().aspectRatio(1, contentMode: .fill).clipped()
                                        } else {
                                            Rectangle().fill(theme.elevated).aspectRatio(1, contentMode: .fit)
                                                .overlay(ProgressView().controlSize(.small))
                                                .task(id: asset.id) { await vm.loadThumbnail(for: asset.id) }
                                        }
                                        if asset.approved {
                                            StatusBadge("APPROVED", tone: .success).padding(6)
                                        }
                                    }
                                    .cornerRadius(6)
                                    Text(asset.prompt).font(AppTypography.metadata).lineLimit(2)
                                    Text("\(asset.width)×\(asset.height) · seed \(asset.seed)").font(AppTypography.mono).foregroundStyle(theme.textMuted)
                                }
                                .padding(Spacing.sm)
                                .background(isSel ? theme.elevated : theme.surface)
                                .overlay(RoundedRectangle(cornerRadius: Radii.panel).stroke(isSel ? theme.accent : theme.border, lineWidth: isSel ? 1.5 : 1))
                                .cornerRadius(Radii.panel)
                                .onTapGesture {
                                    vm.selectedAssetID = asset.id
                                    Task { await vm.loadReviews(for: asset.id) }
                                }
                            }
                        }
                        .padding(Spacing.lg)
                    }
                }
                .frame(minWidth: 420)

                ScrollView {
                    if let asset = vm.assets.first(where: { $0.id == vm.selectedAssetID }) ?? filteredAssets.first {
                        VStack(alignment: .leading, spacing: Spacing.md) {
                            if let img = vm.thumbnails[asset.id] {
                                Image(nsImage: img).resizable().scaledToFit().cornerRadius(Radii.preview)
                            }
                            InspectorSection(AppStrings.t("Provenance", tr: "Köken")) {
                                Text(asset.prompt).font(AppTypography.body)
                                Text("Model: \(asset.modelID) (\(asset.commercialStatus))").font(AppTypography.mono).foregroundStyle(theme.textSecondary)
                                Text("SHA-256: \(asset.sha256.prefix(18))…").font(AppTypography.mono).foregroundStyle(theme.textMuted)
                                if asset.commercialStatus != "allowed" {
                                    StatusBadge(AppStrings.t("RESEARCH-ONLY · COMMERCIAL BLOCKED", tr: "TİCARİ DIŞA AKTARIM ENGELLİ"), tone: .warning)
                                }
                            }
                            InspectorSection(AppStrings.t("Export & Approval", tr: "Dışa Aktarım ve Onay")) {
                                HStack {
                                    Button(AppStrings.t("Internal Export", tr: "Dahili")) { Task { await vm.exportAsset(asset, mode: "internal") } }
                                        .buttonStyle(.bordered)
                                    Button(AppStrings.t("Commercial Export", tr: "Ticari")) { Task { await vm.exportAsset(asset, mode: "commercial") } }
                                        .buttonStyle(.borderedProminent)
                                        .tint(theme.accent)
                                        .disabled(asset.commercialStatus != "allowed")
                                }
                                HStack {
                                    Button(AppStrings.t("Approve", tr: "Onayla")) { Task { await vm.approveAsset(asset.id, commercialExport: false) } }
                                        .buttonStyle(.bordered)
                                    Spacer()
                                    Button(AppStrings.t("Delete", tr: "Sil"), role: .destructive) { pendingDeleteAsset = asset }
                                        .buttonStyle(.borderless)
                                }
                            }
                            InspectorSection(AppStrings.t("Edit (FLUX.2 Klein 4B)", tr: "Düzenle (FLUX.2 Klein 4B)")) {
                                TextField(AppStrings.t("Describe change…", tr: "Değişikliği yazın…"), text: $editPrompt).textFieldStyle(.roundedBorder)
                                Button(AppStrings.t("Queue Edit", tr: "Düzenleme Ekle")) {
                                    Task { await vm.editAsset(asset, editPrompt: editPrompt); editPrompt = "" }
                                }
                                .buttonStyle(.bordered)
                                .disabled(vm.isGenerating || editPrompt.trimmingCharacters(in: .whitespaces).isEmpty)
                            }
                        }
                        .padding(Spacing.md)
                    } else {
                        EmptyStateCard(
                            icon: "sidebar.right",
                            title: AppStrings.t("No Selection", tr: "Seçim Yok"),
                            message: AppStrings.t("Select an asset from the grid to inspect metadata and export options.", tr: "Ayrıntıları görmek için bir görsel seçin.")
                        )
                    }
                }
                .frame(minWidth: 260, idealWidth: 300, maxWidth: 360)
                .background(theme.sidebar)
            }
        }
    }
}
