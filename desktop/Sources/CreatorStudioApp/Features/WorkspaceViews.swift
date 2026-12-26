import SwiftUI

// MARK: - Overview Workspace
public struct OverviewWorkspaceView: View {
    @Environment(\.theme) private var theme
    @ObservedObject var vm: StudioViewModel
    let onNavigate: (SidebarSection) -> Void

    public init(vm: StudioViewModel, onNavigate: @escaping (SidebarSection) -> Void) {
        self.vm = vm
        self.onNavigate = onNavigate
    }

    public var body: some View {
        VStack(spacing: 0) {
            WorkspaceHeader(
                AppStrings.t("Overview", tr: "Genel Bakış"),
                subtitle: vm.statusMessage
            ) {
                Button(AppStrings.t("Image Studio", tr: "Görsel Stüdyosu")) {
                    onNavigate(.studio)
                }
                .buttonStyle(.borderedProminent)
                .tint(theme.accent)
            }
            ScrollView {
                VStack(alignment: .leading, spacing: Spacing.xl) {
                    if vm.isConnected, let info = vm.systemInfo {
                        LazyVGrid(columns: [GridItem(.adaptive(minimum: 175), spacing: Spacing.md)], spacing: Spacing.md) {
                            StatTile(AppStrings.t("Free Disk", tr: "Boş Disk"), value: String(format: "%.1f GB", info.freeDiskGB), symbol: "internaldrive", tone: info.freeDiskGB > 15 ? .success : .warning)
                            StatTile(AppStrings.t("Memory Free", tr: "Boş Bellek"), value: info.memoryFreePct.map { "\($0)%" } ?? "—", symbol: "memorychip", tone: .accent)
                            StatTile(AppStrings.t("Worker Mode", tr: "Worker"), value: info.workerMode, symbol: "cpu")
                            StatTile(AppStrings.t("Agent Mode", tr: "Ajan Modu"), value: info.agentMode ?? "—", symbol: "sparkles")
                            StatTile(AppStrings.t("Jobs", tr: "İşler"), value: "\(vm.jobs.count)", symbol: "tray.full")
                            StatTile(AppStrings.t("Assets", tr: "Görseller"), value: "\(vm.assets.count)", symbol: "photo.stack")
                        }

                        HStack(alignment: .top, spacing: Spacing.lg) {
                            InspectorSection(AppStrings.t("Recent Projects", tr: "Son Projeler")) {
                                if vm.projects.isEmpty {
                                    Text(AppStrings.t("No projects yet.", tr: "Henüz proje yok."))
                                        .font(AppTypography.secondary)
                                        .foregroundStyle(theme.textMuted)
                                    Button(AppStrings.t("Create Project", tr: "Proje Oluştur")) { onNavigate(.projects) }
                                        .buttonStyle(.bordered)
                                } else {
                                    ForEach(vm.projects.prefix(5)) { p in
                                        HStack {
                                            Text(p.name).font(AppTypography.body)
                                            Spacer()
                                            Text(p.description).font(AppTypography.metadata).foregroundStyle(theme.textMuted).lineLimit(1)
                                        }
                                    }
                                }
                            }
                            InspectorSection(AppStrings.t("Active Runs", tr: "Aktif Çalışmalar")) {
                                let active = vm.workflows.filter { $0.status == "running" || $0.status == "planned" }
                                if active.isEmpty {
                                    Text(AppStrings.t("No active workflows.", tr: "Aktif iş akışı yok."))
                                        .font(AppTypography.secondary)
                                        .foregroundStyle(theme.textMuted)
                                } else {
                                    ForEach(active) { w in
                                        HStack {
                                            ProgressView().controlSize(.mini)
                                            Text(w.brief).font(AppTypography.secondary).lineLimit(1)
                                        }
                                    }
                                }
                            }
                        }
                    } else {
                        EmptyStateCard(
                            icon: "bolt.slash",
                            title: AppStrings.t("Backend Offline", tr: "Backend Çevrimdışı"),
                            message: AppStrings.t("Start the local loopback API (or enable Auto-Start in Settings) and click Refresh.", tr: "Yerel loopback API'yi başlatın (veya Ayarlar'dan Otomatik Başlatmayı açın) ve Yenile'ye tıklayın."),
                            actionTitle: AppStrings.t("Open Settings", tr: "Ayarları Aç")
                        ) {
                            onNavigate(.settings)
                        }
                    }
                }
                .padding(Spacing.xl)
            }
        }
        .background(theme.canvas)
    }
}

// MARK: - Projects Workspace (Search, Edit, Confirmed Delete, Real Assignments)
public struct ProjectsWorkspaceView: View {
    @Environment(\.theme) private var theme
    @ObservedObject var vm: StudioViewModel
    @State private var search: String = ""
    @State private var newName: String = ""
    @State private var newDesc: String = ""
    @State private var editName: String = ""
    @State private var editDesc: String = ""
    @State private var pendingDelete: ProjectRecord?
    @State private var assignCharID: String?
    @State private var assignAgentID: String?

    public init(vm: StudioViewModel) {
        self.vm = vm
    }

    private var filtered: [ProjectRecord] {
        if search.trimmingCharacters(in: .whitespaces).isEmpty { return vm.projects }
        return vm.projects.filter { $0.name.localizedCaseInsensitiveContains(search) || $0.description.localizedCaseInsensitiveContains(search) }
    }

    public var body: some View {
        VStack(spacing: 0) {
            WorkspaceHeader(
                AppStrings.t("Projects", tr: "Projeler"),
                subtitle: AppStrings.t("Manage campaigns, assignments, and project-scoped assets", tr: "Kampanyalar, atamalar ve projeye özel görseller")
            )
            HSplitView {
                VStack(spacing: 0) {
                    TextField(AppStrings.t("Search projects…", tr: "Proje ara…"), text: $search)
                        .textFieldStyle(.roundedBorder)
                        .padding(Spacing.sm)
                    List(filtered, selection: $vm.selectedProjectID) { p in
                        VStack(alignment: .leading, spacing: 2) {
                            Text(p.name).font(AppTypography.body.weight(.medium))
                            Text(p.description).font(AppTypography.metadata).foregroundStyle(theme.textMuted).lineLimit(1)
                        }
                        .tag(p.id)
                    }
                    Divider()
                    VStack(spacing: Spacing.xs) {
                        TextField(AppStrings.t("New project name", tr: "Yeni proje adı"), text: $newName).textFieldStyle(.roundedBorder)
                        TextField(AppStrings.t("Description", tr: "Açıklama"), text: $newDesc).textFieldStyle(.roundedBorder)
                        Button(AppStrings.t("Create Project", tr: "Proje Oluştur")) {
                            Task {
                                await vm.createProject(name: newName, description: newDesc)
                                newName = ""; newDesc = ""
                            }
                        }
                        .buttonStyle(.borderedProminent)
                        .tint(theme.accent)
                        .disabled(!vm.isConnected || newName.trimmingCharacters(in: .whitespaces).isEmpty)
                        .frame(maxWidth: .infinity, alignment: .trailing)
                    }
                    .padding(Spacing.sm)
                    .background(theme.surface)
                }
                .frame(minWidth: 250, maxWidth: 320)

                ScrollView {
                    if let p = vm.projects.first(where: { $0.id == vm.selectedProjectID }) ?? filtered.first {
                        VStack(alignment: .leading, spacing: Spacing.lg) {
                            HStack {
                                VStack(alignment: .leading) {
                                    Text(p.name).font(AppTypography.sectionTitle)
                                    Text(p.description).font(AppTypography.secondary).foregroundStyle(theme.textSecondary)
                                }
                                Spacer()
                                Button(AppStrings.t("Delete", tr: "Sil"), role: .destructive) { pendingDelete = p }
                                    .buttonStyle(.bordered)
                            }
                            InspectorSection(AppStrings.t("Edit Project", tr: "Projeyi Düzenle")) {
                                TextField(AppStrings.t("Name", tr: "Ad"), text: $editName).textFieldStyle(.roundedBorder)
                                TextField(AppStrings.t("Description", tr: "Açıklama"), text: $editDesc).textFieldStyle(.roundedBorder)
                                HStack {
                                    Button(AppStrings.t("Save Changes", tr: "Kaydet")) {
                                        Task { await vm.updateProject(id: p.id, name: editName, description: editDesc) }
                                    }
                                    .buttonStyle(.borderedProminent)
                                    .tint(theme.accent)
                                    .disabled(editName.trimmingCharacters(in: .whitespaces).isEmpty)
                                    Button(AppStrings.t("Revert", tr: "Geri Al")) {
                                        editName = p.name; editDesc = p.description
                                    }
                                    .buttonStyle(.bordered)
                                }
                            }
                            InspectorSection(AppStrings.t("Assignments", tr: "Atamalar")) {
                                if let a = vm.projectAssignments[p.id] {
                                    Text("Characters: \(a.characters.isEmpty ? "none" : a.characters.joined(separator: ", "))").font(AppTypography.mono)
                                    Text("Agents: \(a.agents.isEmpty ? "none" : a.agents.joined(separator: ", "))").font(AppTypography.mono)
                                }
                                HStack {
                                    Picker(AppStrings.t("Character", tr: "Karakter"), selection: $assignCharID) {
                                        Text("—").tag(String?.none)
                                        ForEach(vm.characters) { c in Text(c.name).tag(Optional(c.id)) }
                                    }
                                    Button(AppStrings.t("Assign", tr: "Ata")) {
                                        if let cid = assignCharID {
                                            Task { await vm.assignToProject(projectID: p.id, kind: "characters", targetID: cid) }
                                        }
                                    }
                                    .disabled(assignCharID == nil)
                                }
                                HStack {
                                    Picker(AppStrings.t("Agent", tr: "Ajan"), selection: $assignAgentID) {
                                        Text("—").tag(String?.none)
                                        ForEach(vm.agents) { ag in Text(ag.name).tag(Optional(ag.id)) }
                                    }
                                    Button(AppStrings.t("Assign", tr: "Ata")) {
                                        if let aid = assignAgentID {
                                            Task { await vm.assignToProject(projectID: p.id, kind: "agents", targetID: aid) }
                                        }
                                    }
                                    .disabled(assignAgentID == nil)
                                }
                            }
                            InspectorSection(AppStrings.t("Project Assets", tr: "Proje Görselleri")) {
                                let pAssets = vm.projectAssets[p.id] ?? []
                                if pAssets.isEmpty {
                                    Text(AppStrings.t("No assets linked to this project.", tr: "Bu projeye bağlı görsel yok."))
                                        .font(AppTypography.secondary)
                                        .foregroundStyle(theme.textMuted)
                                } else {
                                    ForEach(pAssets) { a in
                                        Text("• \(a.prompt.prefix(60)) (\(a.width)×\(a.height))").font(AppTypography.secondary)
                                    }
                                }
                            }
                        }
                        .padding(Spacing.xl)
                        .task(id: p.id) {
                            editName = p.name
                            editDesc = p.description
                            await vm.loadProjectDetails(p.id)
                        }
                    } else {
                        EmptyStateCard(
                            icon: "folder",
                            title: AppStrings.t("No Project Selected", tr: "Proje Seçilmedi"),
                            message: AppStrings.t("Create or select a project to manage assignments and assets.", tr: "Atamaları ve görselleri yönetmek için proje seçin veya oluşturun.")
                        )
                    }
                }
            }
        }
        .background(theme.canvas)
        .confirmationDialog(
            AppStrings.t("Delete project?", tr: "Proje silinsin mi?"),
            isPresented: Binding(get: { pendingDelete != nil }, set: { if !$0 { pendingDelete = nil } })
        ) {
            if let p = pendingDelete {
                Button(AppStrings.t("Delete", tr: "Sil"), role: .destructive) {
                    Task { await vm.deleteProject(p.id) }
                    pendingDelete = nil
                }
            }
            Button(AppStrings.t("Cancel", tr: "İptal"), role: .cancel) { pendingDelete = nil }
        }
    }
}

// MARK: - Settings Workspace
public struct SettingsWorkspaceView: View {
    @Environment(\.theme) private var theme
    @ObservedObject var vm: StudioViewModel
    @ObservedObject var backend: BackendManager
    @Binding var appearanceRaw: String
    @Binding var languageRaw: String
    @AppStorage("mygent.backendRepoRoot") private var repoRoot: String = ""
    @State private var showAdvanced: Bool = false

    public init(
        vm: StudioViewModel,
        backend: BackendManager,
        appearanceRaw: Binding<String>,
        languageRaw: Binding<String>
    ) {
        self.vm = vm
        self.backend = backend
        self._appearanceRaw = appearanceRaw
        self._languageRaw = languageRaw
    }

    public var body: some View {
        VStack(spacing: 0) {
            WorkspaceHeader(
                AppStrings.t("Settings", tr: "Ayarlar"),
                subtitle: AppStrings.t("Appearance, local API connection, Keychain token, and diagnostics", tr: "Görünüm, yerel API bağlantısı, Keychain token ve tanılama")
            )
            Form {
                Section(AppStrings.t("Appearance & Language", tr: "Görünüm ve Dil")) {
                    Picker(AppStrings.t("Appearance", tr: "Görünüm"), selection: $appearanceRaw) {
                        ForEach(AppAppearance.allCases) { a in Text(a.label).tag(a.rawValue) }
                    }
                    Picker(AppStrings.t("Language", tr: "Dil"), selection: $languageRaw) {
                        ForEach(AppLanguage.allCases) { l in Text(l.label).tag(l.rawValue) }
                    }
                }
                Section(AppStrings.t("Connection", tr: "Bağlantı")) {
                    HStack {
                        StatusBadge(
                            vm.isConnected
                                ? AppStrings.t("CONNECTED", tr: "BAĞLI")
                                : AppStrings.t("OFFLINE", tr: "ÇEVRİMDIŞI"),
                            tone: vm.isConnected ? .success : .warning
                        )
                        Text(vm.statusMessage)
                            .font(AppTypography.metadata)
                            .foregroundStyle(theme.textSecondary)
                        Spacer()
                        Button(AppStrings.t("Connect & Refresh", tr: "Bağlan ve Yenile")) {
                            Task { await vm.refreshAll() }
                        }
                        .buttonStyle(.borderedProminent)
                        .tint(theme.accent)
                    }
                }
                Section {
                    DisclosureGroup(
                        AppStrings.t("Advanced (Developer)", tr: "Gelişmiş (Geliştirici)"),
                        isExpanded: $showAdvanced
                    ) {
                        TextField(AppStrings.t("Server URL (127.0.0.1 only)", tr: "Sunucu URL (yalnızca 127.0.0.1)"), text: $vm.serverURL)
                        SecureField(AppStrings.t("Session Token (stored in Keychain)", tr: "Oturum Tokenı (Keychain'de saklanır)"), text: $vm.sessionToken)
                        TextField(AppStrings.t("Repository Path", tr: "Proje Klasörü"), text: $repoRoot)
                        HStack {
                            StatusBadge(
                                backend.isRunning
                                    ? AppStrings.t("BACKEND RUNNING", tr: "BACKEND ÇALIŞIYOR")
                                    : (vm.isConnected
                                        ? AppStrings.t("EXTERNAL RUNNING", tr: "HARİCİ ÇALIŞIYOR")
                                        : AppStrings.t("BACKEND STOPPED", tr: "BACKEND DURDU")),
                                tone: (backend.isRunning || vm.isConnected) ? .success : .neutral
                            )
                            Spacer()
                            if backend.isRunning {
                                Button(AppStrings.t("Stop Backend", tr: "Backend'i Durdur")) { backend.stop() }
                            } else {
                                Button(AppStrings.t("Start Backend", tr: "Backend'i Başlat")) {
                                    let token = vm.sessionToken.isEmpty ? UUID().uuidString : vm.sessionToken
                                    vm.sessionToken = token
                                    vm.saveTokenToKeychain()
                                    backend.startIfNeeded(repoRoot: repoRoot, token: token)
                                }
                            }
                            Button(AppStrings.t("Clear Keychain Token", tr: "Tokenı Temizle"), role: .destructive) {
                                KeychainStore.deleteToken()
                                vm.sessionToken = ""
                            }
                        }
                    }
                }
                Section(AppStrings.t("Privacy & Runtime Notes", tr: "Gizlilik ve Çalışma Notları")) {
                    Text(AppStrings.t("Tokens are stored in macOS Keychain and never logged. API binds to 127.0.0.1 only. This local build is ad-hoc signed and uses external uv/MLX tools.", tr: "Tokenlar macOS Keychain'de saklanır ve loglanmaz. API yalnızca 127.0.0.1'e bağlanır. Bu yerel sürüm ad-hoc imzalıdır."))
                        .font(AppTypography.metadata)
                        .foregroundStyle(theme.textMuted)
                }
            }
            .formStyle(.grouped)
            .scrollContentBackground(.hidden)
        }
        .background(theme.canvas)
    }
}
