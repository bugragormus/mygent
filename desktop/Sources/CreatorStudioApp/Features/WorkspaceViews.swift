import SwiftUI

// MARK: - Overview Workspace (Apple-style Creative Home)
public struct OverviewWorkspaceView: View {
    @Environment(\.theme) private var theme
    @ObservedObject var vm: StudioViewModel
    let onNavigate: (SidebarSection) -> Void

    @State private var startupTimedOut: Bool = false

    public init(vm: StudioViewModel, onNavigate: @escaping (SidebarSection) -> Void) {
        self.vm = vm
        self.onNavigate = onNavigate
    }

    private var recentImageAssets: [AssetRecord] {
        Array(vm.assets.filter { a in
            let p = a.relativePath.lowercased()
            return p.hasSuffix(".png") || p.hasSuffix(".jpg") || p.hasSuffix(".jpeg") || p.hasSuffix(".webp")
        }.prefix(6))
    }

    public var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 28) {
                if vm.isConnected {
                    // Calm Hero Header
                    HStack(alignment: .firstTextBaseline) {
                        VStack(alignment: .leading, spacing: 6) {
                            Text(AppStrings.t("What would you like to create?", tr: "Bugün ne üretmek istiyorsun?"))
                                .font(.system(size: 28, weight: .semibold, design: .rounded))
                                .foregroundStyle(theme.textPrimary)
                            Text(AppStrings.t(
                                "Everything runs privately on your Mac — product photos, characters, voiceover, and video.",
                                tr: "Her şey tamamen Mac'inde çalışır — ürün görselleri, karakterler, seslendirme ve video."
                            ))
                            .font(AppTypography.body)
                            .foregroundStyle(theme.textSecondary)
                        }
                        Spacer()
                        Button {
                            onNavigate(.campaigns)
                        } label: {
                            Label(AppStrings.t("New Campaign", tr: "Yeni Kampanya"), systemImage: "plus")
                                .padding(.horizontal, 6)
                                .padding(.vertical, 2)
                        }
                        .buttonStyle(.borderedProminent)
                        .controlSize(.large)
                        .tint(theme.accent)
                    }

                    // 4 Clear Action Cards
                    LazyVGrid(
                        columns: [GridItem(.adaptive(minimum: 220, maximum: 320), spacing: 14)],
                        spacing: 14
                    ) {
                        homeActionCard(
                            icon: "rectangle.stack.badge.play",
                            title: AppStrings.t("New Campaign", tr: "Yeni Kampanya"),
                            subtitle: AppStrings.t("Turn a product & idea into images, voiceover, and video.", tr: "Ürün ve fikrini görsel, seslendirme ve videoya dönüştür."),
                            accent: true
                        ) { onNavigate(.campaigns) }

                        homeActionCard(
                            icon: "cube.box",
                            title: AppStrings.t("Add Product", tr: "Ürün Ekle"),
                            subtitle: AppStrings.t("Lock a product photo so every scene stays consistent.", tr: "Tüm sahnelerde aynı ürün kalsın diye referansı kilitle."),
                            accent: false
                        ) { onNavigate(.products) }

                        homeActionCard(
                            icon: "person.crop.circle.badge.plus",
                            title: AppStrings.t("Create Character", tr: "Karakter Oluştur"),
                            subtitle: AppStrings.t("Design a reusable face from text or your own photos.", tr: "Metinden veya fotoğraflardan tutarlı bir karakter yarat."),
                            accent: false
                        ) { onNavigate(.characters) }

                        homeActionCard(
                            icon: "sparkles",
                            title: AppStrings.t("Quick Image", tr: "Tek Görsel Üret"),
                            subtitle: AppStrings.t("Generate or edit a single frame in seconds.", tr: "Tek bir sahneyi hızlıca üret veya düzenle."),
                            accent: false
                        ) { onNavigate(.studio) }
                    }

                    // Recent Creations Visual Gallery
                    VStack(alignment: .leading, spacing: 12) {
                        HStack {
                            Text(AppStrings.t("Recent Creations", tr: "Son Üretimler"))
                                .font(.system(size: 15, weight: .semibold))
                                .foregroundStyle(theme.textPrimary)
                            Spacer()
                            if !recentImageAssets.isEmpty {
                                Button(AppStrings.t("Open Library", tr: "Kütüphaneyi Aç")) {
                                    onNavigate(.assets)
                                }
                                .buttonStyle(.plain)
                                .font(AppTypography.secondary)
                                .foregroundStyle(theme.accent)
                            }
                        }

                        if recentImageAssets.isEmpty {
                            HStack(spacing: 12) {
                                Image(systemName: "photo.on.rectangle.angled")
                                    .font(.title2)
                                    .foregroundStyle(theme.textMuted)
                                VStack(alignment: .leading, spacing: 2) {
                                    Text(AppStrings.t("No creations yet", tr: "Henüz üretim yok"))
                                        .font(AppTypography.body.weight(.medium))
                                    Text(AppStrings.t("Start with New Campaign or Quick Image to see your work here.", tr: "Çalışmalarını burada görmek için Yeni Kampanya veya Tek Görsel ile başla."))
                                        .font(AppTypography.secondary)
                                        .foregroundStyle(theme.textSecondary)
                                }
                                Spacer()
                            }
                            .padding(20)
                            .background(theme.surface)
                            .overlay(RoundedRectangle(cornerRadius: 12).stroke(theme.border, lineWidth: 1))
                            .cornerRadius(12)
                        } else {
                            LazyVGrid(
                                columns: [GridItem(.adaptive(minimum: 150, maximum: 220), spacing: 12)],
                                spacing: 12
                            ) {
                                ForEach(recentImageAssets) { asset in
                                    Button {
                                        onNavigate(.assets)
                                    } label: {
                                        VStack(alignment: .leading, spacing: 6) {
                                            Group {
                                                if let img = vm.thumbnails[asset.id] {
                                                    Image(nsImage: img)
                                                        .resizable()
                                                        .scaledToFill()
                                                } else {
                                                    theme.elevated
                                                        .overlay(ProgressView().controlSize(.small))
                                                        .task(id: asset.id) { await vm.loadThumbnail(for: asset.id) }
                                                }
                                            }
                                            .frame(height: 132)
                                            .frame(maxWidth: .infinity)
                                            .clipped()
                                            .cornerRadius(10)

                                            Text(asset.prompt.isEmpty ? AppStrings.t("Untitled", tr: "İsimsiz") : asset.prompt)
                                                .font(AppTypography.metadata)
                                                .foregroundStyle(theme.textSecondary)
                                                .lineLimit(1)
                                        }
                                    }
                                    .buttonStyle(.plain)
                                }
                            }
                        }
                    }

                    // Quiet Single-Line Local Status Footer
                    HStack(spacing: 10) {
                        Circle()
                            .fill(theme.success)
                            .frame(width: 7, height: 7)
                        Text(AppStrings.t("Local engine ready", tr: "Yerel motor hazır"))
                            .font(AppTypography.metadata)
                            .foregroundStyle(theme.textSecondary)
                        if let info = vm.systemInfo {
                            Text("·").foregroundStyle(theme.textMuted)
                            Text(String(format: "%.0f GB %@", info.freeDiskGB, AppStrings.t("free", tr: "boş")))
                                .font(AppTypography.metadata)
                                .foregroundStyle(theme.textMuted)
                        }
                        Text("·").foregroundStyle(theme.textMuted)
                        Text("\(vm.assets.count) \(AppStrings.t("items", tr: "medya"))")
                            .font(AppTypography.metadata)
                            .foregroundStyle(theme.textMuted)
                        Spacer()
                        Button(AppStrings.t("Settings", tr: "Ayarlar")) {
                            onNavigate(.settings)
                        }
                        .buttonStyle(.plain)
                        .font(AppTypography.metadata)
                        .foregroundStyle(theme.textMuted)
                    }
                    .padding(.top, 8)
                } else {
                    // Calm Startup State (replaces alarming "Backend Offline" screen)
                    VStack(spacing: 16) {
                        Spacer(minLength: 90)
                        if startupTimedOut {
                            Image(systemName: "exclamationmark.triangle")
                                .font(.system(size: 36, weight: .light))
                                .foregroundStyle(theme.warning)
                            Text(AppStrings.t("Could not reach local engine", tr: "Yerel motora bağlanılamadı"))
                                .font(.system(size: 20, weight: .semibold))
                            Text(AppStrings.t(
                                "Check First-Launch Setup or Settings to finish installing or restart the local service.",
                                tr: "Kurulumu tamamlamak veya yerel servisi yeniden başlatmak için Kurulum veya Ayarlar'ı kontrol et."
                            ))
                            .font(AppTypography.secondary)
                            .foregroundStyle(theme.textSecondary)
                            .multilineTextAlignment(.center)
                            .frame(maxWidth: 420)
                            HStack(spacing: 12) {
                                Button(AppStrings.t("Retry", tr: "Tekrar Dene")) {
                                    startupTimedOut = false
                                    Task { await vm.refreshAll() }
                                }
                                .buttonStyle(.borderedProminent)
                                .tint(theme.accent)
                                Button(AppStrings.t("Open Settings", tr: "Ayarları Aç")) {
                                    onNavigate(.settings)
                                }
                                .buttonStyle(.bordered)
                            }
                        } else {
                            ProgressView()
                                .controlSize(.large)
                            Text(AppStrings.t("Preparing your studio…", tr: "Stüdyo hazırlanıyor…"))
                                .font(.system(size: 20, weight: .semibold))
                            Text(AppStrings.t("Starting the local AI engine on your Mac.", tr: "Mac'indeki yerel yapay zeka motoru başlatılıyor."))
                                .font(AppTypography.secondary)
                                .foregroundStyle(theme.textSecondary)
                        }
                        Spacer()
                    }
                    .frame(maxWidth: .infinity)
                    .task {
                        try? await Task.sleep(nanoseconds: 14_000_000_000)
                        if !vm.isConnected { startupTimedOut = true }
                    }
                }
            }
            .padding(32)
            .frame(maxWidth: 1080, alignment: .leading)
            .frame(maxWidth: .infinity, alignment: .center)
        }
        .background(theme.canvas)
    }

    private func homeActionCard(
        icon: String,
        title: String,
        subtitle: String,
        accent: Bool,
        action: @escaping () -> Void
    ) -> some View {
        Button(action: action) {
            VStack(alignment: .leading, spacing: 10) {
                Image(systemName: icon)
                    .font(.system(size: 22, weight: .medium))
                    .foregroundStyle(accent ? Color.white : theme.accent)
                    .frame(width: 40, height: 40)
                    .background(accent ? theme.accent : theme.accent.opacity(0.12))
                    .cornerRadius(10)
                VStack(alignment: .leading, spacing: 4) {
                    Text(title)
                        .font(.system(size: 14, weight: .semibold))
                        .foregroundStyle(theme.textPrimary)
                    Text(subtitle)
                        .font(AppTypography.metadata)
                        .foregroundStyle(theme.textSecondary)
                        .fixedSize(horizontal: false, vertical: true)
                        .lineLimit(2)
                }
                Spacer(minLength: 0)
            }
            .padding(16)
            .frame(maxWidth: .infinity, minHeight: 132, alignment: .topLeading)
            .background(theme.surface)
            .overlay(
                RoundedRectangle(cornerRadius: 14)
                    .stroke(accent ? theme.accent.opacity(0.45) : theme.border, lineWidth: 1)
            )
            .cornerRadius(14)
        }
        .buttonStyle(.plain)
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
