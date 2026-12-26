import AVFoundation
import SwiftUI

/// Phase 9 — Campaign Orchestrator: guided persistent brief-to-delivery pipeline
/// covering storyboard, consistent images, QA, copy, narration, video, unified approval & ZIP export.
public struct CampaignsStudioView: View {
    @Environment(\.theme) private var theme
    @ObservedObject var vm: StudioViewModel

    @State private var campaigns: [CampaignRecord] = []
    @State private var selectedID: String?
    @State private var newName: String = ""
    @State private var newBrief: String = ""
    @State private var newLanguage: String = "tr"
    @State private var newAspect: String = "9:16"
    @State private var newScenes: Int = 3
    @State private var newCharID: String?
    @State private var newProdID: String?
    @State private var products: [ProductRecord] = []
    @State private var isWorking: Bool = false
    @State private var statusMsg: String?
    @State private var errMsg: String?
    @State private var pendingDelete: CampaignRecord?
    @State private var cachedPlayer: AVPlayer?
    @State private var cachedRenderID: String?

    public init(vm: StudioViewModel) {
        self.vm = vm
    }

    private var selected: CampaignRecord? {
        campaigns.first(where: { $0.id == selectedID }) ?? campaigns.first
    }

    public var body: some View {
        VStack(spacing: 0) {
            WorkspaceHeader(
                AppStrings.t("Campaigns", tr: "Kampanyalar"),
                subtitle: AppStrings.t(
                    "Guided brief-to-delivery pipeline: storyboard, consistent images, QA, narration, video & approved ZIP",
                    tr: "Uçtan uca kampanya hattı: storyboard, tutarlı görseller, QA, seslendirme, video ve onaylı ZIP"
                )
            ) {
                if isWorking { ProgressView().controlSize(.small) }
            }
            if let errMsg { ErrorBanner(message: errMsg) { self.errMsg = nil } }
            if let statusMsg {
                HStack {
                    Image(systemName: "checkmark.circle").foregroundStyle(theme.success)
                    Text(statusMsg).font(AppTypography.secondary).foregroundStyle(theme.textSecondary)
                    Spacer()
                }
                .padding(.horizontal, Spacing.lg).padding(.vertical, Spacing.xs).background(theme.elevated)
            }

            HSplitView {
                VStack(spacing: 0) {
                    List(campaigns, selection: $selectedID) { c in
                        VStack(alignment: .leading, spacing: 2) {
                            HStack {
                                Text(c.name).font(AppTypography.body.weight(.medium))
                                Spacer()
                                StatusBadge(c.status.uppercased(), tone: c.status == "approved" ? .success : (c.status == "running" ? .accent : .neutral))
                            }
                            Text("\(c.language.uppercased()) · \(c.aspect) · \(c.sceneCount) scenes · \(c.currentStage)")
                                .font(AppTypography.metadata).foregroundStyle(theme.textMuted)
                        }
                        .tag(c.id)
                    }
                    Divider()
                    VStack(spacing: Spacing.xs) {
                        TextField(AppStrings.t("Campaign name", tr: "Kampanya adı"), text: $newName).textFieldStyle(.roundedBorder)
                        TextField(AppStrings.t("Brief", tr: "Kampanya özeti"), text: $newBrief).textFieldStyle(.roundedBorder)
                        HStack(spacing: Spacing.xs) {
                            Picker("", selection: $newLanguage) {
                                Text("TR").tag("tr")
                                Text("EN").tag("en")
                            }.labelsHidden()
                            Picker("", selection: $newAspect) {
                                Text("9:16").tag("9:16")
                                Text("1:1").tag("1:1")
                                Text("16:9").tag("16:9")
                            }.labelsHidden()
                        }
                        HStack {
                            Text(AppStrings.t("Scenes", tr: "Sahne sayısı"))
                                .font(AppTypography.metadata)
                                .foregroundStyle(theme.textSecondary)
                            Spacer()
                            Text("\(newScenes)")
                                .font(AppTypography.mono)
                                .monospacedDigit()
                                .frame(minWidth: 18, alignment: .trailing)
                            Stepper("", value: $newScenes, in: 1...8)
                                .labelsHidden()
                                .fixedSize()
                        }
                        Picker(AppStrings.t("Character", tr: "Karakter"), selection: $newCharID) {
                            Text(AppStrings.t("No character", tr: "Karakter yok")).tag(String?.none)
                            ForEach(vm.characters) { c in Text(c.name).tag(Optional(c.id)) }
                        }
                        Picker(AppStrings.t("Product", tr: "Ürün"), selection: $newProdID) {
                            Text(AppStrings.t("No product", tr: "Ürün yok")).tag(String?.none)
                            ForEach(products) { p in Text(p.isLocked ? "🔒 \(p.name)" : p.name).tag(Optional(p.id)) }
                        }
                        if newCharID == nil && newProdID == nil {
                            Text(AppStrings.t("Tip: lock a product or character for consistent scenes.", tr: "İpucu: tutarlı sahneler için kilitli ürün veya karakter seçin."))
                                .font(AppTypography.metadata)
                                .foregroundStyle(theme.warning)
                                .frame(maxWidth: .infinity, alignment: .leading)
                        }
                        Button(AppStrings.t("Create Campaign", tr: "Kampanya Oluştur")) {
                            Task { await createCampaign() }
                        }
                        .buttonStyle(.borderedProminent).tint(theme.accent)
                        .disabled(newName.trimmingCharacters(in: .whitespaces).isEmpty || newBrief.trimmingCharacters(in: .whitespaces).isEmpty || isWorking)
                        .frame(maxWidth: .infinity, alignment: .trailing)
                    }
                    .padding(Spacing.sm).background(theme.surface)
                }
                .frame(minWidth: 260, maxWidth: 320)

                ScrollView {
                    if let c = selected {
                        VStack(alignment: .leading, spacing: Spacing.lg) {
                            HStack {
                                VStack(alignment: .leading, spacing: 4) {
                                    Text(c.name).font(AppTypography.sectionTitle)
                                    Text(c.brief).font(AppTypography.secondary).foregroundStyle(theme.textSecondary)
                                }
                                Spacer()
                                Button(AppStrings.t("Duplicate", tr: "Çoğalt")) { Task { await duplicateCampaign(c.id) } }
                                    .buttonStyle(.bordered)
                                Button(AppStrings.t("Delete", tr: "Sil"), role: .destructive) { pendingDelete = c }
                                    .buttonStyle(.bordered)
                            }

                            InspectorSection(AppStrings.t("Pipeline Steps", tr: "Üretim Aşamaları")) {
                                HStack(spacing: Spacing.sm) {
                                    Button(AppStrings.t("1. Plan Storyboard", tr: "1. Storyboard Planla")) {
                                        Task { await runStep("POST", path: "campaigns/\(c.id)/plan", body: [:], label: "Storyboard planned") }
                                    }
                                    .buttonStyle(.bordered).disabled(isWorking)
                                    Button(AppStrings.t("2. Generate Scenes", tr: "2. Sahneleri Üret")) {
                                        Task { await runStep("POST", path: "campaigns/\(c.id)/generate-scenes", body: [:], label: "Scene jobs queued") }
                                    }
                                    .buttonStyle(.bordered).disabled(isWorking)
                                    Button(AppStrings.t("3. Narrate", tr: "3. Seslendir")) {
                                        Task { await runStep("POST", path: "campaigns/\(c.id)/narrate", body: [:], label: "Narration generated") }
                                    }
                                    .buttonStyle(.bordered).disabled(isWorking)
                                    Button(AppStrings.t("4. Assemble Video", tr: "4. Video Oluştur")) {
                                        Task { await runStep("POST", path: "campaigns/\(c.id)/assemble-video", body: ["scene_duration_s": 3.0, "quality": "720p"], label: "Video assembled") }
                                    }
                                    .buttonStyle(.bordered).disabled(isWorking)
                                    Button(AppStrings.t("5. Approve", tr: "5. Onayla")) {
                                        Task { await runStep("POST", path: "campaigns/\(c.id)/approve", body: ["approved": true], label: "Campaign approved") }
                                    }
                                    .buttonStyle(.borderedProminent).tint(theme.accent).disabled(isWorking)
                                }
                                HStack(spacing: Spacing.sm) {
                                    Button(AppStrings.t("Run Auto", tr: "Otomatik Çalıştır")) {
                                        Task { await runStep("POST", path: "campaigns/\(c.id)/run-auto", body: [:], label: "Auto execution started") }
                                    }
                                    .buttonStyle(.borderedProminent).tint(theme.accent).disabled(isWorking)
                                    Button(AppStrings.t("Auto-Advance", tr: "Sonraki Aşama")) {
                                        Task { await runStep("POST", path: "campaigns/\(c.id)/advance", body: [:], label: "Advanced campaign stage") }
                                    }
                                    .buttonStyle(.bordered).disabled(isWorking)
                                    Button(AppStrings.t("Cancel", tr: "Durdur"), role: .destructive) {
                                        Task { await runStep("POST", path: "campaigns/\(c.id)/cancel", label: "Campaign cancelled") }
                                    }
                                    .buttonStyle(.bordered).disabled(isWorking || c.status == "cancelled")
                                    Button(AppStrings.t("Resume", tr: "Devam Et")) {
                                        Task { await runStep("POST", path: "campaigns/\(c.id)/resume", label: "Campaign resumed") }
                                    }
                                    .buttonStyle(.bordered).disabled(isWorking || c.status != "cancelled")
                                    Spacer()
                                    Button(AppStrings.t("Export Internal ZIP", tr: "Dahili ZIP")) {
                                        Task { await exportZip(c.id, mode: "internal") }
                                    }
                                    .buttonStyle(.bordered).disabled(isWorking)
                                    Button(AppStrings.t("Export Commercial ZIP", tr: "Ticari ZIP")) {
                                        Task { await exportZip(c.id, mode: "commercial") }
                                    }
                                    .buttonStyle(.bordered).disabled(isWorking)
                                }
                            }

                            if !c.adCopy.isEmpty || !c.narrationScript.isEmpty {
                                InspectorSection(AppStrings.t("Copy & Narration", tr: "Reklam Metni & Seslendirme")) {
                                    if !c.adCopy.isEmpty { Text(c.adCopy).font(AppTypography.body) }
                                    if !c.narrationScript.isEmpty { Text(c.narrationScript).font(AppTypography.metadata).foregroundStyle(theme.textSecondary) }
                                }
                            }

                            if let rid = c.videoRenderID {
                                InspectorSection(AppStrings.t("Video Preview", tr: "Video Önizleme")) {
                                    Group {
                                        if let player = cachedPlayer, cachedRenderID == rid {
                                            AppKitVideoPlayer(player: player)
                                        } else {
                                            ProgressView(AppStrings.t("Loading authenticated video…", tr: "Video yükleniyor…"))
                                                .frame(maxWidth: .infinity)
                                        }
                                    }
                                    .frame(height: 280)
                                    .background(Color.black)
                                    .cornerRadius(Radii.preview)
                                    .task(id: rid) { await loadCampaignVideo(renderID: rid) }
                                }
                            }

                            InspectorSection(AppStrings.t("Campaign Items (\(c.items.count))", tr: "Kampanya Öğeleri (\(c.items.count))")) {
                                if c.items.isEmpty {
                                    Text(AppStrings.t("No generated items yet.", tr: "Henüz üretilmiş öğe yok."))
                                        .font(AppTypography.secondary).foregroundStyle(theme.textMuted)
                                } else {
                                    ForEach(c.items) { item in
                                        HStack(spacing: Spacing.sm) {
                                            if let aid = item.assetID {
                                                Group {
                                                    if let img = vm.thumbnails[aid] {
                                                        Image(nsImage: img).resizable().scaledToFill()
                                                    } else {
                                                        theme.elevated.task(id: aid) { await vm.loadThumbnail(for: aid) }
                                                    }
                                                }
                                                .frame(width: 44, height: 44).clipped().cornerRadius(6)
                                            }
                                            Text("#\(item.sceneIndex + 1) · \(item.kind)").font(AppTypography.mono)
                                            if let aid = item.assetID {
                                                Text(String(aid.prefix(8))).font(AppTypography.mono).foregroundStyle(theme.textMuted)
                                            }
                                            Spacer()
                                            StatusBadge(item.qaStatus.uppercased(), tone: item.qaStatus == "passed" ? .success : (item.qaStatus == "inconsistent" ? .error : (item.qaStatus == "uncertain" ? .warning : .neutral)))
                                            Button(AppStrings.t("VLM QA", tr: "VLM QA")) {
                                                Task { await runStep("POST", path: "campaigns/\(c.id)/qa", body: ["item_id": item.id, "run_vlm": true], label: "VLM QA completed") }
                                            }
                                            .buttonStyle(.bordered).controlSize(.small).disabled(isWorking || item.assetID == nil)
                                            Button(AppStrings.t("Pass QA", tr: "QA Geç")) {
                                                Task { await runStep("POST", path: "campaigns/\(c.id)/qa", body: ["item_id": item.id, "status": "passed", "summary": "QA passed by owner"], label: "Marked QA passed") }
                                            }
                                            .buttonStyle(.bordered).controlSize(.small).disabled(isWorking)
                                            Button(AppStrings.t("Flag", tr: "Tutarsız")) {
                                                Task { await runStep("POST", path: "campaigns/\(c.id)/qa", body: ["item_id": item.id, "status": "inconsistent", "summary": "Owner flagged inconsistent"], label: "Marked inconsistent") }
                                            }
                                            .buttonStyle(.bordered).controlSize(.small).disabled(isWorking)
                                            Button(AppStrings.t("Regen", tr: "Yeniden")) {
                                                Task { await runStep("POST", path: "campaigns/\(c.id)/items/\(item.id)/regenerate", body: [:], label: "Scene regeneration queued") }
                                            }
                                            .buttonStyle(.bordered).controlSize(.small).disabled(isWorking)
                                        }
                                    }
                                }
                            }
                        }
                        .padding(Spacing.xl)
                    } else {
                        EmptyStateCard(
                            icon: "rectangle.stack.badge.play",
                            title: AppStrings.t("No Campaign Selected", tr: "Kampanya Seçilmedi"),
                            message: AppStrings.t("Create a campaign linking a character and locked product to produce a complete package.", tr: "Tam bir paket üretmek için karakter ve kilitli ürün bağlı bir kampanya oluşturun.")
                        )
                    }
                }
            }
        }
        .background(theme.canvas)
        .task { await reload() }
        .task(id: selected?.status == "running") {
            while !Task.isCancelled && selected?.status == "running" {
                try? await Task.sleep(nanoseconds: 2_000_000_000)
                await reload()
            }
        }
        .confirmationDialog(
            AppStrings.t("Delete campaign?", tr: "Kampanya silinsin mi?"),
            isPresented: Binding(get: { pendingDelete != nil }, set: { if !$0 { pendingDelete = nil } })
        ) {
            if let c = pendingDelete {
                Button(AppStrings.t("Delete", tr: "Sil"), role: .destructive) {
                    Task { await deleteCampaign(c.id) }
                    pendingDelete = nil
                }
            }
            Button(AppStrings.t("Cancel", tr: "İptal"), role: .cancel) { pendingDelete = nil }
        }
    }

    private func request(_ method: String, path: String, query: [String: String] = [:], body: [String: Any]? = nil) async throws -> Data {
        guard let base = URL(string: vm.serverURL) else { throw URLError(.badURL) }
        var url = base.appendingPathComponent(path)
        if !query.isEmpty, var comps = URLComponents(url: url, resolvingAgainstBaseURL: false) {
            comps.queryItems = query.map { URLQueryItem(name: $0.key, value: $0.value) }
            if let built = comps.url { url = built }
        }
        var req = URLRequest(url: url)
        req.httpMethod = method
        req.setValue("Bearer \(vm.sessionToken)", forHTTPHeaderField: "Authorization")
        if let body {
            req.setValue("application/json", forHTTPHeaderField: "Content-Type")
            req.httpBody = try JSONSerialization.data(withJSONObject: body)
        }
        let (data, resp) = try await URLSession.shared.data(for: req)
        if let http = resp as? HTTPURLResponse, !(200...299).contains(http.statusCode) {
            let text = String(data: data, encoding: .utf8) ?? "HTTP \(http.statusCode)"
            throw NSError(domain: "Campaigns", code: http.statusCode, userInfo: [NSLocalizedDescriptionKey: friendlyAPIError(text)])
        }
        return data
    }

    private func loadCampaignVideo(renderID: String) async {
        do {
            let data = try await request("GET", path: "video/renders/\(renderID)/export", query: ["mode": "internal"])
            let tmp = FileManager.default.temporaryDirectory.appendingPathComponent("mygent_camp_\(renderID).mp4")
            try data.write(to: tmp, options: .atomic)
            cachedPlayer = AVPlayer(url: tmp)
            cachedRenderID = renderID
        } catch { errMsg = error.localizedDescription }
    }

    private func reload() async {
        guard vm.isConnected else { return }
        do {
            async let cData = request("GET", path: "campaigns")
            async let pData = request("GET", path: "products")
            campaigns = try JSONDecoder().decode([CampaignRecord].self, from: try await cData)
            products = try JSONDecoder().decode([ProductRecord].self, from: try await pData)
            if selectedID == nil { selectedID = campaigns.first?.id }
        } catch { errMsg = error.localizedDescription }
    }

    private func createCampaign() async {
        isWorking = true; errMsg = nil
        defer { isWorking = false }
        do {
            var body: [String: Any] = ["name": newName, "brief": newBrief, "language": newLanguage, "aspect": newAspect, "scene_count": newScenes]
            if let pid = vm.selectedProjectID { body["project_id"] = pid }
            if let cid = newCharID { body["character_id"] = cid }
            if let prod = newProdID { body["product_id"] = prod }
            let data = try await request("POST", path: "campaigns", body: body)
            let created = try JSONDecoder().decode(CampaignRecord.self, from: data)
            campaigns.insert(created, at: 0)
            selectedID = created.id
            newName = ""; newBrief = ""
            statusMsg = AppStrings.t("Created campaign \(created.name).", tr: "\(created.name) oluşturuldu.")
        } catch { errMsg = error.localizedDescription }
    }

    private func duplicateCampaign(_ id: String) async {
        do {
            let data = try await request("POST", path: "campaigns/\(id)/duplicate")
            let dup = try JSONDecoder().decode(CampaignRecord.self, from: data)
            campaigns.insert(dup, at: 0)
            selectedID = dup.id
        } catch { errMsg = error.localizedDescription }
    }

    private func deleteCampaign(_ id: String) async {
        do {
            _ = try await request("DELETE", path: "campaigns/\(id)")
            campaigns.removeAll { $0.id == id }
            if selectedID == id { selectedID = campaigns.first?.id }
        } catch { errMsg = error.localizedDescription }
    }

    private func runStep(_ method: String, path: String, body: [String: Any]? = nil, label: String) async {
        isWorking = true; errMsg = nil
        defer { isWorking = false }
        do {
            _ = try await request(method, path: path, body: body)
            statusMsg = label
            await reload()
        } catch { errMsg = error.localizedDescription }
    }

    private func exportZip(_ id: String, mode: String) async {
        isWorking = true; errMsg = nil
        defer { isWorking = false }
        do {
            let data = try await request("GET", path: "campaigns/\(id)/export", query: ["mode": mode])
            let url = FileManager.default.urls(for: .downloadsDirectory, in: .userDomainMask).first!
                .appendingPathComponent("campaign_\(id.prefix(8))_\(mode).zip")
            try data.write(to: url)
            statusMsg = AppStrings.t("Saved \(url.lastPathComponent) to Downloads.", tr: "\(url.lastPathComponent) İndirilenler klasörüne kaydedildi.")
        } catch { errMsg = error.localizedDescription }
    }
}
