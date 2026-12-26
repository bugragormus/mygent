import AVKit
import SwiftUI

/// Native macOS Video Studio powered by deterministic FFmpeg 9.1 assembly (`Option C — Phase 6.5B`).
/// Never describes deterministic Ken Burns pan/zoom assembly as generative video.
public struct VideoStudioView: View {
    @Environment(\.theme) private var theme
    @ObservedObject var vm: StudioViewModel

    @State private var projects: [VideoProjectRecord] = []
    @State private var renders: [VideoRenderRecord] = []
    @State private var selectedProjectID: String?
    @State private var selectedRenderID: String?
    @State private var newName: String = ""
    @State private var newAspect: String = "9:16"
    @State private var newQuality: String = "1080p"
    @State private var isWorking: Bool = false
    @State private var statusMsg: String?
    @State private var errMsg: String?
    @State private var cachedVideoPlayer: AVPlayer?
    @State private var cachedVideoRenderID: String?

    private let aspects = ["9:16", "1:1", "16:9"]
    private let qualities = ["720p", "1080p"]

    public init(vm: StudioViewModel) {
        self.vm = vm
    }

    public var body: some View {
        VStack(spacing: 0) {
            WorkspaceHeader(
                AppStrings.t("Video Studio", tr: "Video Stüdyosu"),
                subtitle: AppStrings.t("Deterministic LGPL FFmpeg 7.1.1 VideoToolbox assembly (Ken Burns, VO/BGM mix, UTF-8 SRT subtitles)", tr: "Deterministik LGPL FFmpeg 7.1.1 VideoToolbox kurgu (Ken Burns, ses miksajı, UTF-8 SRT altyazı)")
            ) {
                if isWorking { ProgressView().controlSize(.small) }
                StatusBadge(AppStrings.t("DETERMINISTIC", tr: "DETERMİNİSTİK"), tone: .accent)
            }

            if let errMsg { ErrorBanner(message: errMsg) { self.errMsg = nil } }
            if let statusMsg {
                HStack {
                    Image(systemName: "checkmark.circle").foregroundStyle(theme.success)
                    Text(statusMsg).font(AppTypography.secondary).foregroundStyle(theme.textSecondary)
                    Spacer()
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
                }
                .frame(minWidth: 250, maxWidth: 310)

                // Center: Native AVKit player preview & render controls
                VStack(spacing: Spacing.md) {
                    if let render = renders.first(where: { $0.id == selectedRenderID }) ?? renders.first(where: { $0.videoProjectID == selectedProjectID }) {
                        Group {
                            if let player = cachedVideoPlayer, cachedVideoRenderID == render.id {
                                VideoPlayer(player: player)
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
                            description: Text(AppStrings.t("Create a project or render scenes with FFmpeg 9.1.", tr: "FFmpeg 9.1 ile sahneleri kurgulayıp dışa aktarın."))
                        )
                    }
                }
                .padding(Spacing.md)
                .frame(maxWidth: .infinity, maxHeight: .infinity)

                // Right: Render history & action
                VStack(alignment: .leading, spacing: Spacing.sm) {
                    Text(AppStrings.t("Render History", tr: "Çıktı Geçmişi")).font(AppTypography.sectionTitle)
                    if let pid = selectedProjectID {
                        Button(AppStrings.t("Render Project (MP4)", tr: "Projeyi Oluştur (MP4)")) {
                            Task { await renderProject(pid) }
                        }
                        .buttonStyle(.borderedProminent)
                        .tint(theme.accent)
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
                }
                .padding(Spacing.sm)
                .frame(minWidth: 230, maxWidth: 290)
            }
        }
        .background(theme.canvas)
        .task { await reloadAll() }
    }

    private func reloadAll() async {
        guard let client = vm.makeClient() else { return }
        do {
            projects = try await client.listVideoProjects()
            renders = try await client.listVideoRenders()
            if selectedProjectID == nil { selectedProjectID = projects.first?.id }
            if selectedRenderID == nil { selectedRenderID = renders.first?.id }
        } catch {
            errMsg = error.localizedDescription
        }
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
            statusMsg = "Created \(p.name)"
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
            statusMsg = "Rendered \(r.width)×\(r.height) MP4 in \(String(format: "%.1f", r.renderS))s"
        } catch {
            errMsg = error.localizedDescription
        }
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
    public let durationS: Double?
    public let motion: String?
    public let assetID: String?
    enum CodingKeys: String, CodingKey {
        case motion
        case durationS = "duration_s"
        case assetID = "asset_id"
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
    public let commercialAllowed: Bool

    enum CodingKeys: String, CodingKey {
        case id, name, aspect, quality, fps, version, scenes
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
