import SwiftUI

enum SidebarSection: String, CaseIterable, Identifiable {
    case overview = "Overview"
    case studio = "Image Studio"
    case production = "Production"
    case characters = "Characters"
    case models = "Models"
    case library = "Library"
    case settings = "Settings"

    var id: String { rawValue }

    var symbol: String {
        switch self {
        case .overview: return "gauge.with.dots.needle.33percent"
        case .studio: return "photo.badge.plus"
        case .production: return "list.bullet.rectangle"
        case .characters: return "person.crop.rectangle"
        case .models: return "shippingbox"
        case .library: return "square.grid.2x2"
        case .settings: return "gearshape"
        }
    }
}

public struct ContentView: View {
    @StateObject private var vm = StudioViewModel()
    @State private var selection: SidebarSection? = .overview
    @State private var newCharName: String = ""
    @State private var newCharAppearance: String = ""
    @State private var newCharStyle: String = ""

    public init() {}

    public var body: some View {
        NavigationSplitView {
            List(SidebarSection.allCases, selection: $selection) { section in
                Label(section.rawValue, systemImage: section.symbol)
                    .tag(section)
            }
            .navigationSplitViewColumnWidth(min: 180, ideal: 210)
            .safeAreaInset(edge: .bottom) {
                HStack(spacing: 6) {
                    Circle()
                        .fill(vm.isConnected ? Color.green : Color.secondary)
                        .frame(width: 8, height: 8)
                    Text(vm.isConnected ? "Loopback API" : "Offline")
                        .font(.caption)
                        .foregroundStyle(.secondary)
                    Spacer()
                }
                .padding(10)
            }
        } detail: {
            VStack(spacing: 0) {
                if vm.isGenerating || vm.isRunningWorkflow || vm.jobs.contains(where: { $0.status == "running" || $0.status == "queued" }) {
                    HStack(spacing: 8) {
                        ProgressView().controlSize(.small)
                        Text(vm.statusMessage)
                            .font(.callout)
                        Spacer()
                        if let activeJob = vm.jobs.first(where: { $0.status == "running" || $0.status == "queued" }) {
                            Button("Stop Job") {
                                Task { await vm.cancelJob(activeJob.id) }
                            }
                            .buttonStyle(.bordered)
                        }
                    }
                    .padding(10)
                    .background(Color.accentColor.opacity(0.12))
                }
                if let err = vm.errorMessage {
                    HStack {
                        Image(systemName: "exclamationmark.triangle.fill")
                            .foregroundStyle(.orange)
                        Text(err)
                            .font(.callout)
                            .lineLimit(2)
                        Spacer()
                        Button("Dismiss") { vm.errorMessage = nil }
                            .buttonStyle(.borderless)
                    }
                    .padding(10)
                    .background(Color.orange.opacity(0.12))
                }
                detailView
                    .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
            }
            .toolbar {
                ToolbarItem(placement: .automatic) {
                    Button {
                        Task { await vm.refreshAll() }
                    } label: {
                        Label("Refresh", systemImage: "arrow.clockwise")
                    }
                    .disabled(vm.isLoading)
                }
            }
        }
        .frame(minWidth: 960, minHeight: 620)
    }

    @ViewBuilder
    private var detailView: some View {
        switch selection ?? .overview {
        case .overview:
            overviewView
        case .studio:
            studioView
        case .production:
            productionView
        case .characters:
            charactersView
        case .models:
            modelsView
        case .library:
            libraryView
        case .settings:
            settingsView
        }
    }

    private var overviewView: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                Text("Local AI Creator Studio")
                    .font(.title2.bold())
                Text(vm.statusMessage)
                    .foregroundStyle(.secondary)

                if let info = vm.systemInfo {
                    LazyVGrid(columns: [GridItem(.adaptive(minimum: 180))], spacing: 12) {
                        statCard("Free Disk", String(format: "%.1f GB", info.freeDiskGB))
                        statCard("Memory Free", info.memoryFreePct.map { "\($0)%" } ?? "unknown")
                        statCard("Worker Mode", info.workerMode)
                        statCard("Agent Mode", info.agentMode ?? "unknown")
                        statCard("Runtime", info.runtimeAvailable ? "Available" : "Unavailable")
                        statCard("Jobs", "\(vm.jobs.count)")
                        statCard("Assets", "\(vm.assets.count)")
                    }
                } else {
                    ContentUnavailableView(
                        "Backend Offline",
                        systemImage: "bolt.slash",
                        description: Text("Start the loopback API on 127.0.0.1:8765, paste the session token in Settings, and click Refresh.")
                    )
                }
            }
            .padding(20)
        }
    }

    private var studioView: some View {
        HSplitView {
            Form {
                Section("Generation") {
                    Picker("Model", selection: $vm.selectedModelID) {
                        ForEach(vm.models) { model in
                            Text("\(model.id) (\(model.commercialStatus))").tag(model.id)
                        }
                    }
                    TextEditor(text: $vm.prompt)
                        .frame(minHeight: 90)
                    HStack {
                        TextField("Width", value: $vm.width, format: .number)
                        TextField("Height", value: $vm.height, format: .number)
                    }
                    HStack {
                        TextField("Steps", value: $vm.steps, format: .number)
                        TextField("Seed", value: $vm.seed, format: .number)
                    }
                    Button {
                        Task { await vm.generateImage() }
                    } label: {
                        HStack(spacing: 6) {
                            if vm.isGenerating { ProgressView().controlSize(.small) }
                            Text(vm.isGenerating ? "Submitting…" : "Generate")
                        }
                    }
                    .buttonStyle(.borderedProminent)
                    .disabled(!vm.isConnected || vm.isGenerating)
                }
                Section("Recent Jobs") {
                    ForEach(vm.jobs.prefix(15)) { job in
                        HStack {
                            VStack(alignment: .leading) {
                                Text(job.id.prefix(8)).font(.monospaced(.caption)())
                                HStack(spacing: 4) {
                                    if job.status == "running" || job.status == "queued" {
                                        ProgressView().controlSize(.mini)
                                    }
                                    Text(job.status).font(.caption).foregroundStyle(.secondary)
                                }
                            }
                            Spacer()
                            if job.status == "queued" || job.status == "running" {
                                Button("Stop") {
                                    Task { await vm.cancelJob(job.id) }
                                }
                                .buttonStyle(.bordered)
                            } else {
                                if let assetID = job.assetID {
                                    Button("Preview") {
                                        Task { await vm.loadPreview(for: assetID) }
                                    }
                                    .buttonStyle(.bordered)
                                }
                                Button("Delete", role: .destructive) {
                                    Task { await vm.deleteJob(job.id) }
                                }
                                .buttonStyle(.borderless)
                            }
                        }
                    }
                }
            }
            .formStyle(.grouped)
            .frame(minWidth: 340, maxWidth: 420)

            VStack {
                if let image = vm.previewImage {
                    Image(nsImage: image)
                        .resizable()
                        .scaledToFit()
                        .padding(16)
                } else {
                    ContentUnavailableView("No Preview", systemImage: "photo", description: Text("Generate an image or select a completed job."))
                }
            }
            .frame(maxWidth: .infinity, maxHeight: .infinity)
        }
    }

    private var productionView: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                Text("Campaign Production").font(.title3.bold())
                TextEditor(text: $vm.brief)
                    .frame(height: 80)
                    .border(Color.secondary.opacity(0.25))
                HStack {
                    Stepper("Shots: \(vm.shotCount)", value: $vm.shotCount, in: 1...8)
                    Picker("Character", selection: $vm.selectedCharacterID) {
                        Text("None").tag(String?.none)
                        ForEach(vm.characters) { c in
                            Text(c.name).tag(Optional(c.id))
                        }
                    }
                    Button {
                        Task { await vm.runWorkflow() }
                    } label: {
                        HStack(spacing: 6) {
                            if vm.isRunningWorkflow { ProgressView().controlSize(.small) }
                            Text(vm.isRunningWorkflow ? "Running…" : "Run Workflow")
                        }
                    }
                    .buttonStyle(.borderedProminent)
                    .disabled(!vm.isConnected || vm.isRunningWorkflow)
                }
                Divider()
                ForEach(vm.workflows) { run in
                    HStack(alignment: .top) {
                        VStack(alignment: .leading, spacing: 4) {
                            Text(run.brief).font(.headline)
                            HStack(spacing: 6) {
                                if run.status == "running" || run.status == "planned" {
                                    ProgressView().controlSize(.mini)
                                }
                                Text("Status: \(run.status) · Retries: \(run.retryCount)/\(run.maxRetries)")
                                    .font(.caption)
                                    .foregroundStyle(.secondary)
                            }
                        }
                        Spacer()
                        if run.status == "running" || run.status == "planned" {
                            Button("Stop") {
                                Task { await vm.cancelWorkflow(run.id) }
                            }
                            .buttonStyle(.bordered)
                        } else {
                            Button("Delete", role: .destructive) {
                                Task { await vm.deleteWorkflow(run.id) }
                            }
                            .buttonStyle(.borderless)
                        }
                    }
                    .padding(10)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .background(Color.secondary.opacity(0.08))
                    .cornerRadius(8)
                }
            }
            .padding(20)
        }
    }

    private var charactersView: some View {
        Form {
            Section("New Synthetic Character") {
                TextField("Name", text: $newCharName)
                TextField("Appearance", text: $newCharAppearance)
                TextField("Style", text: $newCharStyle)
                Button("Create Character") {
                    Task {
                        await vm.createCharacter(name: newCharName, appearance: newCharAppearance, style: newCharStyle)
                        newCharName = ""
                        newCharAppearance = ""
                        newCharStyle = ""
                    }
                }
                .disabled(!vm.isConnected || newCharName.trimmingCharacters(in: .whitespaces).isEmpty)
            }
            Section("Profiles") {
                ForEach(vm.characters) { c in
                    VStack(alignment: .leading) {
                        Text("\(c.name) \(c.isSynthetic ? "[synthetic]" : "")").font(.headline)
                        Text(c.appearance).font(.caption)
                        Text(c.style).font(.caption).foregroundStyle(.secondary)
                    }
                }
            }
        }
        .formStyle(.grouped)
    }

    private var modelsView: some View {
        List(vm.models) { model in
            VStack(alignment: .leading, spacing: 4) {
                HStack {
                    Text(model.id).font(.headline)
                    Spacer()
                    Text(model.commercialStatus.uppercased())
                        .font(.caption2.bold())
                        .padding(.horizontal, 6)
                        .padding(.vertical, 2)
                        .background(model.isCommercialExportAllowed ? Color.green.opacity(0.2) : Color.orange.opacity(0.2))
                        .cornerRadius(4)
                }
                Text(model.repo).font(.caption).foregroundStyle(.secondary)
                Text(String(format: "%@ · %@ · %.2f GB · %@", model.runtime, model.license, model.diskSizeGB, model.validationStatus))
                    .font(.caption2)
                    .foregroundStyle(.secondary)
            }
            .padding(.vertical, 4)
        }
    }

    private var libraryView: some View {
        List(vm.assets) { asset in
            VStack(alignment: .leading, spacing: 6) {
                HStack(alignment: .top) {
                    VStack(alignment: .leading, spacing: 4) {
                        Text(asset.prompt).lineLimit(2).font(.callout)
                        Text("\(asset.width)×\(asset.height) · seed \(asset.seed) · \(asset.modelID) · \(asset.commercialStatus) \(asset.syntheticLabel ? "· synthetic" : "") \(asset.approved ? "· APPROVED" : "")")
                            .font(.caption2)
                            .foregroundStyle(.secondary)
                    }
                    Spacer()
                    Button("Reviews") {
                        Task { await vm.loadReviews(for: asset.id) }
                    }
                    Button("Export PNG") {
                        Task { await vm.exportAsset(asset) }
                    }
                    Button("Approve") {
                        Task { await vm.approveAsset(asset.id, commercialExport: false) }
                    }
                    Button("Commercial Export") {
                        Task { await vm.approveAsset(asset.id, commercialExport: true) }
                    }
                    .disabled(asset.commercialStatus != "allowed")
                    Button("Delete", role: .destructive) {
                        Task { await vm.deleteAsset(asset.id) }
                    }
                    .buttonStyle(.borderless)
                }
                if let reviews = vm.reviewsByAsset[asset.id] {
                    if reviews.isEmpty {
                        Text("No reviews recorded for this asset.")
                            .font(.caption2)
                            .foregroundStyle(.secondary)
                    } else {
                        ForEach(reviews) { r in
                            VStack(alignment: .leading, spacing: 2) {
                                Text("Review: \(r.verdict.uppercased()) (\(r.reviewerModel))")
                                    .font(.caption.bold())
                                if !r.evidence.isEmpty {
                                    Text("Evidence: \(r.evidence.joined(separator: "; "))")
                                        .font(.caption2)
                                        .foregroundStyle(.secondary)
                                }
                                if !r.issues.isEmpty {
                                    Text("Issues: \(r.issues.joined(separator: "; "))")
                                        .font(.caption2)
                                        .foregroundStyle(.orange)
                                }
                            }
                            .padding(6)
                            .background(Color.secondary.opacity(0.08))
                            .cornerRadius(6)
                        }
                    }
                }
            }
            .padding(.vertical, 4)
        }
    }

    private var settingsView: some View {
        Form {
            Section("Loopback API Connection") {
                TextField("Server URL (127.0.0.1 only)", text: $vm.serverURL)
                SecureField("Session Token", text: $vm.sessionToken)
                Button("Connect & Refresh") {
                    Task { await vm.refreshAll() }
                }
                .buttonStyle(.borderedProminent)
            }
            Section("Privacy & Safety") {
                Text("Tokens are kept in memory only and never logged. API requests are restricted to 127.0.0.1/localhost.")
                    .font(.caption)
                    .foregroundStyle(.secondary)
            }
        }
        .formStyle(.grouped)
    }

    private func statCard(_ title: String, _ value: String) -> some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(title).font(.caption).foregroundStyle(.secondary)
            Text(value).font(.title3.bold())
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(12)
        .background(Color.secondary.opacity(0.08))
        .cornerRadius(8)
    }
}
