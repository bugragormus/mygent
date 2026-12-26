import SwiftUI

// MARK: - Model Hub (Installed / Discover / Downloads)
public struct ModelHubView: View {
    @Environment(\.theme) private var theme
    @ObservedObject var vm: StudioViewModel
    @State private var tab: Int = 0
    @State private var query: String = "mlx"
    @State private var confirmDownload: ModelStatusRecord?

    public init(vm: StudioViewModel) {
        self.vm = vm
    }

    public var body: some View {
        VStack(spacing: 0) {
            let cachedCount = vm.modelStatuses.filter { $0.locallyCached }.count
            WorkspaceHeader(
                AppStrings.t("Model Hub", tr: "Model Merkezi"),
                subtitle: AppStrings.t(
                    "\(cachedCount) installed · \(vm.modelStatuses.count) registered · HF discovery & verified downloads",
                    tr: "\(cachedCount) kurulu · \(vm.modelStatuses.count) kayıtlı · HF keşfi ve doğrulanmış indirmeler"
                )
            ) {
                Picker("", selection: $tab) {
                    Text(AppStrings.t("Installed", tr: "Kurulu")).tag(0)
                    Text(AppStrings.t("Discover", tr: "Keşfet")).tag(1)
                    Text(AppStrings.t("Downloads", tr: "İndirmeler")).tag(2)
                }
                .pickerStyle(.segmented)
                .frame(width: 280)
            }

            switch tab {
            case 0:
                installedList
            case 1:
                discoverView
            default:
                downloadsView
            }
        }
        .background(theme.canvas)
        .confirmationDialog(
            AppStrings.t("Download pinned model?", tr: "Sabitlenmiş revizyon indirilsin mi?"),
            isPresented: Binding(get: { confirmDownload != nil }, set: { if !$0 { confirmDownload = nil } }),
            titleVisibility: .visible
        ) {
            if let m = confirmDownload {
                Button(AppStrings.t("Download (\(String(format: "%.2f GB", m.diskSizeGB)))", tr: "İndir (\(String(format: "%.2f GB", m.diskSizeGB)))")) {
                    Task { await vm.startModelDownload(m.id) }
                    confirmDownload = nil
                }
            }
            Button(AppStrings.t("Cancel", tr: "İptal"), role: .cancel) { confirmDownload = nil }
        } message: {
            if let m = confirmDownload {
                Text("\(m.repo)\nRev: \(m.revision.prefix(12)) · License: \(m.license)")
            }
        }
    }

    private var installedList: some View {
        Group {
            if vm.modelStatuses.isEmpty {
                EmptyStateCard(
                    icon: "shippingbox",
                    title: AppStrings.t("No Models Loaded", tr: "Model Bulunamadı"),
                    message: AppStrings.t("Connect to the local API to inspect installed and supported models.", tr: "Kurulu ve desteklenen modelleri görmek için yerel API'ye bağlanın.")
                )
            } else {
                List(vm.modelStatuses) { m in
                    HStack(alignment: .top, spacing: Spacing.md) {
                        VStack(alignment: .leading, spacing: 4) {
                            HStack(spacing: 6) {
                                Text(m.id).font(AppTypography.body.weight(.semibold)).foregroundStyle(theme.textPrimary)
                                StatusBadge(m.compatibilityStatus.uppercased(), tone: toneForCompatibility(m.compatibilityStatus))
                                StatusBadge(m.commercialStatus.uppercased(), tone: m.commercialStatus == "allowed" ? .success : .warning)
                                if m.locallyCached {
                                    StatusBadge("CACHED", tone: .accent)
                                }
                            }
                            Text(m.repo).font(AppTypography.mono).foregroundStyle(theme.textSecondary)
                            Text(String(format: "%@ · %@ · %.2f GB · rev %@", m.runtime, m.license, m.diskSizeGB, String(m.revision.prefix(10))))
                                .font(AppTypography.metadata)
                                .foregroundStyle(theme.textMuted)
                        }
                        Spacer()
                        if m.revision != "unpinned" {
                            Button(m.locallyCached ? AppStrings.t("Verify", tr: "Doğrula") : AppStrings.t("Download", tr: "İndir")) {
                                confirmDownload = m
                            }
                            .buttonStyle(.bordered)
                        } else {
                            StatusBadge(AppStrings.t("UNPINNED", tr: "SABİTSİZ"), tone: .warning)
                        }
                    }
                    .padding(.vertical, 4)
                    .listRowBackground(theme.surface)
                }
                .scrollContentBackground(.hidden)
            }
        }
    }

    private var discoverView: some View {
        VStack(spacing: 0) {
            HStack(spacing: Spacing.sm) {
                TextField(AppStrings.t("Search Hugging Face models…", tr: "Hugging Face modellerinde ara…"), text: $query)
                    .textFieldStyle(.roundedBorder)
                    .onSubmit { Task { await vm.searchHub(query: query) } }
                Button(AppStrings.t("Search", tr: "Ara")) {
                    Task { await vm.searchHub(query: query) }
                }
                .buttonStyle(.borderedProminent)
                .tint(theme.accent)
                .disabled(!vm.isConnected || query.trimmingCharacters(in: .whitespaces).isEmpty)
            }
            .padding(Spacing.md)
            .background(theme.surface)

            if vm.hubResults.isEmpty {
                EmptyStateCard(
                    icon: "magnifyingglass",
                    title: AppStrings.t("Discover Models", tr: "Model Keşfet"),
                    message: AppStrings.t("Search Hugging Face Hub (online). Arbitrary repos are never assumed executable.", tr: "Hugging Face üzerinde arayın (çevrimiçi). Rastgele repolar çalıştırılabilir kabul edilmez.")
                )
            } else {
                List(vm.hubResults) { item in
                    VStack(alignment: .leading, spacing: 4) {
                        HStack {
                            Text(item.repo).font(AppTypography.body.weight(.medium))
                            Spacer()
                            StatusBadge(item.compatibilityStatus.uppercased(), tone: toneForCompatibility(item.compatibilityStatus))
                        }
                        Text("\(item.runtime) · \(item.architecture) · \(item.license) · rev \(item.revision.prefix(10))")
                            .font(AppTypography.mono)
                            .foregroundStyle(theme.textSecondary)
                        Text(item.runtimeRequirements)
                            .font(AppTypography.metadata)
                            .foregroundStyle(theme.textMuted)
                    }
                    .padding(.vertical, 3)
                    .listRowBackground(theme.surface)
                }
                .scrollContentBackground(.hidden)
            }
        }
    }

    private var downloadsView: some View {
        Group {
            if vm.modelDownloads.isEmpty {
                EmptyStateCard(
                    icon: "arrow.down.circle",
                    title: AppStrings.t("No Downloads", tr: "İndirme Yok"),
                    message: AppStrings.t("Verified model download and integrity jobs appear here.", tr: "Doğrulanmış model indirme ve bütünlük işleri burada görünür.")
                )
            } else {
                List(vm.modelDownloads) { dl in
                    HStack {
                        VStack(alignment: .leading, spacing: 4) {
                            Text(dl.modelID).font(AppTypography.body.weight(.semibold))
                            Text("\(dl.status.uppercased()) · \(Int(dl.progress * 100))% · rev \(dl.revision.prefix(10))")
                                .font(AppTypography.mono)
                                .foregroundStyle(theme.textSecondary)
                            if let cs = dl.checksum {
                                Text("SHA-256: \(cs.prefix(20))…").font(AppTypography.mono).foregroundStyle(theme.success)
                            }
                            if let err = dl.errorMessage {
                                Text(err).font(AppTypography.metadata).foregroundStyle(theme.error)
                            }
                        }
                        Spacer()
                        if dl.status == "downloading" || dl.status == "queued" || dl.status == "verifying" {
                            Button(AppStrings.t("Cancel", tr: "İptal")) {
                                Task { await vm.cancelModelDownload(dl.id) }
                            }
                        } else if dl.status == "failed" || dl.status == "cancelled" {
                            Button(AppStrings.t("Resume", tr: "Devam Et")) {
                                Task { await vm.resumeModelDownload(dl.id) }
                            }
                        }
                    }
                    .listRowBackground(theme.surface)
                }
                .scrollContentBackground(.hidden)
            }
        }
    }

    private func toneForCompatibility(_ status: String) -> BadgeTone {
        switch status {
        case "installed": return .success
        case "supported": return .accent
        case "experimental", "unverified": return .warning
        default: return .error
        }
    }
}

// MARK: - Workflows (Definition List & Detail — No Graph Editor)
public struct WorkflowsView: View {
    @Environment(\.theme) private var theme
    @ObservedObject var vm: StudioViewModel
    @State private var selectedID: String?
    @State private var pendingDelete: WorkflowDefinitionRecord?

    public init(vm: StudioViewModel) {
        self.vm = vm
    }

    public var body: some View {
        VStack(spacing: 0) {
            WorkspaceHeader(
                AppStrings.t("Workflows", tr: "İş Akışları"),
                subtitle: AppStrings.t("Versioned campaign workflow definitions", tr: "Sürümlü kampanya iş akışı şemaları")
            )
            HSplitView {
                List(vm.workflowDefinitions, selection: $selectedID) { def in
                    VStack(alignment: .leading, spacing: 2) {
                        Text(def.name).font(AppTypography.body.weight(.medium))
                        Text("v\(def.version) · \(def.steps.count) steps").font(AppTypography.metadata).foregroundStyle(theme.textMuted)
                    }
                    .tag(def.id)
                }
                .frame(minWidth: 240, maxWidth: 300)

                ScrollView {
                    if let def = vm.workflowDefinitions.first(where: { $0.id == selectedID }) ?? vm.workflowDefinitions.first {
                        VStack(alignment: .leading, spacing: Spacing.lg) {
                            HStack {
                                VStack(alignment: .leading, spacing: 4) {
                                    Text(def.name).font(AppTypography.sectionTitle)
                                    Text(def.description).font(AppTypography.secondary).foregroundStyle(theme.textSecondary)
                                    Text("ID: \(def.id) · Entry: \(def.entryStepID) · v\(def.version)")
                                        .font(AppTypography.mono)
                                        .foregroundStyle(theme.textMuted)
                                }
                                Spacer()
                                Button(AppStrings.t("Delete", tr: "Sil"), role: .destructive) {
                                    pendingDelete = def
                                }
                                .buttonStyle(.bordered)
                            }
                            ForEach(def.steps) { step in
                                InspectorSection("\(step.id) → \(step.agentID)") {
                                    Text("Capability: \(step.capability)").font(AppTypography.mono)
                                    Text("on_success: \(step.onSuccess) · on_failure: \(step.onFailure) · max_retries: \(step.maxRetries)")
                                        .font(AppTypography.mono)
                                        .foregroundStyle(theme.textSecondary)
                                    if let r = step.onRetry {
                                        Text("on_retry: \(r)").font(AppTypography.mono).foregroundStyle(theme.warning)
                                    }
                                }
                            }
                        }
                        .padding(Spacing.xl)
                    } else {
                        EmptyStateCard(
                            icon: "point.3.connected.trianglepath.dotted",
                            title: AppStrings.t("No Workflow Definitions", tr: "İş Akışı Tanımı Yok"),
                            message: AppStrings.t("Connect to load versioned workflow definitions.", tr: "Sürümlü iş akışı tanımlarını görmek için bağlanın.")
                        )
                    }
                }
            }
        }
        .background(theme.canvas)
        .confirmationDialog(
            AppStrings.t("Delete workflow definition?", tr: "İş akışı tanımı silinsin mi?"),
            isPresented: Binding(get: { pendingDelete != nil }, set: { if !$0 { pendingDelete = nil } })
        ) {
            if let def = pendingDelete {
                Button(AppStrings.t("Delete", tr: "Sil"), role: .destructive) {
                    Task { await vm.deleteWorkflowDefinition(def.id) }
                    pendingDelete = nil
                }
            }
            Button(AppStrings.t("Cancel", tr: "İptal"), role: .cancel) { pendingDelete = nil }
        }
    }
}

// MARK: - Quality Lab (Review Browser — Subjective vs Measured)
public struct QualityLabView: View {
    @Environment(\.theme) private var theme
    @ObservedObject var vm: StudioViewModel

    public init(vm: StudioViewModel) {
        self.vm = vm
    }

    public var body: some View {
        VStack(spacing: 0) {
            WorkspaceHeader(
                AppStrings.t("Quality Lab", tr: "Kalite Laboratuvarı"),
                subtitle: AppStrings.t("Measured metrics separated from subjective AI assessments", tr: "Ölçülen metrikler ve öznel yapay zeka değerlendirmeleri ayrı")
            )
            HSplitView {
                List(vm.assets, selection: $vm.selectedAssetID) { asset in
                    HStack(spacing: Spacing.sm) {
                        if let img = vm.thumbnails[asset.id] {
                            Image(nsImage: img).resizable().scaledToFill().frame(width: 40, height: 40).clipped().cornerRadius(4)
                        } else {
                            RoundedRectangle(cornerRadius: 4).fill(theme.elevated).frame(width: 40, height: 40)
                                .task(id: asset.id) { await vm.loadThumbnail(for: asset.id) }
                        }
                        VStack(alignment: .leading, spacing: 2) {
                            Text(asset.prompt).font(AppTypography.secondary).lineLimit(1)
                            Text("\(asset.width)×\(asset.height) · seed \(asset.seed)").font(AppTypography.mono).foregroundStyle(theme.textMuted)
                        }
                    }
                    .tag(asset.id)
                }
                .frame(minWidth: 260, maxWidth: 340)

                ScrollView {
                    if let asset = vm.assets.first(where: { $0.id == vm.selectedAssetID }) ?? vm.assets.first {
                        VStack(alignment: .leading, spacing: Spacing.lg) {
                            // Large crisp image preview
                            ZStack {
                                RoundedRectangle(cornerRadius: Radii.preview)
                                    .fill(theme.surface)
                                if let fullImg = vm.previewImage, vm.selectedAssetID == asset.id {
                                    Image(nsImage: fullImg)
                                        .resizable()
                                        .scaledToFit()
                                        .cornerRadius(Radii.preview)
                                        .padding(Spacing.sm)
                                } else if let thumb = vm.thumbnails[asset.id] {
                                    Image(nsImage: thumb)
                                        .resizable()
                                        .scaledToFit()
                                        .cornerRadius(Radii.preview)
                                        .padding(Spacing.sm)
                                } else {
                                    ProgressView()
                                }
                            }
                            .frame(maxWidth: .infinity, minHeight: 320, maxHeight: 460)
                            .overlay(RoundedRectangle(cornerRadius: Radii.preview).stroke(theme.border, lineWidth: 1))
                            .task(id: asset.id) {
                                vm.selectedAssetID = asset.id
                                await vm.loadPreview(for: asset.id)
                            }

                            InspectorSection(AppStrings.t("Measured Technical Properties", tr: "Ölçülen Teknik Özellikler")) {
                                Text("Resolution: \(asset.width)×\(asset.height) · Bytes: \(asset.byteSize) · Seed: \(asset.seed)").font(AppTypography.mono)
                                Text("Model: \(asset.modelID) · Rev: \(asset.modelRevision.prefix(12))").font(AppTypography.mono).foregroundStyle(theme.textSecondary)
                                Text("SHA-256: \(asset.sha256.prefix(24))…").font(AppTypography.mono).foregroundStyle(theme.textMuted)
                            }
                            InspectorSection(AppStrings.t("AI Subjective Reviews (Uncalibrated)", tr: "Yapay Zeka Öznel Değerlendirmeleri")) {
                                if let reviews = vm.reviewsByAsset[asset.id] {
                                    if reviews.isEmpty {
                                        Text(AppStrings.t("No reviews recorded for this asset.", tr: "Bu görsel için değerlendirme kaydı yok."))
                                            .font(AppTypography.secondary)
                                            .foregroundStyle(theme.textSecondary)
                                    } else {
                                        ForEach(reviews) { r in
                                            VStack(alignment: .leading, spacing: 4) {
                                                HStack {
                                                    StatusBadge(r.verdict.uppercased(), tone: r.verdict == "pass" ? .success : (r.verdict == "retry" ? .warning : .neutral))
                                                    Text(r.reviewerModel).font(AppTypography.mono).foregroundStyle(theme.textMuted)
                                                }
                                                ForEach(r.evidence, id: \.self) { e in
                                                    Text("• \(e)").font(AppTypography.secondary).foregroundStyle(theme.textSecondary)
                                                }
                                                ForEach(r.issues, id: \.self) { i in
                                                    Text("⚠ \(i)").font(AppTypography.secondary).foregroundStyle(theme.warning)
                                                }
                                            }
                                            .padding(.vertical, 4)
                                        }
                                    }
                                } else {
                                    Button(AppStrings.t("Load Reviews", tr: "Değerlendirmeleri Yükle")) {
                                        Task { await vm.loadReviews(for: asset.id) }
                                    }
                                    .buttonStyle(.bordered)
                                }
                            }
                            InspectorSection(AppStrings.t("PhotoAgent Aesthetic Reward (1–5, Uncalibrated)", tr: "PhotoAgent Estetik Puanı (1–5, Kalibre Edilmemiş)")) {
                                if let pa = vm.photoAgentByAsset[asset.id] {
                                    HStack {
                                        StatusBadge(
                                            pa.parsedRating.map { "\($0) / 5" } ?? "INVALID",
                                            tone: (pa.parsedRating ?? 0) >= 3 ? .success : .warning
                                        )
                                        Text("\(pa.durationMS) ms · \(pa.quantization)")
                                            .font(AppTypography.mono).foregroundStyle(theme.textMuted)
                                    }
                                    if let t = pa.normalizedLinearTransform {
                                        Text(String(format: "Linear transform (rating-1)/4: %.2f (not a probability)", t))
                                            .font(AppTypography.metadata).foregroundStyle(theme.textSecondary)
                                    }
                                    Text("Raw: \(pa.rawResponse) · Status: \(pa.parsingStatus)")
                                        .font(AppTypography.mono).foregroundStyle(theme.textMuted)
                                    Text("Model: \(pa.modelID) · Rev: \(pa.modelRevision.prefix(12))")
                                        .font(AppTypography.mono).foregroundStyle(theme.textMuted)
                                }
                                Button(AppStrings.t("Evaluate with PhotoAgent", tr: "PhotoAgent ile Değerlendir")) {
                                    Task { _ = try? await vm.evaluateAesthetic(for: asset.id) }
                                }
                                .buttonStyle(.bordered)
                                .disabled(!vm.isConnected)
                            }
                            HStack {
                                Button(AppStrings.t("Human Approve (Internal)", tr: "İnsan Onayı (Dahili)")) {
                                    Task { await vm.approveAsset(asset.id, commercialExport: false) }
                                }
                                .buttonStyle(.borderedProminent)
                                .tint(theme.accent)
                                Spacer()
                                StatusBadge(asset.approved ? "APPROVED" : "PENDING HUMAN REVIEW", tone: asset.approved ? .success : .warning)
                            }
                        }
                        .padding(Spacing.xl)
                        .task(id: asset.id) { await vm.loadReviews(for: asset.id) }
                    } else {
                        EmptyStateCard(
                            icon: "checkmark.seal",
                            title: AppStrings.t("No Assets to Review", tr: "İncelenecek Görsel Yok"),
                            message: AppStrings.t("Generate an image or run a campaign to inspect quality reviews.", tr: "Kalite değerlendirmelerini incelemek için görsel üretin.")
                        )
                    }
                }
            }
        }
        .background(theme.canvas)
    }
}
