import AppKit
import AVFoundation
import SwiftUI
import UniformTypeIdentifiers

/// Native macOS Video Studio powered by deterministic LGPL FFmpeg 7.1.1 assembly.
/// Includes full Scene Timeline editor, Voiceover/BGM track linking, UTF-8 SRT subtitle editor,
/// authenticated AVPlayer preview, and versioned project persistence via PUT /video/projects/{id}.
public struct VideoStudioView: View {
    @Environment(\.theme) private var theme
    @ObservedObject var vm: StudioViewModel

    enum CenterTab: String, CaseIterable, Identifiable {
        case timeline
        case preview
        var id: String { rawValue }
        var label: String {
            switch self {
            case .timeline: return AppStrings.t("Timeline & SRT", tr: "Zaman Çizelgesi & SRT")
            case .preview: return AppStrings.t("Preview", tr: "Önizleme")
            }
        }
    }

    @State private var centerTab: CenterTab = .timeline
    @State private var projects: [VideoProjectRecord] = []
    @State private var renders: [VideoRenderRecord] = []
    @State private var audioAssets: [AudioAssetDTO] = []
    @State private var selectedProjectID: String?
    @State private var selectedRenderID: String?

    @State private var newName: String = ""
    @State private var newAspect: String = "9:16"
    @State private var newQuality: String = "1080p"

    // Draft editable state for selected project
    @State private var editName: String = ""
    @State private var editAspect: String = "9:16"
    @State private var editQuality: String = "1080p"
    @State private var editFPS: Int = 30
    @State private var editScenes: [VideoSceneItem] = []
    @State private var editVoiceoverID: String = ""
    @State private var editBGMPath: String = ""
    @State private var editSubtitles: [VideoSubtitleItem] = []

    @State private var isWorking: Bool = false
    @State private var statusMsg: String?
    @State private var errMsg: String?
    @State private var cachedVideoPlayer: AVPlayer?
    @State private var cachedVideoRenderID: String?

    private let aspects = ["9:16", "1:1", "16:9"]
    private let qualities = ["720p", "1080p"]
    private let motions = ["zoom_in", "zoom_out", "pan_right", "static"]
    private let fpsOptions = [24, 30, 60]

    public init(vm: StudioViewModel) {
        self.vm = vm
    }

    private var imageAssets: [AssetRecord] {
        vm.assets.filter { asset in
            let p = asset.relativePath.lowercased()
            return p.hasSuffix(".png") || p.hasSuffix(".jpg") || p.hasSuffix(".jpeg") || p.hasSuffix(".webp")
        }
    }

    private var totalDurationS: Double {
        editScenes.reduce(0.0) { $0 + max(0.5, $1.durationS ?? 5.0) }
    }

    public var body: some View {
        VStack(spacing: 0) {
            WorkspaceHeader(
                AppStrings.t("Video Studio", tr: "Video Stüdyosu"),
                subtitle: AppStrings.t("Motion slideshow assembly via LGPL FFmpeg (smooth pan/zoom, VO/BGM mix, UTF-8 SRT — not generative video)", tr: "LGPL FFmpeg ile hareketli slayt kurgusu (titreşimsiz pan/zoom, ses miksajı, UTF-8 SRT — üretken video değildir)")
            ) {
                Picker("", selection: $centerTab) {
                    ForEach(CenterTab.allCases) { t in Text(t.label).tag(t) }
                }
                .pickerStyle(.segmented)
                .frame(width: 240)
                if isWorking { ProgressView().controlSize(.small) }
                StatusBadge(AppStrings.t("DETERMINISTIC", tr: "DETERMİNİSTİK"), tone: .accent)
            }

            if let errMsg { ErrorBanner(message: friendlyAPIError(errMsg)) { self.errMsg = nil } }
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

            HSplitView {
                // Left: Video projects & quick create
                VStack(alignment: .leading, spacing: Spacing.sm) {
                    VStack(alignment: .leading, spacing: 6) {
                        TextField(AppStrings.t("New video project", tr: "Yeni video projesi"), text: $newName)
                            .textFieldStyle(.roundedBorder)
                        HStack {
                            Picker("", selection: $newAspect) {
                                ForEach(aspects, id: \.self) { Text($0).tag($0) }
                            }.labelsHidden()
                            Picker("", selection: $newQuality) {
                                ForEach(qualities, id: \.self) { Text($0).tag($0) }
                            }.labelsHidden()
                        }
                        Button(AppStrings.t("Create Video Project", tr: "Video Projesi Oluştur")) {
                            Task { await createProject() }
                        }
                        .buttonStyle(.borderedProminent)
                        .tint(theme.accent)
                        .disabled(newName.trimmingCharacters(in: .whitespaces).isEmpty || isWorking)
                    }
                    .padding(Spacing.sm)
                    Divider()
                    List(projects, selection: $selectedProjectID) { p in
                        VStack(alignment: .leading, spacing: 2) {
                            HStack {
                                Text(p.name).font(AppTypography.body).lineLimit(1)
                                Spacer()
                                Text("v\(p.version)").font(AppTypography.mono).foregroundStyle(theme.textMuted)
                            }
                            Text("\(p.aspect) · \(p.quality) · \(p.fps)fps · \(p.scenes.count) scenes")
                                .font(AppTypography.metadata).foregroundStyle(theme.textSecondary)
                        }
                        .tag(p.id)
                    }
                    .onChange(of: selectedProjectID) { _, id in
                        syncDraftFromProject(id)
                    }
                }
                .frame(minWidth: 240, maxWidth: 300)

                // Center: Timeline & SRT Editor OR Preview
                Group {
                    switch centerTab {
                    case .timeline: timelineEditorPane
                    case .preview: previewPane
                    }
                }
                .frame(maxWidth: .infinity, maxHeight: .infinity)

                // Right: Render history & action
                VStack(alignment: .leading, spacing: Spacing.sm) {
                    Text(AppStrings.t("Render History", tr: "Çıktı Geçmişi")).font(AppTypography.sectionTitle)
                    if let pid = selectedProjectID {
                        Button(AppStrings.t("Save & Render MP4", tr: "Kaydet ve Render Et")) {
                            Task {
                                if await saveProject(pid) {
                                    await renderProject(pid)
                                }
                            }
                        }
                        .buttonStyle(.borderedProminent)
                        .tint(theme.accent)
                        .disabled(isWorking || editScenes.isEmpty)

                        Button(role: .destructive) {
                            Task { await deleteProject(pid) }
                        } label: {
                            Label(AppStrings.t("Delete Project", tr: "Projeyi Sil"), systemImage: "trash")
                        }
                        .buttonStyle(.bordered)
                        .disabled(isWorking)
                    }
                    Divider()
                    List(renders, selection: $selectedRenderID) { r in
                        VStack(alignment: .leading, spacing: 2) {
                            Text("\(r.width)×\(r.height) · \(String(format: "%.1f", r.durationS))s").font(AppTypography.mono)
                            Text("render \(String(format: "%.1f", r.renderS))s · \(r.byteSize / 1024) KB")
                                .font(AppTypography.metadata).foregroundStyle(theme.textMuted)
                        }
                        .tag(r.id)
                    }
                    .onChange(of: selectedRenderID) { _, newID in
                        if newID != nil { centerTab = .preview }
                    }
                }
                .padding(Spacing.sm)
                .frame(minWidth: 220, maxWidth: 280)
            }
        }
        .background(theme.canvas)
        .task(id: vm.isConnected) {
            guard vm.isConnected else { return }
            await reloadAll()
        }
    }

    // MARK: - Timeline & SRT Editor

    private var timelineEditorPane: some View {
        Group {
            if let pid = selectedProjectID, projects.contains(where: { $0.id == pid }) {
                ScrollView {
                    VStack(alignment: .leading, spacing: Spacing.md) {
                        // Project metadata bar
                        InspectorSection(AppStrings.t("Project Settings", tr: "Proje Ayarları")) {
                            HStack(spacing: Spacing.sm) {
                                TextField(AppStrings.t("Project name", tr: "Proje adı"), text: $editName)
                                    .textFieldStyle(.roundedBorder)
                                Picker("", selection: $editAspect) {
                                    ForEach(aspects, id: \.self) { Text($0).tag($0) }
                                }.labelsHidden().frame(width: 78)
                                Picker("", selection: $editQuality) {
                                    ForEach(qualities, id: \.self) { Text($0).tag($0) }
                                }.labelsHidden().frame(width: 78)
                                Picker("", selection: $editFPS) {
                                    ForEach(fpsOptions, id: \.self) { Text("\($0)fps").tag($0) }
                                }.labelsHidden().frame(width: 78)
                                Button(AppStrings.t("Save", tr: "Kaydet")) {
                                    Task { _ = await saveProject(pid) }
                                }
                                .buttonStyle(.borderedProminent)
                                .tint(theme.accent)
                                .disabled(isWorking)
                            }
                            Text(String(format: "Total duration: %.1fs · %d scene(s) · %d subtitle cue(s)", totalDurationS, editScenes.count, editSubtitles.count))
                                .font(AppTypography.mono).foregroundStyle(theme.textMuted)
                        }

                        // Scene Timeline
                        InspectorSection(AppStrings.t("Scenes (Ken Burns Timeline)", tr: "Sahneler (Ken Burns Zaman Çizelgesi)")) {
                            HStack {
                                Spacer()
                                Button {
                                    editScenes.append(VideoSceneItem(durationS: 4.0, motion: "zoom_in", assetID: imageAssets.first?.id))
                                } label: {
                                    Label(AppStrings.t("Add Scene", tr: "Sahne Ekle"), systemImage: "plus")
                                }
                                .buttonStyle(.bordered)
                            }
                            if editScenes.isEmpty {
                                Text(AppStrings.t("No scenes yet. Add a scene and pick an image asset.", tr: "Henüz sahne yok. Sahne ekleyip bir görsel seçin."))
                                    .font(AppTypography.secondary).foregroundStyle(theme.textMuted)
                            } else {
                                ForEach(editScenes.indices, id: \.self) { idx in
                                    sceneRow(index: idx)
                                }
                            }
                        }

                        // Audio Tracks
                        InspectorSection(AppStrings.t("Audio Tracks", tr: "Ses Kanalları")) {
                            HStack {
                                Text(AppStrings.t("Voiceover:", tr: "Seslendirme:")).font(AppTypography.secondary).frame(width: 90, alignment: .leading)
                                Picker("", selection: $editVoiceoverID) {
                                    Text(AppStrings.t("None", tr: "Yok")).tag("")
                                    ForEach(audioAssets) { a in
                                        Text(String(format: "%@ (%.1fs)", String(a.scriptText.prefix(28)), a.durationS)).tag(a.id)
                                    }
                                }
                                .labelsHidden()
                            }
                            HStack {
                                Text(AppStrings.t("BGM File:", tr: "Arka Plan:")).font(AppTypography.secondary).frame(width: 90, alignment: .leading)
                                TextField(AppStrings.t("Optional local .wav / .mp3 path", tr: "İsteğe bağlı yerel .wav / .mp3 yolu"), text: $editBGMPath)
                                    .textFieldStyle(.roundedBorder)
                                Button(AppStrings.t("Choose…", tr: "Seç…")) { pickBGMFile() }
                                    .buttonStyle(.bordered)
                                if !editBGMPath.isEmpty {
                                    Button { editBGMPath = "" } label: { Image(systemName: "xmark.circle") }.buttonStyle(.plain)
                                }
                            }
                        }

                        // SRT Subtitle Editor
                        InspectorSection(AppStrings.t("SRT Subtitles (UTF-8)", tr: "SRT Altyazılar (UTF-8)")) {
                            HStack {
                                Button {
                                    autoFitSubtitlesToScenes()
                                } label: {
                                    Label(AppStrings.t("Auto-Fit Timings", tr: "Zamanları Otomatik Ayarla"), systemImage: "timer")
                                }
                                .buttonStyle(.bordered)
                                .disabled(editSubtitles.isEmpty || editScenes.isEmpty)
                                Spacer()
                                Button {
                                    let start = editSubtitles.last?.endS ?? 0.0
                                    editSubtitles.append(VideoSubtitleItem(startS: start, endS: start + 3.0, text: ""))
                                } label: {
                                    Label(AppStrings.t("Add Cue", tr: "Altyazı Ekle"), systemImage: "plus")
                                }
                                .buttonStyle(.bordered)
                            }
                            if editSubtitles.isEmpty {
                                Text(AppStrings.t("No subtitles. Add UTF-8 cues supporting Turkish characters (çğıİöşü).", tr: "Altyazı yok. Türkçe karakter destekli (çğıİöşü) UTF-8 satırlar ekleyin."))
                                    .font(AppTypography.secondary).foregroundStyle(theme.textMuted)
                            } else {
                                ForEach(editSubtitles.indices, id: \.self) { idx in
                                    subtitleRow(index: idx)
                                }
                            }
                        }
                    }
                    .padding(Spacing.md)
                }
            } else {
                ContentUnavailableView(
                    AppStrings.t("Select or create a video project", tr: "Bir video projesi seçin veya oluşturun"),
                    systemImage: "film.stack"
                )
            }
        }
    }

    private func sceneRow(index: Int) -> some View {
        let durBinding = Binding<Double>(
            get: { editScenes[index].durationS ?? 4.0 },
            set: { editScenes[index].durationS = max(0.5, $0) }
        )
        let motionBinding = Binding<String>(
            get: { editScenes[index].motion ?? "zoom_in" },
            set: { editScenes[index].motion = $0 }
        )
        let assetBinding = Binding<String>(
            get: { editScenes[index].assetID ?? "" },
            set: { editScenes[index].assetID = $0.isEmpty ? nil : $0 }
        )
        return HStack(spacing: 8) {
            Text("#\(index + 1)").font(AppTypography.mono).foregroundStyle(theme.textMuted).frame(width: 24)
            Picker("", selection: assetBinding) {
                Text(AppStrings.t("Select image…", tr: "Görsel seç…")).tag("")
                ForEach(imageAssets) { a in
                    Text("\(a.id.prefix(8)) · \(a.prompt.prefix(24))").tag(a.id)
                }
            }
            .labelsHidden()
            Picker("", selection: motionBinding) {
                ForEach(motions, id: \.self) { Text($0).tag($0) }
            }
            .labelsHidden()
            .frame(width: 100)
            TextField("", value: durBinding, format: .number)
                .textFieldStyle(.roundedBorder)
                .frame(width: 52)
            Text("s").font(AppTypography.mono).foregroundStyle(theme.textMuted)
            Button {
                if index > 0 { editScenes.swapAt(index, index - 1) }
            } label: { Image(systemName: "arrow.up") }
            .buttonStyle(.borderless)
            .disabled(index == 0)
            Button {
                if index < editScenes.count - 1 { editScenes.swapAt(index, index + 1) }
            } label: { Image(systemName: "arrow.down") }
            .buttonStyle(.borderless)
            .disabled(index == editScenes.count - 1)
            Button(role: .destructive) {
                editScenes.remove(at: index)
            } label: { Image(systemName: "trash") }
            .buttonStyle(.borderless)
        }
        .padding(6)
        .background(theme.canvas)
        .cornerRadius(6)
    }

    private func subtitleRow(index: Int) -> some View {
        let cue = $editSubtitles[index]
        return HStack(spacing: 8) {
            Text("#\(index + 1)").font(AppTypography.mono).foregroundStyle(theme.textMuted).frame(width: 24)
            TextField("Start", value: cue.startS, format: .number)
                .textFieldStyle(.roundedBorder).frame(width: 54)
            Text("→").font(AppTypography.mono).foregroundStyle(theme.textMuted)
            TextField("End", value: cue.endS, format: .number)
                .textFieldStyle(.roundedBorder).frame(width: 54)
            TextField(AppStrings.t("Subtitle text…", tr: "Altyazı metni…"), text: cue.text)
                .textFieldStyle(.roundedBorder)
            Button(role: .destructive) {
                editSubtitles.remove(at: index)
            } label: { Image(systemName: "trash") }
            .buttonStyle(.borderless)
        }
    }

    // MARK: - Preview Pane

    private var previewPane: some View {
        VStack(spacing: Spacing.md) {
            if let render = renders.first(where: { $0.id == selectedRenderID }) ?? renders.first(where: { $0.videoProjectID == selectedProjectID }) {
                Group {
                    if let player = cachedVideoPlayer, cachedVideoRenderID == render.id {
                        AppKitVideoPlayer(player: player)
                    } else {
                        ProgressView(AppStrings.t("Loading authenticated video…", tr: "Video yükleniyor…"))
                            .frame(maxWidth: .infinity, maxHeight: .infinity)
                    }
                }
                .frame(maxWidth: .infinity, maxHeight: .infinity)
                .background(Color.black)
                .cornerRadius(Radii.preview)
                .task(id: render.id) {
                    await loadAuthenticatedVideo(renderID: render.id)
                }
                HStack {
                    Text("\(render.width)×\(render.height) · \(String(format: "%.2f", render.durationS))s · \(render.videoCodec) · \(render.audioCodec ?? "no audio")")
                        .font(AppTypography.mono).foregroundStyle(theme.textSecondary)
                    Spacer()
                    StatusBadge(render.commercialAllowed ? "COMMERCIAL" : "RESTRICTED", tone: render.commercialAllowed ? .success : .warning)
                }
            } else {
                ContentUnavailableView(
                    AppStrings.t("No rendered video yet", tr: "Henüz dışa aktarılmış video yok"),
                    systemImage: "film.stack",
                    description: Text(AppStrings.t("Build your timeline and click 'Save & Render MP4'.", tr: "Zaman çizelgesini düzenleyip 'Kaydet ve Render Et' düğmesine tıklayın."))
                )
            }
        }
        .padding(Spacing.md)
    }

    // MARK: - Actions

    private func reloadAll() async {
        guard let client = vm.makeClient() else { return }
        do {
            projects = try await client.listVideoProjects()
            renders = try await client.listVideoRenders()
            if let base = URL(string: vm.serverURL) {
                var req = URLRequest(url: base.appendingPathComponent("audio/assets"))
                req.setValue("Bearer \(vm.sessionToken)", forHTTPHeaderField: "Authorization")
                if let (data, _) = try? await URLSession.shared.data(for: req),
                   let decoded = try? JSONDecoder().decode([AudioAssetDTO].self, from: data) {
                    audioAssets = decoded
                }
            }
            if selectedProjectID == nil { selectedProjectID = projects.first?.id }
            syncDraftFromProject(selectedProjectID)
            if selectedRenderID == nil { selectedRenderID = renders.first?.id }
        } catch {
            errMsg = error.localizedDescription
        }
    }

    private func syncDraftFromProject(_ id: String?) {
        guard let p = projects.first(where: { $0.id == id }) else { return }
        editName = p.name
        editAspect = p.aspect
        editQuality = p.quality
        editFPS = p.fps
        editScenes = p.scenes
        editVoiceoverID = p.voiceoverAssetID ?? ""
        editBGMPath = p.bgmPath ?? ""
        editSubtitles = p.subtitles ?? []
    }

    private func createProject() async {
        guard let client = vm.makeClient() else { return }
        isWorking = true
        defer { isWorking = false }
        do {
            let p = try await client.createVideoProject(
                name: newName.trimmingCharacters(in: .whitespaces),
                aspect: newAspect,
                quality: newQuality
            )
            newName = ""
            projects.insert(p, at: 0)
            selectedProjectID = p.id
            syncDraftFromProject(p.id)
            statusMsg = "Created \(p.name)"
        } catch {
            errMsg = error.localizedDescription
        }
    }

    @discardableResult
    private func saveProject(_ id: String) async -> Bool {
        guard let client = vm.makeClient() else { return false }
        isWorking = true
        defer { isWorking = false }
        do {
            let updated = try await client.updateVideoProject(
                id: id,
                name: editName.trimmingCharacters(in: .whitespaces).isEmpty ? "Untitled" : editName,
                aspect: editAspect,
                quality: editQuality,
                fps: editFPS,
                scenes: editScenes,
                voiceoverAssetID: editVoiceoverID.isEmpty ? nil : editVoiceoverID,
                bgmPath: editBGMPath.trimmingCharacters(in: .whitespaces).isEmpty ? nil : editBGMPath,
                subtitles: editSubtitles
            )
            if let idx = projects.firstIndex(where: { $0.id == id }) { projects[idx] = updated }
            statusMsg = "Saved \(updated.name) (v\(updated.version))"
            return true
        } catch {
            errMsg = error.localizedDescription
            return false
        }
    }

    private func deleteProject(_ id: String) async {
        guard let client = vm.makeClient() else { return }
        isWorking = true
        defer { isWorking = false }
        do {
            try await client.deleteVideoProject(id)
            projects.removeAll { $0.id == id }
            if selectedProjectID == id {
                selectedProjectID = projects.first?.id
                syncDraftFromProject(selectedProjectID)
            }
            statusMsg = "Deleted video project"
        } catch {
            errMsg = error.localizedDescription
        }
    }

    private func renderProject(_ id: String) async {
        guard let client = vm.makeClient() else { return }
        isWorking = true
        defer { isWorking = false }
        do {
            let r = try await client.renderVideoProject(id)
            renders.insert(r, at: 0)
            selectedRenderID = r.id
            centerTab = .preview
            statusMsg = "Rendered \(r.width)×\(r.height) MP4 in \(String(format: "%.1f", r.renderS))s"
        } catch {
            errMsg = error.localizedDescription
        }
    }

    private func pickBGMFile() {
        let panel = NSOpenPanel()
        panel.allowsMultipleSelection = false
        panel.canChooseDirectories = false
        panel.allowedContentTypes = [.wav, .mp3]
        if panel.runModal() == .OK, let url = panel.url {
            editBGMPath = url.path
        }
    }

    private func autoFitSubtitlesToScenes() {
        let total = totalDurationS
        guard total > 0, !editSubtitles.isEmpty else { return }
        let slice = total / Double(editSubtitles.count)
        for i in editSubtitles.indices {
            editSubtitles[i].startS = round(Double(i) * slice * 10) / 10
            editSubtitles[i].endS = round(Double(i + 1) * slice * 10) / 10
        }
        statusMsg = "Auto-fitted \(editSubtitles.count) subtitle cue(s) across \(String(format: "%.1f", total))s"
    }

    private func loadAuthenticatedVideo(renderID: String) async {
        guard let base = URL(string: vm.serverURL) else { return }
        do {
            var req = URLRequest(url: base.appendingPathComponent("video/renders/\(renderID)/export"))
            var comps = URLComponents(url: req.url!, resolvingAgainstBaseURL: false)
            comps?.queryItems = [URLQueryItem(name: "mode", value: "internal")]
            req.url = comps?.url
            req.setValue("Bearer \(vm.sessionToken)", forHTTPHeaderField: "Authorization")
            let (data, resp) = try await URLSession.shared.data(for: req)
            if let http = resp as? HTTPURLResponse, !(200...299).contains(http.statusCode) {
                errMsg = "Video load failed (HTTP \(http.statusCode))"
                return
            }
            let tmp = FileManager.default.temporaryDirectory.appendingPathComponent("mygent_render_\(renderID).mp4")
            try data.write(to: tmp, options: .atomic)
            cachedVideoPlayer = AVPlayer(url: tmp)
            cachedVideoRenderID = renderID
        } catch {
            errMsg = error.localizedDescription
        }
    }
}

public struct VideoSceneItem: Codable, Sendable {
    public var durationS: Double?
    public var motion: String?
    public var assetID: String?

    public init(durationS: Double? = 4.0, motion: String? = "zoom_in", assetID: String? = nil) {
        self.durationS = durationS
        self.motion = motion
        self.assetID = assetID
    }

    enum CodingKeys: String, CodingKey {
        case motion
        case durationS = "duration_s"
        case assetID = "asset_id"
    }
}

public struct VideoSubtitleItem: Codable, Sendable {
    public var startS: Double
    public var endS: Double
    public var text: String

    public init(startS: Double = 0.0, endS: Double = 3.0, text: String = "") {
        self.startS = startS
        self.endS = endS
        self.text = text
    }

    enum CodingKeys: String, CodingKey {
        case text
        case startS = "start_s"
        case endS = "end_s"
    }
}

public struct VideoProjectRecord: Codable, Identifiable, Sendable {
    public let id: String
    public let name: String
    public let aspect: String
    public let quality: String
    public let fps: Int
    public let version: Int
    public let scenes: [VideoSceneItem]
    public let voiceoverAssetID: String?
    public let bgmPath: String?
    public let subtitles: [VideoSubtitleItem]?
    public let commercialAllowed: Bool

    enum CodingKeys: String, CodingKey {
        case id, name, aspect, quality, fps, version, scenes, subtitles
        case voiceoverAssetID = "voiceover_asset_id"
        case bgmPath = "bgm_path"
        case commercialAllowed = "commercial_allowed"
    }
}

public struct VideoRenderRecord: Codable, Identifiable, Sendable {
    public let id: String
    public let videoProjectID: String
    public let width: Int
    public let height: Int
    public let durationS: Double
    public let videoCodec: String
    public let audioCodec: String?
    public let byteSize: Int
    public let renderS: Double
    public let commercialAllowed: Bool

    enum CodingKeys: String, CodingKey {
        case id, width, height
        case videoProjectID = "video_project_id"
        case durationS = "duration_s"
        case videoCodec = "video_codec"
        case audioCodec = "audio_codec"
        case byteSize = "byte_size"
        case renderS = "render_s"
        case commercialAllowed = "commercial_allowed"
    }
}
