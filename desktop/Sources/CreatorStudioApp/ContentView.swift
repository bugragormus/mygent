import AppKit
import SwiftUI
import UniformTypeIdentifiers

public enum SidebarSection: String, CaseIterable, Identifiable {
    case overview
    case projects
    case campaigns
    case characters
    case products
    case assets
    // Advanced / Tools
    case studio
    case production
    case enhancement
    case audio
    case video
    case quality
    case agents
    case workflows
    case datasets
    case models
    case setup
    case settings

    public var id: String { rawValue }

    var title: String {
        switch self {
        case .overview: return AppStrings.t("Home", tr: "Ana Sayfa")
        case .projects: return AppStrings.t("Projects", tr: "Projeler")
        case .campaigns: return AppStrings.t("Campaigns", tr: "Kampanyalar")
        case .characters: return AppStrings.t("Characters", tr: "Karakterler")
        case .products: return AppStrings.t("Products", tr: "Ürünler")
        case .assets: return AppStrings.t("Library", tr: "Kütüphane")
        case .studio: return AppStrings.t("Image Studio", tr: "Görsel Stüdyosu")
        case .production: return AppStrings.t("Legacy Production", tr: "Eski Üretim")
        case .agents: return AppStrings.t("Agent Studio", tr: "Ajan Stüdyosu")
        case .workflows: return AppStrings.t("Workflows", tr: "İş Akışları")
        case .enhancement: return AppStrings.t("Enhancement", tr: "İyileştirme")
        case .audio: return AppStrings.t("Audio Studio", tr: "Ses Stüdyosu")
        case .video: return AppStrings.t("Video Studio", tr: "Video Stüdyosu")
        case .datasets: return AppStrings.t("Datasets & LoRA", tr: "Veri Seti & LoRA")
        case .quality: return AppStrings.t("Quality Lab", tr: "Kalite Lab")
        case .models: return AppStrings.t("Model Hub", tr: "Model Merkezi")
        case .setup: return AppStrings.t("Runtime Setup", tr: "Kurulum")
        case .settings: return AppStrings.t("Settings", tr: "Ayarlar")
        }
    }

    var symbol: String {
        switch self {
        case .overview: return "house"
        case .projects: return "folder"
        case .campaigns: return "rectangle.stack.badge.play"
        case .characters: return "person.crop.rectangle"
        case .products: return "cube.box"
        case .assets: return "square.grid.2x2"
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
    @State private var showAssetRefPicker: Bool = false
    @State private var isRefDropTargeted: Bool = false
    @State private var isAssetDropTargeted: Bool = false
    @State private var refPreset: String = "full"
    @State private var activeRefJobIDs: [String] = []
    @State private var activeRefCharID: String?
    @State private var refStatusText: String?
    @State private var availableVoices: [VoiceProfileDTO] = []
    @State private var assignedVoiceID: String = ""
    @State private var voiceStatusText: String?
    @State private var showAdvancedStudios: Bool = false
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
                Section(AppStrings.t("Creative", tr: "Yaratıcı")) {
                    sidebarRow(.overview)
                    sidebarRow(.projects)
                    sidebarRow(.campaigns)
                    sidebarRow(.characters)
                    sidebarRow(.products)
                    sidebarRow(.assets)
                }
                Section(isExpanded: $showAdvancedStudios) {
                    sidebarRow(.studio)
                    sidebarRow(.enhancement)
                    sidebarRow(.audio)
                    sidebarRow(.video)
                    sidebarRow(.quality)
                    sidebarRow(.agents)
                    sidebarRow(.workflows)
                    sidebarRow(.datasets)
                    sidebarRow(.models)
                } header: {
                    Text(AppStrings.t("Advanced Studios", tr: "Gelişmiş Stüdyolar"))
                }
                Section {
                    sidebarRow(.setup)
                    sidebarRow(.settings)
                }
            }
            .listStyle(.sidebar)
            .navigationSplitViewColumnWidth(min: 200, ideal: 224, max: 270)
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
        .task {
            await autoStartBackendIfNeeded()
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

    private func probeHealth() async -> Bool {
        guard let url = URL(string: vm.serverURL)?.appendingPathComponent("health") else { return false }
        var req = URLRequest(url: url)
        req.timeoutInterval = 1.5
        guard let (_, resp) = try? await URLSession.shared.data(for: req),
              let http = resp as? HTTPURLResponse else { return false }
        return http.statusCode == 200
    }

    private func autoStartBackendIfNeeded() async {
        // Fast unauthenticated probe first (avoids error banner flash if already running).
        if await probeHealth() {
            await vm.refreshAll()
            return
        }

        let managedPy = "\(NSHomeDirectory())/Library/Application Support/MyGent/backend/.venv/bin/python"
        guard FileManager.default.isExecutableFile(atPath: managedPy) else {
            selection = .setup
            return
        }

        // Ensure a persistent session token exists before launching managed backend.
        if vm.sessionToken.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
            let bytes = (0..<24).map { _ in UInt8.random(in: 0...255) }
            vm.sessionToken = bytes.map { String(format: "%02x", $0) }.joined()
            vm.saveTokenToKeychain()
        }
        backend.startIfNeeded(repoRoot: "", token: vm.sessionToken)

        // Poll /health quickly while FastAPI initializes.
        for _ in 0..<30 {
            try? await Task.sleep(nanoseconds: 400_000_000)
            if await probeHealth() {
                await vm.refreshAll()
                return
            }
        }
        await vm.refreshAll()
    }

    private func sidebarRow(_ section: SidebarSection) -> some View {
        HStack(spacing: 8) {
            Image(systemName: section.symbol)
                .font(.system(size: 13))
                .frame(width: 18, alignment: .center)
            Text(section.title)
                .font(AppTypography.body)
                .lineLimit(1)
        }
        .tag(section)
    }

    @ViewBuilder
    private var detailView: some View {
        switch selection ?? .overview {
        case .overview:
            OverviewWorkspaceView(vm: vm) { selection = $0 }
        case .projects:
            ProjectsWorkspaceView(vm: vm)
        case .campaigns:
            CampaignsStudioView(vm: vm)
        case .characters:
            charactersView
        case .products:
            ProductsStudioView(vm: vm)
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
                if let selID = vm.selectedAssetID,
                   let selAsset = vm.assets.first(where: { $0.id == selID }) {
                    Button(role: .destructive) {
                        pendingDeleteAsset = selAsset
                    } label: {
                        Label(AppStrings.t("Delete Permanently", tr: "Kalıcı Sil"), systemImage: "trash")
                    }
                    .buttonStyle(.bordered)
                }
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
                                    .contextMenu {
                                        Button(role: .destructive) {
                                            pendingDeleteAsset = a
                                        } label: {
                                            Label(AppStrings.t("Delete Permanently", tr: "Kalıcı Sil"), systemImage: "trash")
                                        }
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
                        InspectorSection(AppStrings.t("Mode & Character", tr: "Mod ve Karakter")) {
                            Picker(AppStrings.t("Mode", tr: "Mod"), selection: $vm.studioMode) {
                                Text(AppStrings.t("Text-to-Image", tr: "Metinden Görsel")).tag("t2i")
                                Text(AppStrings.t("Character Ref", tr: "Karakter Referansı")).tag("character")
                            }
                            .pickerStyle(.segmented)

                            Picker(AppStrings.t("Character", tr: "Karakter"), selection: $vm.studioCharacterID) {
                                Text(AppStrings.t("None", tr: "Yok")).tag(String?.none)
                                ForEach(vm.characters) { c in
                                    Text("\(c.name) (\(c.referenceAssetIDs.count) ref)").tag(Optional(c.id))
                                }
                            }

                            if let cid = vm.studioCharacterID, let c = vm.characters.first(where: { $0.id == cid }) {
                                if c.referenceAssetIDs.isEmpty {
                                    StatusBadge(AppStrings.t("NO REFERENCES ATTACHED", tr: "REFERANS EKLENMEMİŞ"), tone: .warning)
                                } else {
                                    Text(
                                        AppStrings.t(
                                            "\(min(c.referenceAssetIDs.count, 4)) reference image(s) active",
                                            tr: "\(min(c.referenceAssetIDs.count, 4)) referans görsel etkin"
                                        )
                                    )
                                    .font(AppTypography.metadata)
                                    .foregroundStyle(theme.accent)

                                    if vm.studioMode == "character",
                                       let m = vm.models.first(where: { $0.id == vm.selectedModelID }),
                                       !m.capabilities.contains("image-edit") {
                                        VStack(alignment: .leading, spacing: 6) {
                                            StatusBadge(AppStrings.t("REQUIRES FLUX.2 KLEIN 4B", tr: "FLUX.2 KLEIN 4B GEREKİR"), tone: .warning)
                                            Button(AppStrings.t("Switch to FLUX.2 Klein 4B", tr: "FLUX.2 Klein 4B'ye Geç")) {
                                                vm.selectedModelID = "flux2-klein-4b-q4"
                                            }
                                            .buttonStyle(.bordered)
                                        }
                                    }
                                }
                            } else if vm.studioMode == "character" {
                                Text(AppStrings.t("Select a character to attach its reference images.", tr: "Referans görsellerini bağlamak için bir karakter seçin."))
                                    .font(AppTypography.metadata)
                                    .foregroundStyle(theme.textMuted)
                            }
                        }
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
                                HStack {
                                    Text(
                                        c.referenceAssetIDs.count == 1
                                            ? AppStrings.t("1 reference", tr: "1 referans")
                                            : AppStrings.t("\(c.referenceAssetIDs.count) references", tr: "\(c.referenceAssetIDs.count) referans")
                                    )
                                    .font(AppTypography.secondary)
                                    .foregroundStyle(theme.textMuted)
                                    Spacer()
                                }

                                let refColumns = [GridItem(.adaptive(minimum: 130, maximum: 180), spacing: Spacing.md)]
                                LazyVGrid(columns: refColumns, spacing: Spacing.md) {
                                    ForEach(c.referenceAssetIDs, id: \.self) { aid in
                                        let refAsset = vm.assets.first(where: { $0.id == aid })
                                        let label = refAsset?.prompt ?? String(aid.prefix(8))
                                        VStack(spacing: 6) {
                                            ZStack {
                                                theme.canvas
                                                if let img = vm.thumbnails[aid] {
                                                    Image(nsImage: img)
                                                        .resizable()
                                                        .scaledToFill()
                                                } else {
                                                    VStack(spacing: 6) {
                                                        Image(systemName: "person")
                                                            .font(.system(size: 20, weight: .light))
                                                            .foregroundStyle(theme.textMuted)
                                                    }
                                                    .task(id: aid) { await vm.loadThumbnail(for: aid) }
                                                }
                                            }
                                            .frame(height: 112)
                                            .clipped()
                                            .cornerRadius(Radii.control)

                                            Text(label)
                                                .font(AppTypography.mono)
                                                .foregroundStyle(theme.textSecondary)
                                                .lineLimit(1)
                                                .truncationMode(.middle)
                                            HStack(spacing: 4) {
                                                Button(AppStrings.t("Primary", tr: "Ana")) {
                                                    Task {
                                                        guard let base = URL(string: vm.serverURL) else { return }
                                                        var req = URLRequest(url: base.appendingPathComponent("characters/\(c.id)/approve-identity"))
                                                        req.httpMethod = "POST"
                                                        req.setValue("Bearer \(vm.sessionToken)", forHTTPHeaderField: "Authorization")
                                                        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
                                                        req.httpBody = try? JSONSerialization.data(withJSONObject: ["asset_id": aid])
                                                        _ = try? await URLSession.shared.data(for: req)
                                                        await vm.refreshAll()
                                                    }
                                                }
                                                .buttonStyle(.borderless)
                                                .font(AppTypography.metadata)
                                                Spacer()
                                                Button(AppStrings.t("Remove", tr: "Kaldır"), role: .destructive) {
                                                    Task {
                                                        guard let base = URL(string: vm.serverURL) else { return }
                                                        var req = URLRequest(url: base.appendingPathComponent("characters/\(c.id)/references/\(aid)"))
                                                        req.httpMethod = "DELETE"
                                                        req.setValue("Bearer \(vm.sessionToken)", forHTTPHeaderField: "Authorization")
                                                        _ = try? await URLSession.shared.data(for: req)
                                                        await vm.refreshAll()
                                                    }
                                                }
                                                .buttonStyle(.borderless)
                                                .font(AppTypography.metadata)
                                            }
                                        }
                                        .padding(6)
                                        .background(theme.elevated)
                                        .overlay(
                                            RoundedRectangle(cornerRadius: Radii.panel)
                                                .stroke(theme.border, lineWidth: 1)
                                        )
                                        .cornerRadius(Radii.panel)
                                    }

                                    Button {
                                        if let urls = pickImportFiles(allowedTypes: [.png, .jpeg, .webP]) {
                                            Task {
                                                _ = await vm.importLocalAssets(
                                                    urls: urls,
                                                    characterID: c.id,
                                                    attachAsReference: true
                                                )
                                            }
                                        }
                                    } label: {
                                        VStack(spacing: 8) {
                                            Image(systemName: "plus")
                                                .font(.system(size: 18, weight: .semibold))
                                                .foregroundStyle(theme.accent)
                                            Text(AppStrings.t("Add from File", tr: "Dosyadan Ekle"))
                                                .font(AppTypography.secondary)
                                                .foregroundStyle(theme.textPrimary)
                                        }
                                        .frame(maxWidth: .infinity)
                                        .frame(height: 140)
                                        .background(theme.elevated.opacity(0.6))
                                        .overlay(
                                            RoundedRectangle(cornerRadius: Radii.panel)
                                                .strokeBorder(
                                                    theme.accent.opacity(0.75),
                                                    style: StrokeStyle(lineWidth: 1.25, dash: [5, 4])
                                                )
                                        )
                                        .cornerRadius(Radii.panel)
                                    }
                                    .buttonStyle(.plain)
                                }

                                VStack(spacing: 6) {
                                    Image(systemName: "icloud.and.arrow.up")
                                        .font(.system(size: 18))
                                        .foregroundStyle(isRefDropTargeted ? theme.accent : theme.textSecondary)
                                    Text(AppStrings.t("Drag & drop reference images", tr: "Referans görselleri sürükleyip bırakın"))
                                        .font(AppTypography.secondary.weight(.semibold))
                                        .foregroundStyle(theme.textPrimary)
                                    Text("PNG, JPG, WebP")
                                        .font(AppTypography.metadata)
                                        .foregroundStyle(theme.textMuted)
                                }
                                .frame(maxWidth: .infinity)
                                .padding(.vertical, Spacing.md)
                                .background(isRefDropTargeted ? theme.accent.opacity(0.10) : theme.canvas.opacity(0.5))
                                .overlay(
                                    RoundedRectangle(cornerRadius: Radii.panel)
                                        .stroke(isRefDropTargeted ? theme.accent : theme.border, lineWidth: isRefDropTargeted ? 1.5 : 1)
                                )
                                .cornerRadius(Radii.panel)
                                .onDrop(of: [UTType.fileURL], isTargeted: $isRefDropTargeted) { providers in
                                    handleDroppedFileURLs(providers) { urls in
                                        Task {
                                            _ = await vm.importLocalAssets(
                                                urls: urls,
                                                characterID: c.id,
                                                attachAsReference: true
                                            )
                                        }
                                    }
                                }

                                HStack(spacing: Spacing.md) {
                                    Button {
                                        if let urls = pickImportFiles(allowedTypes: [.png, .jpeg, .webP]) {
                                            Task {
                                                _ = await vm.importLocalAssets(
                                                    urls: urls,
                                                    characterID: c.id,
                                                    attachAsReference: true
                                                )
                                            }
                                        }
                                    } label: {
                                        Label(AppStrings.t("Choose from Files", tr: "Dosyadan Seç"), systemImage: "folder")
                                    }
                                    .buttonStyle(.borderless)

                                    Text("·").foregroundStyle(theme.textMuted)

                                    Button {
                                        showAssetRefPicker.toggle()
                                    } label: {
                                        Label(AppStrings.t("Choose from Assets", tr: "Görsellerden Seç"), systemImage: "photo.on.rectangle")
                                    }
                                    .buttonStyle(.borderless)

                                    Text("·").foregroundStyle(theme.textMuted)

                                    Button {
                                        Task {
                                            guard let base = URL(string: vm.serverURL) else { return }
                                            var req = URLRequest(url: base.appendingPathComponent("characters/generate-candidates"))
                                            req.httpMethod = "POST"
                                            req.setValue("Bearer \(vm.sessionToken)", forHTTPHeaderField: "Authorization")
                                            req.setValue("application/json", forHTTPHeaderField: "Content-Type")
                                            let p = "\(c.appearance). \(c.style)".trimmingCharacters(in: .whitespacesAndNewlines)
                                            req.httpBody = try? JSONSerialization.data(withJSONObject: [
                                                "prompt": p.isEmpty ? c.name : p,
                                                "count": 2,
                                                "character_id": c.id,
                                            ])
                                            _ = try? await URLSession.shared.data(for: req)
                                            await vm.refreshAll()
                                        }
                                    } label: {
                                        Label(AppStrings.t("Generate Candidates", tr: "Aday Üret"), systemImage: "sparkles")
                                    }
                                    .buttonStyle(.borderless)

                                    if !c.referenceAssetIDs.isEmpty {
                                        Text("·").foregroundStyle(theme.textMuted)
                                        Picker("", selection: $refPreset) {
                                            Text(AppStrings.t("Portraits (5)", tr: "Portreler (5)")).tag("portraits")
                                            Text(AppStrings.t("Waist-up (6)", tr: "Bel Üstü (6)")).tag("medium")
                                            Text(AppStrings.t("Full Body (4)", tr: "Tam Boy (4)")).tag("fullbody")
                                            Text(AppStrings.t("Full Set (15)", tr: "Tam Set (15)")).tag("full")
                                        }
                                        .labelsHidden()
                                        .frame(width: 118)
                                        Button {
                                            Task { await startReferenceAngleGeneration(for: c) }
                                        } label: {
                                            Label(AppStrings.t("Generate Ref Views", tr: "Referans Açıları Üret"), systemImage: "person.2")
                                        }
                                        .buttonStyle(.borderless)
                                        .disabled(!activeRefJobIDs.isEmpty)
                                    }
                                }

                                if !activeRefJobIDs.isEmpty && activeRefCharID == c.id {
                                    HStack(spacing: Spacing.sm) {
                                        ProgressView().controlSize(.small)
                                        Text(refStatusText ?? AppStrings.t("Generating reference angles…", tr: "Referans açıları üretiliyor…"))
                                            .font(AppTypography.secondary)
                                            .foregroundStyle(theme.textPrimary)
                                        Spacer()
                                        Button(AppStrings.t("Cancel Batch", tr: "Üretimi İptal Et"), role: .destructive) {
                                            Task { await cancelActiveReferenceJobs() }
                                        }
                                        .buttonStyle(.bordered)
                                        .controlSize(.small)
                                    }
                                    .padding(10)
                                    .background(theme.accent.opacity(0.10))
                                    .overlay(RoundedRectangle(cornerRadius: Radii.control).stroke(theme.accent.opacity(0.35), lineWidth: 1))
                                    .cornerRadius(Radii.control)
                                    .task(id: activeRefJobIDs.count) {
                                        await pollActiveReferenceJobs()
                                    }
                                } else if let msg = refStatusText, activeRefCharID == c.id {
                                    Text(msg)
                                        .font(AppTypography.metadata)
                                        .foregroundStyle(theme.textSecondary)
                                }

                                let charCandidates = vm.assets.filter { a in
                                    let low = a.relativePath.lowercased()
                                    return a.characterID == c.id
                                        && !c.referenceAssetIDs.contains(a.id)
                                        && !low.hasSuffix(".wav") && !low.hasSuffix(".mp3") && !low.hasSuffix(".mp4")
                                }
                                if !charCandidates.isEmpty {
                                    Text(AppStrings.t("Candidate Gallery", tr: "Aday Galerisi"))
                                        .font(AppTypography.metadata).foregroundStyle(theme.textMuted)
                                    LazyVGrid(columns: [GridItem(.adaptive(minimum: 110, maximum: 150), spacing: Spacing.sm)], spacing: Spacing.sm) {
                                        ForEach(charCandidates.prefix(8)) { a in
                                            VStack(spacing: 4) {
                                                Group {
                                                    if let img = vm.thumbnails[a.id] {
                                                        Image(nsImage: img).resizable().scaledToFill()
                                                    } else {
                                                        theme.canvas.task(id: a.id) { await vm.loadThumbnail(for: a.id) }
                                                    }
                                                }
                                                .frame(height: 92).clipped().cornerRadius(Radii.control)
                                                Button(AppStrings.t("Use Identity", tr: "Kimlik Yap")) {
                                                    Task {
                                                        guard let base = URL(string: vm.serverURL) else { return }
                                                        var req = URLRequest(url: base.appendingPathComponent("characters/\(c.id)/approve-identity"))
                                                        req.httpMethod = "POST"
                                                        req.setValue("Bearer \(vm.sessionToken)", forHTTPHeaderField: "Authorization")
                                                        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
                                                        req.httpBody = try? JSONSerialization.data(withJSONObject: ["asset_id": a.id])
                                                        _ = try? await URLSession.shared.data(for: req)
                                                        await vm.refreshAll()
                                                    }
                                                }
                                                .buttonStyle(.bordered).controlSize(.small)
                                            }
                                            .padding(4).background(theme.elevated).cornerRadius(Radii.panel)
                                        }
                                    }
                                }

                                if showAssetRefPicker {
                                    HStack {
                                        Picker(AppStrings.t("Asset", tr: "Görsel"), selection: $refAssetToAttach) {
                                            Text("—").tag(String?.none)
                                            ForEach(vm.assets.filter { !isNonImageAsset($0) }) { a in
                                                Text("\(a.prompt.prefix(32)) (\(a.seed))").tag(Optional(a.id))
                                            }
                                        }
                                        Button(AppStrings.t("Attach", tr: "Ekle")) {
                                            if let aid = refAssetToAttach {
                                                Task { await vm.attachCharacterReference(characterID: c.id, assetID: aid) }
                                            }
                                        }
                                        .disabled(refAssetToAttach == nil)
                                    }
                                }
                            }
                            InspectorSection(AppStrings.t("Character Voice", tr: "Karakter Sesi")) {
                                Text(AppStrings.t(
                                    "Assign a persistent voice profile so this character always sounds the same in campaigns and narration.",
                                    tr: "Bu karakterin kampanya ve seslendirmelerde hep aynı sesle konuşması için kalıcı bir ses profili atayın."
                                ))
                                .font(AppTypography.metadata)
                                .foregroundStyle(theme.textSecondary)

                                HStack {
                                    Picker(AppStrings.t("Voice Profile", tr: "Ses Profili"), selection: $assignedVoiceID) {
                                        Text(AppStrings.t("No voice assigned", tr: "Ses atanmadı")).tag("")
                                        ForEach(availableVoices) { vp in
                                            Text("\(vp.name) (\(vp.language.uppercased()) · \(vp.modelID))").tag(vp.id)
                                        }
                                    }
                                    .labelsHidden()
                                    Button(AppStrings.t("Save Voice", tr: "Sesi Kaydet")) {
                                        Task { await saveCharacterVoice(characterID: c.id) }
                                    }
                                    .buttonStyle(.borderedProminent)
                                    .tint(theme.accent)
                                    .disabled(!vm.isConnected)
                                }
                                HStack(spacing: 8) {
                                    Button {
                                        Task { await uploadReferenceVoiceForCharacter(c) }
                                    } label: {
                                        Label(AppStrings.t("Upload Reference Voice (WAV/MP3)…", tr: "Özel Referans Ses Yükle (WAV/MP3)…"), systemImage: "waveform.badge.plus")
                                    }
                                    .buttonStyle(.bordered)
                                    .disabled(!vm.isConnected)
                                    Text(AppStrings.t("Gives this character a unique voice in Chatterbox (TR/EN).", tr: "Bu karaktere Chatterbox'ta (TR/EN) kendine özgü bir ses verir."))
                                        .font(AppTypography.metadata)
                                        .foregroundStyle(theme.textMuted)
                                }
                                if let vmsg = voiceStatusText {
                                    Text(vmsg)
                                        .font(AppTypography.metadata)
                                        .foregroundStyle(theme.success)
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
                            await loadCharacterVoiceData(characterID: c.id)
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
                subtitle: AppStrings.t("Browse, import, inspect provenance, and enforce export policy", tr: "Önizleme, içe aktarma, köken doğrulama ve dışa aktarım politikası")
            ) {
                HStack(spacing: Spacing.sm) {
                    Button {
                        if let urls = pickImportFiles(allowedTypes: [.png, .jpeg, .webP, .wav, .mp3, .mpeg4Movie]) {
                            Task { _ = await vm.importLocalAssets(urls: urls) }
                        }
                    } label: {
                        Label(AppStrings.t("Import File…", tr: "Dosya İçe Aktar…"), systemImage: "square.and.arrow.down")
                    }
                    .buttonStyle(.borderedProminent)
                    .tint(theme.accent)

                    TextField(AppStrings.t("Filter prompt or model…", tr: "İstem veya model ara…"), text: $assetSearch)
                        .textFieldStyle(.roundedBorder)
                        .frame(width: 220)
                }
            }
            HSplitView {
                ScrollView {
                    if filteredAssets.isEmpty {
                        EmptyStateCard(
                            icon: "photo.on.rectangle",
                            title: AppStrings.t("No Assets Found", tr: "Görsel Bulunamadı"),
                            message: AppStrings.t("Generate or drag & drop PNG, JPG, WebP, WAV, MP3, or MP4 files here.", tr: "Üretin veya PNG, JPG, WebP, WAV, MP3, MP4 dosyalarını buraya sürükleyip bırakın.")
                        )
                    } else {
                        LazyVGrid(columns: [GridItem(.adaptive(minimum: 165), spacing: Spacing.md)], spacing: Spacing.md) {
                            ForEach(filteredAssets) { asset in
                                let isSel = vm.selectedAssetID == asset.id
                                VStack(alignment: .leading, spacing: 6) {
                                    ZStack(alignment: .topTrailing) {
                                        if isAudioAsset(asset) {
                                            Rectangle().fill(theme.elevated).aspectRatio(1, contentMode: .fit)
                                                .overlay(
                                                    VStack(spacing: 6) {
                                                        Image(systemName: "waveform").font(.system(size: 24)).foregroundStyle(theme.accent)
                                                        Text(asset.relativePath.split(separator: ".").last.map(String.init)?.uppercased() ?? "AUDIO")
                                                            .font(AppTypography.mono).foregroundStyle(theme.textMuted)
                                                    }
                                                )
                                        } else if isVideoAsset(asset) {
                                            Rectangle().fill(theme.elevated).aspectRatio(1, contentMode: .fit)
                                                .overlay(
                                                    VStack(spacing: 6) {
                                                        Image(systemName: "film").font(.system(size: 24)).foregroundStyle(theme.accent)
                                                        Text("MP4").font(AppTypography.mono).foregroundStyle(theme.textMuted)
                                                    }
                                                )
                                        } else if let img = vm.thumbnails[asset.id] {
                                            Image(nsImage: img).resizable().aspectRatio(1, contentMode: .fill).clipped()
                                        } else {
                                            Rectangle().fill(theme.elevated).aspectRatio(1, contentMode: .fit)
                                                .overlay(ProgressView().controlSize(.small))
                                                .task(id: asset.id) { await vm.loadThumbnail(for: asset.id) }
                                        }
                                        HStack(spacing: 4) {
                                            if asset.modelID == "local-import" {
                                                StatusBadge(AppStrings.t("IMPORTED", tr: "İÇE AKTARILDI"), tone: .neutral)
                                            }
                                            if asset.approved {
                                                StatusBadge("APPROVED", tone: .success)
                                            }
                                        }
                                        .padding(6)
                                    }
                                    .cornerRadius(6)
                                    Text(asset.prompt).font(AppTypography.metadata).lineLimit(2)
                                    if isNonImageAsset(asset) {
                                        Text("\(asset.byteSize / 1024) KB · \(asset.commercialStatus)").font(AppTypography.mono).foregroundStyle(theme.textMuted)
                                    } else {
                                        Text("\(asset.width)×\(asset.height) · seed \(asset.seed)").font(AppTypography.mono).foregroundStyle(theme.textMuted)
                                    }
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
                .overlay(
                    RoundedRectangle(cornerRadius: Radii.panel)
                        .stroke(theme.accent, lineWidth: isAssetDropTargeted ? 2 : 0)
                        .padding(6)
                )
                .onDrop(of: [UTType.fileURL], isTargeted: $isAssetDropTargeted) { providers in
                    handleDroppedFileURLs(providers) { urls in
                        Task { _ = await vm.importLocalAssets(urls: urls) }
                    }
                }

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

    private func isAudioAsset(_ asset: AssetRecord) -> Bool {
        let lower = asset.relativePath.lowercased()
        return lower.hasSuffix(".wav") || lower.hasSuffix(".mp3")
    }

    private func viewsForPreset(_ preset: String) -> [String] {
        let portraits = [
            "left profile close-up portrait, soft natural light, clean neutral background",
            "right profile close-up portrait, soft natural light, clean neutral background",
            "back view close-up portrait showing hair and head silhouette, clean neutral background",
            "three-quarter left close-up portrait, soft studio lighting, neutral background",
            "three-quarter right close-up portrait, soft studio lighting, neutral background",
        ]
        let medium = [
            "MEDIUM WAIST-UP SHOT camera pulled back showing head, torso, arms and hands facing front, casual neutral outfit, soft daylight, clean background",
            "MEDIUM WAIST-UP SHOT camera pulled back showing torso and arms, left profile, casual neutral outfit, soft daylight, clean background",
            "MEDIUM WAIST-UP SHOT camera pulled back showing torso and arms, right profile, casual neutral outfit, soft daylight, clean background",
            "MEDIUM WAIST-UP SHOT camera pulled back showing torso from behind, casual neutral outfit, soft daylight, clean background",
            "MEDIUM WAIST-UP SHOT camera pulled back, three-quarter left, casual neutral outfit, soft daylight, clean background",
            "MEDIUM WAIST-UP SHOT camera pulled back, three-quarter right, casual neutral outfit, soft daylight, clean background",
        ]
        let fullBody = [
            "WIDE FULL-BODY STANDING SHOT from head to shoes, camera far back, generous headroom and floor visible, facing front, casual neutral outfit and simple sneakers, clean studio backdrop",
            "WIDE FULL-BODY STANDING SHOT from head to shoes, camera far back, floor visible, left profile, casual neutral outfit and simple sneakers, clean studio backdrop",
            "WIDE FULL-BODY STANDING SHOT from head to shoes, camera far back, floor visible, right profile, casual neutral outfit and simple sneakers, clean studio backdrop",
            "WIDE FULL-BODY STANDING SHOT from head to shoes, camera far back, floor visible, back view, casual neutral outfit and simple sneakers, clean studio backdrop",
        ]
        switch preset {
        case "portraits": return portraits
        case "medium": return medium
        case "fullbody": return fullBody
        default: return portraits + medium + fullBody
        }
    }

    private func startReferenceAngleGeneration(for c: CharacterRecord) async {
        guard let base = URL(string: vm.serverURL) else { return }
        let selectedViews = viewsForPreset(refPreset)
        activeRefCharID = c.id
        refStatusText = AppStrings.t("Queueing \(selectedViews.count) reference angles…", tr: "\(selectedViews.count) referans açısı sıraya alınıyor…")
        var req = URLRequest(url: base.appendingPathComponent("characters/\(c.id)/generate-references"))
        req.httpMethod = "POST"
        req.setValue("Bearer \(vm.sessionToken)", forHTTPHeaderField: "Authorization")
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        req.httpBody = try? JSONSerialization.data(withJSONObject: ["views": selectedViews])
        do {
            let (data, resp) = try await URLSession.shared.data(for: req)
            if let http = resp as? HTTPURLResponse, !(200...299).contains(http.statusCode) {
                refStatusText = friendlyAPIError(String(data: data, encoding: .utf8) ?? "HTTP \(http.statusCode)")
                return
            }
            if let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
               let jobs = obj["jobs"] as? [[String: Any]] {
                let ids = jobs.compactMap { $0["id"] as? String }
                activeRefJobIDs = ids
                refStatusText = AppStrings.t("Generating: 0/\(ids.count) completed…", tr: "Üretiliyor: 0/\(ids.count) tamamlandı…")
            }
            await vm.refreshAll()
        } catch {
            refStatusText = error.localizedDescription
        }
    }

    private func pollActiveReferenceJobs() async {
        guard let base = URL(string: vm.serverURL) else { return }
        while !Task.isCancelled && !activeRefJobIDs.isEmpty {
            try? await Task.sleep(nanoseconds: 2_000_000_000)
            var done = 0
            var failed = 0
            var cancelled = 0
            for jid in activeRefJobIDs {
                var req = URLRequest(url: base.appendingPathComponent("jobs/\(jid)"))
                req.setValue("Bearer \(vm.sessionToken)", forHTTPHeaderField: "Authorization")
                if let (data, _) = try? await URLSession.shared.data(for: req),
                   let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
                   let st = obj["status"] as? String {
                    if st == "succeeded" { done += 1 }
                    else if st == "failed" { failed += 1 }
                    else if st == "cancelled" { cancelled += 1 }
                }
            }
            let total = activeRefJobIDs.count
            let finished = done + failed + cancelled
            if finished >= total {
                activeRefJobIDs = []
                refStatusText = AppStrings.t(
                    "Finished: \(done)/\(total) generated" + (cancelled > 0 ? ", \(cancelled) cancelled" : "") + (failed > 0 ? ", \(failed) failed" : ""),
                    tr: "Tamamlandı: \(done)/\(total) üretildi" + (cancelled > 0 ? ", \(cancelled) iptal" : "") + (failed > 0 ? ", \(failed) hata" : "")
                )
                await vm.refreshAll()
                return
            } else {
                refStatusText = AppStrings.t("Generating: \(done)/\(total) completed…", tr: "Üretiliyor: \(done)/\(total) tamamlandı…")
            }
        }
    }

    private func cancelActiveReferenceJobs() async {
        guard let base = URL(string: vm.serverURL) else { return }
        let ids = activeRefJobIDs
        for jid in ids {
            var req = URLRequest(url: base.appendingPathComponent("jobs/\(jid)/cancel"))
            req.httpMethod = "POST"
            req.setValue("Bearer \(vm.sessionToken)", forHTTPHeaderField: "Authorization")
            req.setValue("application/json", forHTTPHeaderField: "Content-Type")
            req.httpBody = "{}".data(using: .utf8)
            _ = try? await URLSession.shared.data(for: req)
        }
        refStatusText = AppStrings.t("Cancellation requested for \(ids.count) jobs…", tr: "\(ids.count) iş için iptal istendi…")
        await vm.refreshAll()
    }

    private func loadCharacterVoiceData(characterID: String) async {
        guard let base = URL(string: vm.serverURL) else { return }
        voiceStatusText = nil
        do {
            var vReq = URLRequest(url: base.appendingPathComponent("voices"))
            vReq.setValue("Bearer \(vm.sessionToken)", forHTTPHeaderField: "Authorization")
            let (vData, _) = try await URLSession.shared.data(for: vReq)
            availableVoices = (try? JSONDecoder().decode([VoiceProfileDTO].self, from: vData)) ?? []

            var bReq = URLRequest(url: base.appendingPathComponent("characters/\(characterID)/voice"))
            bReq.setValue("Bearer \(vm.sessionToken)", forHTTPHeaderField: "Authorization")
            if let (bData, _) = try? await URLSession.shared.data(for: bReq),
               let obj = try? JSONSerialization.jsonObject(with: bData) as? [String: Any] {
                assignedVoiceID = (obj["voice_profile_id"] as? String) ?? ""
            } else {
                assignedVoiceID = ""
            }
        } catch {
            availableVoices = []
        }
    }

    private func saveCharacterVoice(characterID: String) async {
        guard let base = URL(string: vm.serverURL) else { return }
        var req = URLRequest(url: base.appendingPathComponent("characters/\(characterID)/voice"))
        req.httpMethod = "PUT"
        req.setValue("Bearer \(vm.sessionToken)", forHTTPHeaderField: "Authorization")
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        let body: [String: Any?] = ["voice_profile_id": assignedVoiceID.isEmpty ? nil : assignedVoiceID]
        req.httpBody = try? JSONSerialization.data(withJSONObject: body.mapValues { $0 as Any? ?? NSNull() })
        do {
            let (_, resp) = try await URLSession.shared.data(for: req)
            if let http = resp as? HTTPURLResponse, (200...299).contains(http.statusCode) {
                voiceStatusText = assignedVoiceID.isEmpty
                    ? AppStrings.t("Voice unassigned.", tr: "Ses ataması kaldırıldı.")
                    : AppStrings.t("Character voice saved.", tr: "Karakter sesi kaydedildi.")
            }
        } catch {
            voiceStatusText = error.localizedDescription
        }
    }

    private func uploadReferenceVoiceForCharacter(_ c: CharacterRecord) async {
        guard let urls = pickImportFiles(allowedTypes: [.wav, .mp3]), let url = urls.first else { return }
        guard let base = URL(string: vm.serverURL) else { return }
        do {
            // 1. Create a dedicated Chatterbox reference profile for this character
            var cReq = URLRequest(url: base.appendingPathComponent("voices"))
            cReq.httpMethod = "POST"
            cReq.setValue("Bearer \(vm.sessionToken)", forHTTPHeaderField: "Authorization")
            cReq.setValue("application/json", forHTTPHeaderField: "Content-Type")
            let createBody: [String: Any] = [
                "name": "\(c.name) (Custom Voice)",
                "description": "Reference voice uploaded for \(c.name)",
                "model_id": "chatterbox-mtl-v3",
                "language": "tr",
                "voice_type": "reference",
                "character_id": c.id,
                "consent_confirmed": true,
                "commercial_allowed": false,
            ]
            cReq.httpBody = try JSONSerialization.data(withJSONObject: createBody)
            let (cData, cResp) = try await URLSession.shared.data(for: cReq)
            guard let cHttp = cResp as? HTTPURLResponse, (200...299).contains(cHttp.statusCode),
                  let created = try? JSONDecoder().decode(VoiceProfileDTO.self, from: cData) else {
                voiceStatusText = friendlyAPIError(String(data: cData, encoding: .utf8) ?? "Voice creation failed")
                return
            }

            // 2. Attach the WAV/MP3 reference audio file
            var aReq = URLRequest(url: base.appendingPathComponent("voices/\(created.id)/reference"))
            aReq.httpMethod = "POST"
            aReq.setValue("Bearer \(vm.sessionToken)", forHTTPHeaderField: "Authorization")
            aReq.setValue("application/json", forHTTPHeaderField: "Content-Type")
            aReq.httpBody = try JSONSerialization.data(withJSONObject: ["file_path": url.path, "consent_confirmed": true])
            let (aData, aResp) = try await URLSession.shared.data(for: aReq)
            guard let aHttp = aResp as? HTTPURLResponse, (200...299).contains(aHttp.statusCode) else {
                voiceStatusText = friendlyAPIError(String(data: aData, encoding: .utf8) ?? "Reference attach failed")
                return
            }

            // 3. Bind to character and reload picker
            assignedVoiceID = created.id
            await saveCharacterVoice(characterID: c.id)
            await loadCharacterVoiceData(characterID: c.id)
            voiceStatusText = AppStrings.t("Custom voice uploaded & linked to \(c.name).", tr: "Özel ses yüklendi ve \(c.name) karakterine bağlandı.")
        } catch {
            voiceStatusText = error.localizedDescription
        }
    }

    private func isVideoAsset(_ asset: AssetRecord) -> Bool {
        asset.relativePath.lowercased().hasSuffix(".mp4")
    }

    private func isNonImageAsset(_ asset: AssetRecord) -> Bool {
        isAudioAsset(asset) || isVideoAsset(asset)
    }

    private func pickImportFiles(allowedTypes: [UTType]) -> [URL]? {
        let panel = NSOpenPanel()
        panel.canChooseFiles = true
        panel.canChooseDirectories = false
        panel.allowsMultipleSelection = true
        panel.allowedContentTypes = allowedTypes
        panel.prompt = AppStrings.t("Import", tr: "İçe Aktar")
        return panel.runModal() == .OK ? panel.urls : nil
    }

    private final class URLCollector: @unchecked Sendable {
        private let lock = NSLock()
        private var urls: [URL] = []

        func append(_ url: URL) {
            lock.lock()
            urls.append(url)
            lock.unlock()
        }

        func snapshot() -> [URL] {
            lock.lock()
            defer { lock.unlock() }
            return urls
        }
    }

    private func handleDroppedFileURLs(_ providers: [NSItemProvider], onURLs: @escaping ([URL]) -> Void) -> Bool {
        let matching = providers.filter { $0.hasItemConformingToTypeIdentifier(UTType.fileURL.identifier) }
        guard !matching.isEmpty else { return false }
        let group = DispatchGroup()
        let collector = URLCollector()
        for provider in matching {
            group.enter()
            provider.loadItem(forTypeIdentifier: UTType.fileURL.identifier, options: nil) { item, _ in
                defer { group.leave() }
                if let data = item as? Data,
                   let url = URL(dataRepresentation: data, relativeTo: nil),
                   url.isFileURL {
                    collector.append(url)
                } else if let url = item as? URL, url.isFileURL {
                    collector.append(url)
                }
            }
        }
        group.notify(queue: .main) {
            let result = collector.snapshot()
            if !result.isEmpty {
                onURLs(result)
            }
        }
        return true
    }
}
