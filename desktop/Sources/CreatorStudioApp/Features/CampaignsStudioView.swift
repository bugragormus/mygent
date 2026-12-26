import AVFoundation
import SwiftUI

/// Apple-standard guided 4-step Campaign Studio.
/// Default view presents one calm, obvious next step at a time:
///   1. Product & Idea  →  2. Format  →  3. Scenes  →  4. Video & Download
/// All manual/developer pipeline controls remain accessible under collapsed "Advanced Controls".
public struct CampaignsStudioView: View {
    @Environment(\.theme) private var theme
    @ObservedObject var vm: StudioViewModel

    @State private var campaigns: [CampaignRecord] = []
    @State private var products: [ProductRecord] = []
    @State private var selectedID: String?
    @State private var isCreatingNew: Bool = false
    @State private var wizardStep: Int = 1

    // New campaign draft
    @State private var newName: String = ""
    @State private var newBrief: String = ""
    @State private var newLanguage: String = "tr"
    @State private var newAspect: String = "9:16"
    @State private var newScenes: Int = 3
    @State private var newCharID: String?
    @State private var newProdID: String?

    @State private var showAdvanced: Bool = false
    @State private var draftStoryboard: [CampaignStoryboardScene] = []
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
        guard !isCreatingNew else { return nil }
        return campaigns.first(where: { $0.id == selectedID }) ?? campaigns.first
    }

    private var lockedProducts: [ProductRecord] {
        products.filter { $0.isLocked }
    }

    public var body: some View {
        VStack(spacing: 0) {
            if let errMsg { ErrorBanner(message: errMsg) { self.errMsg = nil } }
            if let statusMsg {
                HStack(spacing: 8) {
                    Image(systemName: "checkmark.circle.fill").foregroundStyle(theme.success)
                    Text(statusMsg).font(AppTypography.secondary).foregroundStyle(theme.textSecondary)
                    Spacer()
                    Button { self.statusMsg = nil } label: { Image(systemName: "xmark") }.buttonStyle(.plain)
                }
                .padding(.horizontal, Spacing.lg)
                .padding(.vertical, 8)
                .background(theme.elevated)
            }

            HSplitView {
                // Left Sidebar: Clean Campaign List + New Campaign button
                VStack(spacing: 0) {
                    HStack {
                        Text(AppStrings.t("Campaigns", tr: "Kampanyalar"))
                            .font(.system(size: 14, weight: .semibold))
                        Spacer()
                        Button {
                            beginNewCampaign()
                        } label: {
                            Image(systemName: "plus")
                                .font(.system(size: 13, weight: .semibold))
                        }
                        .buttonStyle(.borderedProminent)
                        .controlSize(.small)
                        .tint(theme.accent)
                        .help(AppStrings.t("New Campaign", tr: "Yeni Kampanya"))
                    }
                    .padding(.horizontal, 14)
                    .padding(.vertical, 12)

                    Divider()

                    if campaigns.isEmpty {
                        VStack(spacing: 8) {
                            Spacer()
                            Image(systemName: "rectangle.stack")
                                .font(.title2).foregroundStyle(theme.textMuted)
                            Text(AppStrings.t("No campaigns yet", tr: "Henüz kampanya yok"))
                                .font(AppTypography.secondary).foregroundStyle(theme.textMuted)
                            Spacer()
                        }
                        .frame(maxWidth: .infinity)
                    } else {
                        List(campaigns, selection: Binding(
                            get: { isCreatingNew ? nil : selectedID },
                            set: { id in
                                selectedID = id
                                isCreatingNew = false
                            }
                        )) { c in
                            HStack(spacing: 10) {
                                Circle()
                                    .fill(statusColor(c.status))
                                    .frame(width: 8, height: 8)
                                VStack(alignment: .leading, spacing: 2) {
                                    Text(c.name)
                                        .font(AppTypography.body.weight(.medium))
                                        .lineLimit(1)
                                    Text("\(friendlyStatus(c.status)) · \(c.aspect) · \(c.language.uppercased())")
                                        .font(AppTypography.metadata)
                                        .foregroundStyle(theme.textMuted)
                                }
                                Spacer()
                            }
                            .padding(.vertical, 3)
                            .tag(c.id)
                        }
                    }

                    Divider()

                    Button {
                        beginNewCampaign()
                    } label: {
                        Label(AppStrings.t("New Campaign", tr: "Yeni Kampanya"), systemImage: "plus.circle.fill")
                            .frame(maxWidth: .infinity)
                    }
                    .buttonStyle(.bordered)
                    .padding(12)
                }
                .frame(minWidth: 230, idealWidth: 260, maxWidth: 300)
                .background(theme.sidebar)

                // Main Content Canvas
                ScrollView {
                    if isCreatingNew || campaigns.isEmpty {
                        newCampaignWizard
                    } else if let c = selected {
                        campaignWorkspace(c)
                    }
                }
                .frame(maxWidth: .infinity, maxHeight: .infinity)
                .background(theme.canvas)
            }
        }
        .background(theme.canvas)
        .task(id: vm.isConnected) {
            guard vm.isConnected else { return }
            await reload()
        }
        .task(id: selected?.status == "running") {
            while !Task.isCancelled && selected?.status == "running" {
                try? await Task.sleep(nanoseconds: 2_500_000_000)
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

    // MARK: - Guided New Campaign Wizard (2 Calm Steps)

    private var newCampaignWizard: some View {
        VStack(alignment: .leading, spacing: 24) {
            // Header
            VStack(alignment: .leading, spacing: 6) {
                Text(AppStrings.t("Create a Campaign", tr: "Yeni Kampanya Oluştur"))
                    .font(.system(size: 26, weight: .semibold, design: .rounded))
                Text(AppStrings.t(
                    "Describe your idea, pick a format, and let MyGent generate consistent scenes, voiceover, and video.",
                    tr: "Fikrini yaz, formatı seç; MyGent tutarlı görseller, seslendirme ve videoyu tek akışta üretsin."
                ))
                .font(AppTypography.body)
                .foregroundStyle(theme.textSecondary)
            }

            // 2-step indicator
            HStack(spacing: 12) {
                stepChip(number: 1, title: AppStrings.t("Product & Idea", tr: "Ürün & Fikir"), active: wizardStep == 1, completed: wizardStep > 1) {
                    wizardStep = 1
                }
                Rectangle().fill(theme.border).frame(height: 1).frame(maxWidth: 40)
                stepChip(number: 2, title: AppStrings.t("Format & Start", tr: "Format & Başlat"), active: wizardStep == 2, completed: false) {
                    if canAdvanceStep1 { wizardStep = 2 }
                }
                Spacer()
            }

            // Step Card
            VStack(alignment: .leading, spacing: 18) {
                if wizardStep == 1 {
                    VStack(alignment: .leading, spacing: 6) {
                        Text(AppStrings.t("Campaign Name", tr: "Kampanya Adı"))
                            .font(.system(size: 13, weight: .semibold))
                        TextField(AppStrings.t("e.g. LUMEN Summer Launch", tr: "Örn. LUMEN Yaz Koleksiyonu"), text: $newName)
                            .textFieldStyle(.roundedBorder)
                    }

                    VStack(alignment: .leading, spacing: 6) {
                        Text(AppStrings.t("What should this campaign show?", tr: "Bu kampanya neyi göstersin?"))
                            .font(.system(size: 13, weight: .semibold))
                        TextEditor(text: $newBrief)
                            .font(AppTypography.body)
                            .frame(minHeight: 88, maxHeight: 130)
                            .padding(6)
                            .scrollContentBackground(.hidden)
                            .background(theme.canvas)
                            .overlay(RoundedRectangle(cornerRadius: 8).stroke(theme.border, lineWidth: 1))
                            .cornerRadius(8)
                    }

                    HStack(alignment: .top, spacing: 16) {
                        VStack(alignment: .leading, spacing: 6) {
                            Text(AppStrings.t("Product (recommended)", tr: "Ürün (önerilen)"))
                                .font(.system(size: 13, weight: .semibold))
                            Picker("", selection: $newProdID) {
                                Text(AppStrings.t("No product selected", tr: "Ürün seçilmedi")).tag(String?.none)
                                ForEach(products) { p in
                                    Text(p.isLocked ? "🔒 \(p.name)" : p.name).tag(Optional(p.id))
                                }
                            }
                            .labelsHidden()
                            if newProdID == nil {
                                Text(AppStrings.t("Lock a product in Products so every scene shows the same item.", tr: "Tüm sahnelerde aynı ürün kalsın diye Ürünler bölümünden bir ürün kilitle."))
                                    .font(AppTypography.metadata)
                                    .foregroundStyle(theme.warning)
                            }
                        }
                        .frame(maxWidth: .infinity, alignment: .leading)

                        VStack(alignment: .leading, spacing: 6) {
                            Text(AppStrings.t("Character (optional)", tr: "Karakter (isteğe bağlı)"))
                                .font(.system(size: 13, weight: .semibold))
                            Picker("", selection: $newCharID) {
                                Text(AppStrings.t("No character", tr: "Karakter kullanma")).tag(String?.none)
                                ForEach(vm.characters) { c in
                                    Text(c.name).tag(Optional(c.id))
                                }
                            }
                            .labelsHidden()
                        }
                        .frame(maxWidth: .infinity, alignment: .leading)
                    }

                    Divider()

                    HStack {
                        if !campaigns.isEmpty {
                            Button(AppStrings.t("Cancel", tr: "İptal")) {
                                isCreatingNew = false
                            }
                            .buttonStyle(.bordered)
                        }
                        Spacer()
                        Button {
                            wizardStep = 2
                        } label: {
                            Label(AppStrings.t("Continue", tr: "Devam Et"), systemImage: "arrow.right")
                        }
                        .buttonStyle(.borderedProminent)
                        .controlSize(.large)
                        .tint(theme.accent)
                        .disabled(!canAdvanceStep1)
                    }
                } else {
                    // Step 2: Format, Language, Scenes, Start
                    VStack(alignment: .leading, spacing: 8) {
                        Text(AppStrings.t("Choose Format", tr: "Format Seç"))
                            .font(.system(size: 13, weight: .semibold))
                        HStack(spacing: 12) {
                            formatCard("9:16", title: "9:16 Reels", subtitle: AppStrings.t("Instagram / TikTok / Shorts", tr: "Reels / TikTok / Shorts"), w: 18, h: 30)
                            formatCard("1:1", title: "1:1 Kare", subtitle: AppStrings.t("Social Feed Post", tr: "Sosyal Medya Gönderisi"), w: 26, h: 26)
                            formatCard("16:9", title: "16:9 YouTube", subtitle: AppStrings.t("Widescreen Video", tr: "Yatay Video"), w: 32, h: 18)
                        }
                    }

                    HStack(spacing: 24) {
                        VStack(alignment: .leading, spacing: 6) {
                            Text(AppStrings.t("Language", tr: "Dil"))
                                .font(.system(size: 13, weight: .semibold))
                            Picker("", selection: $newLanguage) {
                                Text("Türkçe").tag("tr")
                                Text("English").tag("en")
                            }
                            .pickerStyle(.segmented)
                            .labelsHidden()
                            .frame(width: 190)
                        }

                        VStack(alignment: .leading, spacing: 6) {
                            Text(AppStrings.t("Scenes", tr: "Sahne Sayısı"))
                                .font(.system(size: 13, weight: .semibold))
                            HStack(spacing: 10) {
                                Text("\(newScenes)")
                                    .font(.system(size: 16, weight: .semibold, design: .monospaced))
                                    .frame(minWidth: 20)
                                Stepper("", value: $newScenes, in: 1...6)
                                    .labelsHidden()
                                    .fixedSize()
                            }
                        }
                        Spacer()
                    }

                    HStack(spacing: 8) {
                        Image(systemName: "clock")
                            .foregroundStyle(theme.textMuted)
                        Text(AppStrings.t(
                            "Runs locally on your Mac. Estimated ~2–5 min per scene depending on format.",
                            tr: "Tamamen Mac'inde yerel olarak üretilir. Formata göre sahne başı tahmini ~2–5 dk sürer."
                        ))
                        .font(AppTypography.metadata)
                        .foregroundStyle(theme.textSecondary)
                    }
                    .padding(10)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .background(theme.canvas)
                    .cornerRadius(8)

                    Divider()

                    HStack {
                        Button(AppStrings.t("Back", tr: "Geri")) {
                            wizardStep = 1
                        }
                        .buttonStyle(.bordered)
                        Spacer()
                        Button {
                            Task { await createAndStartCampaign() }
                        } label: {
                            HStack(spacing: 6) {
                                if isWorking { ProgressView().controlSize(.small) }
                                Text(AppStrings.t("Create & Start", tr: "Oluştur ve Başlat"))
                            }
                        }
                        .buttonStyle(.borderedProminent)
                        .controlSize(.large)
                        .tint(theme.accent)
                        .disabled(isWorking || !canAdvanceStep1)
                    }
                }
            }
            .padding(24)
            .background(theme.surface)
            .overlay(RoundedRectangle(cornerRadius: 16).stroke(theme.border, lineWidth: 1))
            .cornerRadius(16)
        }
        .padding(36)
        .frame(maxWidth: 720, alignment: .leading)
        .frame(maxWidth: .infinity, alignment: .center)
    }

    // MARK: - Active Campaign 4-Step Workspace

    private func campaignWorkspace(_ c: CampaignRecord) -> some View {
        let stage = activeStageNumber(c)
        return VStack(alignment: .leading, spacing: 24) {
            // Top Title Bar
            HStack(alignment: .top) {
                VStack(alignment: .leading, spacing: 6) {
                    HStack(spacing: 10) {
                        Text(c.name)
                            .font(.system(size: 24, weight: .semibold, design: .rounded))
                        StatusBadge(friendlyStatus(c.status), tone: statusTone(c.status))
                    }
                    Text(c.brief)
                        .font(AppTypography.secondary)
                        .foregroundStyle(theme.textSecondary)
                        .lineLimit(2)
                }
                Spacer()
                if isWorking || c.status == "running" {
                    ProgressView().controlSize(.small)
                }
                Menu {
                    Button(AppStrings.t("Duplicate", tr: "Çoğalt")) { Task { await duplicateCampaign(c.id) } }
                    Divider()
                    Button(AppStrings.t("Delete Campaign", tr: "Kampanyayı Sil"), role: .destructive) { pendingDelete = c }
                } label: {
                    Image(systemName: "ellipsis.circle")
                        .font(.title3)
                }
                .menuStyle(.borderlessButton)
                .fixedSize()
            }

            // 4-Step Progress Bar
            HStack(spacing: 10) {
                stepChip(number: 1, title: AppStrings.t("Idea", tr: "Fikir"), active: stage == 1, completed: stage > 1) {}
                Rectangle().fill(stage > 1 ? theme.accent : theme.border).frame(height: 1.5)
                stepChip(number: 2, title: AppStrings.t("Plan", tr: "Plan"), active: stage == 2, completed: stage > 2) {}
                Rectangle().fill(stage > 2 ? theme.accent : theme.border).frame(height: 1.5)
                stepChip(number: 3, title: AppStrings.t("Scenes", tr: "Görseller"), active: stage == 3, completed: stage > 3) {}
                Rectangle().fill(stage > 3 ? theme.accent : theme.border).frame(height: 1.5)
                stepChip(number: 4, title: AppStrings.t("Video & Export", tr: "Video & İndir"), active: stage == 4, completed: c.status == "approved") {}
            }

            // Single Clear Next-Action Banner
            nextActionCard(c)

            // Editable Storyboard Pre-Approval (review/edit prompts before spending GPU time!)
            if c.items.isEmpty && !(c.storyboard ?? []).isEmpty {
                VStack(alignment: .leading, spacing: 12) {
                    HStack {
                        VStack(alignment: .leading, spacing: 2) {
                            Text(AppStrings.t("Review Storyboard Before Generating", tr: "Üretim Öncesi Senaryoyu Kontrol Et"))
                                .font(.system(size: 15, weight: .semibold))
                            Text(AppStrings.t("Edit any scene description below before spending GPU time.", tr: "GPU süresi harcamadan önce sahne açıklamalarını buradan düzeltebilirsin."))
                                .font(AppTypography.metadata).foregroundStyle(theme.textSecondary)
                        }
                        Spacer()
                        Button(AppStrings.t("Save Plan", tr: "Planı Kaydet")) {
                            Task { await saveStoryboard(c.id) }
                        }
                        .buttonStyle(.bordered)
                        .disabled(isWorking)
                        Button {
                            Task {
                                await saveStoryboard(c.id)
                                await runStep("POST", path: "campaigns/\(c.id)/generate-scenes", body: [:], label: "Scene jobs queued")
                            }
                        } label: {
                            Label(AppStrings.t("Approve Plan & Generate Scenes", tr: "Onayla ve Sahneleri Üret"), systemImage: "sparkles")
                        }
                        .buttonStyle(.borderedProminent)
                        .tint(theme.accent)
                        .disabled(isWorking)
                    }

                    ForEach(draftStoryboard.indices, id: \.self) { idx in
                        VStack(alignment: .leading, spacing: 4) {
                            Text(AppStrings.t("Scene \(idx + 1)", tr: "Sahne \(idx + 1)"))
                                .font(.system(size: 12, weight: .semibold))
                                .foregroundStyle(theme.textSecondary)
                            TextEditor(text: $draftStoryboard[idx].visualPrompt)
                                .font(AppTypography.secondary)
                                .frame(minHeight: 54, maxHeight: 90)
                                .padding(4)
                                .scrollContentBackground(.hidden)
                                .background(theme.canvas)
                                .overlay(RoundedRectangle(cornerRadius: 6).stroke(theme.border, lineWidth: 1))
                                .cornerRadius(6)
                        }
                    }
                }
                .padding(16)
                .background(theme.surface)
                .overlay(RoundedRectangle(cornerRadius: 12).stroke(theme.border, lineWidth: 1))
                .cornerRadius(12)
                .task(id: c.id) {
                    draftStoryboard = c.storyboard ?? []
                }
            }

            // Scene Gallery Grid
            if !c.items.isEmpty {
                VStack(alignment: .leading, spacing: 12) {
                    Text(AppStrings.t("Scenes (\(c.items.count))", tr: "Sahneler (\(c.items.count))"))
                        .font(.system(size: 15, weight: .semibold))
                    LazyVGrid(
                        columns: [GridItem(.adaptive(minimum: 200, maximum: 280), spacing: 14)],
                        spacing: 14
                    ) {
                        ForEach(c.items) { item in
                            sceneCard(campaign: c, item: item)
                        }
                    }
                }
            }

            // Video Preview + Copy & Narration
            if let rid = c.videoRenderID {
                VStack(alignment: .leading, spacing: 12) {
                    Text(AppStrings.t("Motion Slideshow Video (FFmpeg)", tr: "Hareketli Kurgu Videosu (Slayt · FFmpeg)"))
                        .font(.system(size: 15, weight: .semibold))
                    Group {
                        if let player = cachedPlayer, cachedRenderID == rid {
                            AppKitVideoPlayer(player: player)
                        } else {
                            ProgressView(AppStrings.t("Loading video…", tr: "Video yükleniyor…"))
                                .frame(maxWidth: .infinity, maxHeight: .infinity)
                        }
                    }
                    .frame(height: 320)
                    .background(Color.black)
                    .cornerRadius(14)
                    .task(id: rid) { await loadCampaignVideo(renderID: rid) }
                }
            }

            if !c.adCopy.isEmpty || !c.narrationScript.isEmpty {
                VStack(alignment: .leading, spacing: 10) {
                    Text(AppStrings.t("Copy & Voiceover Script", tr: "Reklam Metni & Seslendirme"))
                        .font(.system(size: 15, weight: .semibold))
                    if !c.adCopy.isEmpty {
                        Text(c.adCopy).font(AppTypography.body)
                    }
                    if !c.narrationScript.isEmpty {
                        Text(c.narrationScript)
                            .font(AppTypography.secondary)
                            .foregroundStyle(theme.textSecondary)
                    }
                }
                .padding(16)
                .frame(maxWidth: .infinity, alignment: .leading)
                .background(theme.surface)
                .overlay(RoundedRectangle(cornerRadius: 12).stroke(theme.border, lineWidth: 1))
                .cornerRadius(12)
            }

            // Collapsed Advanced Controls (preserves 100% of power/manual endpoints)
            DisclosureGroup(
                AppStrings.t("Advanced Controls", tr: "Gelişmiş Kontroller"),
                isExpanded: $showAdvanced
            ) {
                VStack(alignment: .leading, spacing: 10) {
                    HStack(spacing: 8) {
                        Button(AppStrings.t("Plan Storyboard", tr: "Planla")) {
                            Task { await runStep("POST", path: "campaigns/\(c.id)/plan", body: [:], label: "Storyboard planned") }
                        }.buttonStyle(.bordered).disabled(isWorking)
                        Button(AppStrings.t("Generate Scenes", tr: "Sahneleri Üret")) {
                            Task { await runStep("POST", path: "campaigns/\(c.id)/generate-scenes", body: [:], label: "Scene jobs queued") }
                        }.buttonStyle(.bordered).disabled(isWorking)
                        Button(AppStrings.t("Narrate", tr: "Seslendir")) {
                            Task { await runStep("POST", path: "campaigns/\(c.id)/narrate", body: [:], label: "Narration generated") }
                        }.buttonStyle(.bordered).disabled(isWorking)
                        Button(AppStrings.t("Assemble Video", tr: "Video Oluştur")) {
                            Task { await runStep("POST", path: "campaigns/\(c.id)/assemble-video", body: ["scene_duration_s": 3.0, "quality": "720p"], label: "Video assembled") }
                        }.buttonStyle(.bordered).disabled(isWorking)
                    }
                    HStack(spacing: 8) {
                        Button(AppStrings.t("Run Auto", tr: "Otomatik Çalıştır")) {
                            Task { await runStep("POST", path: "campaigns/\(c.id)/run-auto", body: [:], label: "Auto execution started") }
                        }.buttonStyle(.bordered).disabled(isWorking)
                        Button(AppStrings.t("Next Stage", tr: "Sonraki Aşama")) {
                            Task { await runStep("POST", path: "campaigns/\(c.id)/advance", body: [:], label: "Advanced campaign stage") }
                        }.buttonStyle(.bordered).disabled(isWorking)
                        Button(AppStrings.t("Resume", tr: "Devam Et")) {
                            Task { await runStep("POST", path: "campaigns/\(c.id)/resume", label: "Campaign resumed") }
                        }.buttonStyle(.bordered).disabled(isWorking || c.status != "cancelled")
                        Button(AppStrings.t("Cancel", tr: "Durdur"), role: .destructive) {
                            Task { await runStep("POST", path: "campaigns/\(c.id)/cancel", label: "Campaign cancelled") }
                        }.buttonStyle(.bordered).disabled(isWorking || c.status == "cancelled")
                        Spacer()
                        Button(AppStrings.t("Commercial ZIP", tr: "Ticari ZIP")) {
                            Task { await exportZip(c.id, mode: "commercial") }
                        }.buttonStyle(.bordered).disabled(isWorking)
                    }
                }
                .padding(.top, 10)
            }
            .padding(14)
            .background(theme.surface)
            .overlay(RoundedRectangle(cornerRadius: 12).stroke(theme.border, lineWidth: 1))
            .cornerRadius(12)
        }
        .padding(32)
        .frame(maxWidth: 960, alignment: .leading)
        .frame(maxWidth: .infinity, alignment: .center)
    }

    // MARK: - Subviews

    private func nextActionCard(_ c: CampaignRecord) -> some View {
        let allPassed = !c.items.isEmpty && c.items.allSatisfy { $0.qaStatus == "passed" }
        let hasVideo = c.videoRenderID != nil
        let isRunning = c.status == "running"

        return HStack(spacing: 16) {
            if isRunning {
                ProgressView().controlSize(.regular)
            } else {
                Image(systemName: c.status == "approved" ? "checkmark.seal.fill" : (hasVideo ? "film.stack" : "wand.and.stars"))
                    .font(.system(size: 22))
                    .foregroundStyle(c.status == "approved" ? theme.success : theme.accent)
            }

            VStack(alignment: .leading, spacing: 2) {
                if isRunning {
                    Text(AppStrings.t("Generating your campaign…", tr: "Kampanyan üretiliyor…"))
                        .font(.system(size: 14, weight: .semibold))
                    Text(AppStrings.t("You can leave this running — progress updates automatically.", tr: "Bu ekran açık kalabilir — ilerleme otomatik güncellenir."))
                        .font(AppTypography.metadata).foregroundStyle(theme.textSecondary)
                } else if c.status == "approved" {
                    Text(AppStrings.t("Ready to download", tr: "İndirmeye hazır"))
                        .font(.system(size: 14, weight: .semibold))
                    Text(AppStrings.t("Your approved campaign package includes images, audio, and subtitled video.", tr: "Onaylı paketin görselleri, sesi ve altyazılı videoyu içeriyor."))
                        .font(AppTypography.metadata).foregroundStyle(theme.textSecondary)
                } else if hasVideo {
                    Text(AppStrings.t("Video is ready for final review", tr: "Video son onaya hazır"))
                        .font(.system(size: 14, weight: .semibold))
                    Text(AppStrings.t("Watch the preview below, then approve & download your package.", tr: "Aşağıdaki önizlemeyi izle, beğendiysen onayla ve ZIP olarak indir."))
                        .font(AppTypography.metadata).foregroundStyle(theme.textSecondary)
                } else if !c.items.isEmpty && !allPassed {
                    Text(AppStrings.t("Review your generated scenes", tr: "Üretilen sahneleri kontrol et"))
                        .font(.system(size: 14, weight: .semibold))
                    Text(AppStrings.t("Click 'Looks Good' on each scene you want to keep, or 'Regenerate' to try again.", tr: "Beğendiğin her sahnede 'Beğendim'e, değiştirmek istediğinde 'Yenile'ye bas."))
                        .font(AppTypography.metadata).foregroundStyle(theme.textSecondary)
                } else if allPassed && !hasVideo {
                    Text(AppStrings.t("All scenes approved — build video", tr: "Tüm sahneler tamam — videoyu hazırla"))
                        .font(.system(size: 14, weight: .semibold))
                    Text(AppStrings.t("Generate voiceover and assemble your subtitled video.", tr: "Seslendirmeyi üretip altyazılı videoyu birleştir."))
                        .font(AppTypography.metadata).foregroundStyle(theme.textSecondary)
                } else {
                    Text(AppStrings.t("Ready to start production", tr: "Üretime başlamaya hazır"))
                        .font(.system(size: 14, weight: .semibold))
                    Text(AppStrings.t("MyGent will plan the storyboard, create scenes, voiceover, and video.", tr: "MyGent senaryoyu planlar, görselleri, seslendirmeyi ve videoyu üretir."))
                        .font(AppTypography.metadata).foregroundStyle(theme.textSecondary)
                }
            }

            Spacer()

            if isRunning {
                Button(AppStrings.t("Stop", tr: "Durdur"), role: .destructive) {
                    Task { await runStep("POST", path: "campaigns/\(c.id)/cancel", label: "Campaign stopped") }
                }
                .buttonStyle(.bordered)
            } else if c.status == "approved" {
                Button {
                    Task { await exportZip(c.id, mode: "internal") }
                } label: {
                    Label(AppStrings.t("Download ZIP", tr: "ZIP İndir"), systemImage: "arrow.down.circle.fill")
                }
                .buttonStyle(.borderedProminent)
                .tint(theme.success)
            } else if hasVideo {
                Button {
                    Task { await approveAndDownload(c.id) }
                } label: {
                    Label(AppStrings.t("Approve & Download", tr: "Onayla ve İndir"), systemImage: "checkmark.circle.fill")
                }
                .buttonStyle(.borderedProminent)
                .tint(theme.accent)
                .disabled(isWorking)
            } else if allPassed && !hasVideo {
                Button {
                    Task { await runStep("POST", path: "campaigns/\(c.id)/run-auto", body: [:], label: "Building narration & video") }
                } label: {
                    Label(AppStrings.t("Build Video", tr: "Videoyu Oluştur"), systemImage: "film")
                }
                .buttonStyle(.borderedProminent)
                .tint(theme.accent)
                .disabled(isWorking)
            } else if c.items.isEmpty {
                Button {
                    Task { await runStep("POST", path: "campaigns/\(c.id)/run-auto", body: [:], label: "Production started") }
                } label: {
                    Label(AppStrings.t("Start Production", tr: "Üretimi Başlat"), systemImage: "play.fill")
                }
                .buttonStyle(.borderedProminent)
                .tint(theme.accent)
                .disabled(isWorking)
            }
        }
        .padding(16)
        .background(theme.accent.opacity(0.08))
        .overlay(RoundedRectangle(cornerRadius: 14).stroke(theme.accent.opacity(0.3), lineWidth: 1))
        .cornerRadius(14)
    }

    private func sceneCard(campaign c: CampaignRecord, item: CampaignItemRecord) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            ZStack(alignment: .topTrailing) {
                Group {
                    if let aid = item.assetID {
                        if let img = vm.thumbnails[aid] {
                            Image(nsImage: img).resizable().scaledToFill()
                        } else {
                            theme.elevated
                                .overlay(ProgressView().controlSize(.small))
                                .task(id: aid) { await vm.loadThumbnail(for: aid) }
                        }
                    } else {
                        theme.elevated
                            .overlay(VStack(spacing: 6) {
                                ProgressView().controlSize(.small)
                                Text(AppStrings.t("Generating…", tr: "Üretiliyor…"))
                                    .font(AppTypography.metadata).foregroundStyle(theme.textMuted)
                            })
                    }
                }
                .frame(height: 190)
                .frame(maxWidth: .infinity)
                .clipped()
                .cornerRadius(10)

                StatusBadge(friendlyQA(item.qaStatus), tone: qaTone(item.qaStatus))
                    .padding(.horizontal, 2)
                    .padding(.vertical, 1)
                    .background(theme.surface.opacity(0.92))
                    .cornerRadius(6)
                    .padding(8)
            }

            HStack {
                Text(AppStrings.t("Scene \(item.sceneIndex + 1)", tr: "Sahne \(item.sceneIndex + 1)"))
                    .font(.system(size: 13, weight: .semibold))
                Spacer()
            }

            HStack(spacing: 8) {
                Button {
                    Task { await runStep("POST", path: "campaigns/\(c.id)/qa", body: ["item_id": item.id, "status": "passed", "summary": "QA passed by owner"], label: "Scene approved") }
                } label: {
                    Label(AppStrings.t("Looks Good", tr: "Beğendim"), systemImage: "checkmark")
                        .frame(maxWidth: .infinity)
                }
                .buttonStyle(.borderedProminent)
                .tint(item.qaStatus == "passed" ? theme.success : theme.accent)
                .controlSize(.small)
                .disabled(isWorking || item.assetID == nil)

                Button {
                    Task { await runStep("POST", path: "campaigns/\(c.id)/items/\(item.id)/regenerate", body: [:], label: "Regenerating scene") }
                } label: {
                    Image(systemName: "arrow.clockwise")
                }
                .buttonStyle(.bordered)
                .controlSize(.small)
                .help(AppStrings.t("Regenerate Scene", tr: "Sahneyi Yenile"))
                .disabled(isWorking)
            }
        }
        .padding(10)
        .background(theme.surface)
        .overlay(RoundedRectangle(cornerRadius: 14).stroke(theme.border, lineWidth: 1))
        .cornerRadius(14)
    }

    private func formatCard(_ value: String, title: String, subtitle: String, w: CGFloat, h: CGFloat) -> some View {
        let isSelected = newAspect == value
        return Button {
            newAspect = value
        } label: {
            VStack(spacing: 8) {
                RoundedRectangle(cornerRadius: 4)
                    .stroke(isSelected ? theme.accent : theme.textMuted, lineWidth: 2)
                    .background(RoundedRectangle(cornerRadius: 4).fill(isSelected ? theme.accent.opacity(0.18) : Color.clear))
                    .frame(width: w, height: h)
                    .frame(height: 32)
                Text(title).font(.system(size: 13, weight: .semibold)).foregroundStyle(theme.textPrimary)
                Text(subtitle).font(AppTypography.metadata).foregroundStyle(theme.textSecondary).lineLimit(1)
            }
            .padding(14)
            .frame(maxWidth: .infinity)
            .background(isSelected ? theme.accent.opacity(0.08) : theme.canvas)
            .overlay(RoundedRectangle(cornerRadius: 12).stroke(isSelected ? theme.accent : theme.border, lineWidth: isSelected ? 1.5 : 1))
            .cornerRadius(12)
        }
        .buttonStyle(.plain)
    }

    private func stepChip(number: Int, title: String, active: Bool, completed: Bool, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            HStack(spacing: 6) {
                ZStack {
                    Circle()
                        .fill(completed ? theme.success : (active ? theme.accent : theme.elevated))
                        .frame(width: 22, height: 22)
                    if completed {
                        Image(systemName: "checkmark").font(.system(size: 11, weight: .bold)).foregroundStyle(.white)
                    } else {
                        Text("\(number)").font(.system(size: 11, weight: .bold)).foregroundStyle(active ? .white : theme.textSecondary)
                    }
                }
                Text(title)
                    .font(.system(size: 12, weight: active ? .semibold : .regular))
                    .foregroundStyle(active ? theme.textPrimary : theme.textSecondary)
                    .lineLimit(1)
            }
        }
        .buttonStyle(.plain)
    }

    // MARK: - Helpers

    private var canAdvanceStep1: Bool {
        !newName.trimmingCharacters(in: .whitespaces).isEmpty
            && !newBrief.trimmingCharacters(in: .whitespaces).isEmpty
    }

    private func beginNewCampaign() {
        isCreatingNew = true
        wizardStep = 1
        newName = ""
        newBrief = ""
        newCharID = nil
        newProdID = lockedProducts.first?.id
    }

    private func activeStageNumber(_ c: CampaignRecord) -> Int {
        if c.status == "approved" || c.videoRenderID != nil { return 4 }
        if !c.items.isEmpty { return 3 }
        if c.currentStage == "storyboard" || c.status == "planned" { return 2 }
        return 1
    }

    private func friendlyStatus(_ status: String) -> String {
        switch status {
        case "approved": return AppStrings.t("Ready", tr: "Hazır")
        case "running": return AppStrings.t("Generating", tr: "Üretiliyor")
        case "awaiting_approval": return AppStrings.t("Needs Approval", tr: "Onay Bekliyor")
        case "awaiting_human_review": return AppStrings.t("Review Scenes", tr: "Kontrol Bekliyor")
        case "planned": return AppStrings.t("Planned", tr: "Planlandı")
        case "cancelled": return AppStrings.t("Stopped", tr: "Durduruldu")
        case "failed": return AppStrings.t("Needs Attention", tr: "Hata")
        default: return AppStrings.t("Draft", tr: "Taslak")
        }
    }

    private func statusColor(_ status: String) -> Color {
        switch status {
        case "approved": return theme.success
        case "running": return theme.accent
        case "awaiting_approval", "awaiting_human_review": return theme.warning
        case "failed": return theme.error
        default: return theme.textMuted
        }
    }

    private func statusTone(_ status: String) -> BadgeTone {
        switch status {
        case "approved": return .success
        case "running": return .accent
        case "awaiting_approval", "awaiting_human_review": return .warning
        case "failed": return .error
        default: return .neutral
        }
    }

    private func friendlyQA(_ qa: String) -> String {
        switch qa {
        case "passed": return AppStrings.t("Approved", tr: "Uygun")
        case "inconsistent": return AppStrings.t("Retry", tr: "Yenile")
        case "uncertain": return AppStrings.t("Review", tr: "Kontrol")
        default: return AppStrings.t("Pending", tr: "Bekliyor")
        }
    }

    private func qaTone(_ qa: String) -> BadgeTone {
        switch qa {
        case "passed": return .success
        case "inconsistent": return .error
        case "uncertain": return .warning
        default: return .neutral
        }
    }

    // MARK: - API Calls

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
            if newProdID == nil { newProdID = lockedProducts.first?.id }
        } catch { errMsg = error.localizedDescription }
    }

    private func createAndStartCampaign() async {
        isWorking = true; errMsg = nil
        defer { isWorking = false }
        do {
            var body: [String: Any] = [
                "name": newName.trimmingCharacters(in: .whitespaces),
                "brief": newBrief.trimmingCharacters(in: .whitespaces),
                "language": newLanguage,
                "aspect": newAspect,
                "scene_count": newScenes,
            ]
            if let pid = vm.selectedProjectID { body["project_id"] = pid }
            if let cid = newCharID { body["character_id"] = cid }
            if let prod = newProdID { body["product_id"] = prod }
            let data = try await request("POST", path: "campaigns", body: body)
            let created = try JSONDecoder().decode(CampaignRecord.self, from: data)
            campaigns.insert(created, at: 0)
            selectedID = created.id
            isCreatingNew = false
            _ = try? await request("POST", path: "campaigns/\(created.id)/run-auto", body: [:])
            statusMsg = AppStrings.t("Campaign created & started.", tr: "Kampanya oluşturuldu ve başlatıldı.")
            await reload()
        } catch { errMsg = error.localizedDescription }
    }

    private func saveStoryboard(_ id: String) async {
        guard !draftStoryboard.isEmpty else { return }
        let payload = draftStoryboard.enumerated().map { idx, sc -> [String: Any] in
            var d: [String: Any] = ["scene_index": idx + 1, "visual_prompt": sc.visualPrompt]
            if let cap = sc.caption { d["caption"] = cap }
            return d
        }
        await runStep("PUT", path: "campaigns/\(id)", body: ["storyboard": payload], label: "Storyboard saved")
    }

    private func approveAndDownload(_ id: String) async {
        isWorking = true; errMsg = nil
        defer { isWorking = false }
        do {
            _ = try await request("POST", path: "campaigns/\(id)/approve", body: ["approved": true])
            await reload()
            await exportZip(id, mode: "internal")
        } catch { errMsg = error.localizedDescription }
    }

    private func duplicateCampaign(_ id: String) async {
        do {
            let data = try await request("POST", path: "campaigns/\(id)/duplicate")
            let dup = try JSONDecoder().decode(CampaignRecord.self, from: data)
            campaigns.insert(dup, at: 0)
            selectedID = dup.id
            isCreatingNew = false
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
