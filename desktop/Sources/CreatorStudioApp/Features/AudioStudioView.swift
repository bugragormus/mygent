import AVFoundation
import SwiftUI

public struct AudioModelDTO: Identifiable, Decodable, Sendable {
    public let id: String
    public let name: String
    public let revision: String
    public let runtime: String
    public let license: String
    public let commercialStatus: String
    public let languages: [String]
    public let presets: [String]
    public let capabilities: [String]
    public let installed: Bool

    enum CodingKeys: String, CodingKey {
        case id, name, revision, runtime, license, languages, presets, capabilities, installed
        case commercialStatus = "commercial_status"
    }
}

public struct VoiceProfileDTO: Identifiable, Decodable, Sendable {
    public let id: String
    public let name: String
    public let description: String
    public let modelID: String
    public let modelRevision: String
    public let language: String
    public let voiceType: String
    public let presetVoice: String?
    public let consentConfirmed: Bool
    public let commercialAllowed: Bool
    public let version: Int

    enum CodingKeys: String, CodingKey {
        case id, name, description, language, version
        case modelID = "model_id"
        case modelRevision = "model_revision"
        case voiceType = "voice_type"
        case presetVoice = "preset_voice"
        case consentConfirmed = "consent_confirmed"
        case commercialAllowed = "commercial_allowed"
    }
}

public struct AudioAssetDTO: Identifiable, Decodable, Sendable {
    public let id: String
    public let scriptText: String
    public let language: String
    public let modelID: String
    public let modelRevision: String
    public let durationS: Double
    public let sampleRate: Int
    public let channels: Int
    public let format: String
    public let byteSize: Int
    public let inferenceS: Double
    public let rtf: Double
    public let commercialStatus: String
    public let approved: Bool

    enum CodingKeys: String, CodingKey {
        case id, language, channels, format, rtf, approved
        case scriptText = "script_text"
        case modelID = "model_id"
        case modelRevision = "model_revision"
        case durationS = "duration_s"
        case sampleRate = "sample_rate"
        case byteSize = "byte_size"
        case inferenceS = "inference_s"
        case commercialStatus = "commercial_status"
    }
}

/// Native macOS Audio & Voice Studio powered by Kokoro-82M-bf16 (EN) and Chatterbox Multilingual V3 (TR/EN/Cloning).
public struct AudioStudioView: View {
    @Environment(\.theme) private var theme
    @ObservedObject var vm: StudioViewModel

    @State private var audioModels: [AudioModelDTO] = []
    @State private var voices: [VoiceProfileDTO] = []
    @State private var audioAssets: [AudioAssetDTO] = []
    @State private var selectedVoiceID: String?
    @State private var selectedAudioID: String?
    @State private var scriptText: String = "El yapımı seramik kupalarla sabah kahvenize sıcak bir dokunuş katın."
    @State private var selectedLanguage: String = "tr"
    @State private var kokoroSpeed: Double = 1.0
    @State private var exaggeration: Double = 0.3
    @State private var cfgWeight: Double = 0.5
    @State private var temperature: Double = 0.8
    @State private var normalizeAudio: Bool = true
    @State private var isGenerating: Bool = false
    @State private var errorMessage: String?
    @State private var statusMessage: String?

    // Real AVFoundation playback & decoded waveform
    @State private var player: AVAudioPlayer?
    @State private var isPlaying: Bool = false
    @State private var waveformSamples: [Float] = []

    public init(vm: StudioViewModel) {
        self.vm = vm
    }

    private var selectedVoice: VoiceProfileDTO? {
        voices.first(where: { $0.id == selectedVoiceID }) ?? voices.first
    }

    private var selectedAudio: AudioAssetDTO? {
        audioAssets.first(where: { $0.id == selectedAudioID }) ?? audioAssets.first
    }

    public var body: some View {
        VStack(spacing: 0) {
            WorkspaceHeader(
                AppStrings.t("Audio & Voice Studio", tr: "Ses ve Dublaj Stüdyosu"),
                subtitle: AppStrings.t("Local Kokoro-82M (EN) & Chatterbox Multilingual V3 (TR/EN)", tr: "Yerel Kokoro-82M (EN) ve Chatterbox Multilingual V3 (TR/EN)")
            ) {
                if isGenerating {
                    ProgressView().controlSize(.small)
                }
            }

            HSplitView {
                // Left: Voice Library
                VStack(alignment: .leading, spacing: 0) {
                    Text(AppStrings.t("Voice Library", tr: "Ses Kütüphanesi"))
                        .font(AppTypography.body.weight(.semibold))
                        .padding(Spacing.md)
                    List(voices, selection: $selectedVoiceID) { v in
                        VStack(alignment: .leading, spacing: 3) {
                            HStack {
                                Text(v.name).font(AppTypography.secondary.weight(.semibold)).lineLimit(1)
                                Spacer()
                                StatusBadge(v.language.uppercased(), tone: v.language == "tr" ? .accent : .neutral)
                            }
                            Text("\(v.modelID) · v\(v.version)")
                                .font(AppTypography.mono).foregroundStyle(theme.textMuted)
                        }
                        .padding(.vertical, 2)
                        .tag(v.id)
                    }
                }
                .frame(minWidth: 230, maxWidth: 290)
                .background(theme.sidebar)

                // Center: Script Composer + Real Decoded Waveform + History
                VStack(alignment: .leading, spacing: Spacing.md) {
                    InspectorSection(AppStrings.t("Script Composer", tr: "Metin Düzenleyici")) {
                        TextEditor(text: $scriptText)
                            .font(AppTypography.body)
                            .frame(minHeight: 110, maxHeight: 160)
                            .scrollContentBackground(.hidden)
                            .background(theme.surface)
                            .overlay(RoundedRectangle(cornerRadius: Radii.control).stroke(theme.border, lineWidth: 1))
                            .cornerRadius(Radii.control)
                        HStack {
                            Text("\(scriptText.count) chars")
                                .font(AppTypography.mono).foregroundStyle(theme.textMuted)
                            Spacer()
                            Button {
                                Task { await generateSpeech() }
                            } label: {
                                HStack {
                                    if isGenerating { ProgressView().controlSize(.small) }
                                    Text(isGenerating ? AppStrings.t("Synthesizing…", tr: "Üretiliyor…") : AppStrings.t("Generate Speech", tr: "Ses Üret"))
                                }
                            }
                            .buttonStyle(.borderedProminent)
                            .tint(theme.accent)
                            .disabled(isGenerating || scriptText.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty || !vm.isConnected)
                        }
                        if let err = errorMessage {
                            Text(err).font(AppTypography.secondary).foregroundStyle(theme.error)
                        }
                        if let msg = statusMessage {
                            Text(msg).font(AppTypography.mono).foregroundStyle(theme.success)
                        }
                    }

                    // Real Waveform & AVFoundation Playback
                    InspectorSection(AppStrings.t("Audio Preview (Decoded Waveform)", tr: "Ses Önizleme (Gerçek Dalga Formu)")) {
                        Canvas { ctx, size in
                            guard !waveformSamples.isEmpty else { return }
                            let midY = size.height / 2
                            let barW = max(1, size.width / CGFloat(waveformSamples.count))
                            for (i, amp) in waveformSamples.enumerated() {
                                let h = max(2, CGFloat(amp) * size.height * 0.88)
                                let rect = CGRect(x: CGFloat(i) * barW, y: midY - h / 2, width: max(1, barW - 1), height: h)
                                ctx.fill(Path(rect), with: .color(theme.accent))
                            }
                        }
                        .frame(height: 64)
                        .background(theme.surface)
                        .cornerRadius(Radii.control)

                        HStack {
                            Button(isPlaying ? AppStrings.t("Pause", tr: "Duraklat") : AppStrings.t("Play", tr: "Oynat")) {
                                togglePlayback()
                            }
                            .buttonStyle(.bordered)
                            .disabled(selectedAudio == nil)
                            if let a = selectedAudio {
                                Text(String(format: "%.2fs · %d Hz · RTF %.3f", a.durationS, a.sampleRate, a.rtf))
                                    .font(AppTypography.mono).foregroundStyle(theme.textMuted)
                            }
                            Spacer()
                        }
                    }

                    // Generated Audio History
                    Text(AppStrings.t("Generated Takes", tr: "Üretilen Kayıtlar"))
                        .font(AppTypography.body.weight(.semibold))
                    List(audioAssets, selection: $selectedAudioID) { a in
                        HStack {
                            VStack(alignment: .leading, spacing: 2) {
                                Text(a.scriptText).font(AppTypography.secondary).lineLimit(1)
                                Text(String(format: "%@ · %@ · %.2fs · RTF %.2f", a.modelID, a.language.uppercased(), a.durationS, a.rtf))
                                    .font(AppTypography.mono).foregroundStyle(theme.textMuted)
                            }
                            Spacer()
                            StatusBadge(a.commercialStatus.uppercased(), tone: a.commercialStatus == "allowed" ? .success : .warning)
                        }
                        .tag(a.id)
                    }
                    .onChange(of: selectedAudioID) { _, newID in
                        if let id = newID {
                            Task { await loadAudioPreview(assetID: id) }
                        }
                    }
                }
                .padding(Spacing.md)
                .frame(minWidth: 420)

                // Right: Inspector
                ScrollView {
                    VStack(alignment: .leading, spacing: Spacing.md) {
                        InspectorSection(AppStrings.t("Synthesis Parameters", tr: "Sentez Parametreleri")) {
                            Picker(AppStrings.t("Language", tr: "Dil"), selection: $selectedLanguage) {
                                Text("Turkish (tr)").tag("tr")
                                Text("English (en)").tag("en")
                            }
                            if selectedVoice?.modelID == "kokoro-82m-bf16" {
                                VStack(alignment: .leading) {
                                    Text(String(format: "Speed: %.2fx", kokoroSpeed)).font(AppTypography.mono)
                                    Slider(value: $kokoroSpeed, in: 0.5...2.0, step: 0.05)
                                }
                            } else {
                                VStack(alignment: .leading) {
                                    Text(String(format: "Exaggeration: %.2f", exaggeration)).font(AppTypography.mono)
                                    Slider(value: $exaggeration, in: 0.0...1.0, step: 0.05)
                                }
                                VStack(alignment: .leading) {
                                    Text(String(format: "CFG Weight: %.2f", cfgWeight)).font(AppTypography.mono)
                                    Slider(value: $cfgWeight, in: 0.1...1.0, step: 0.05)
                                }
                                VStack(alignment: .leading) {
                                    Text(String(format: "Temperature: %.2f", temperature)).font(AppTypography.mono)
                                    Slider(value: $temperature, in: 0.1...1.2, step: 0.05)
                                }
                            }
                            Toggle(AppStrings.t("FFmpeg Loudness Normalize (-16 LUFS)", tr: "Ses Düzeyi Normalleştirme"), isOn: $normalizeAudio)
                        }

                        InspectorSection(AppStrings.t("Installed Audio Models", tr: "Kurulu Ses Modelleri")) {
                            ForEach(audioModels) { m in
                                VStack(alignment: .leading, spacing: 2) {
                                    HStack {
                                        Text(m.name).font(AppTypography.secondary.weight(.medium))
                                        Spacer()
                                        StatusBadge(m.installed ? "READY" : "MISSING", tone: m.installed ? .success : .warning)
                                    }
                                    Text("\(m.license) · rev \(m.revision.prefix(10))")
                                        .font(AppTypography.mono).foregroundStyle(theme.textMuted)
                                }
                            }
                        }
                    }
                    .padding(Spacing.md)
                }
                .frame(minWidth: 250, idealWidth: 280, maxWidth: 320)
                .background(theme.sidebar)
            }
        }
        .background(theme.canvas)
        .task(id: vm.isConnected) {
            guard vm.isConnected else { return }
            await reloadAll()
        }
    }

    private func reloadAll() async {
        do {
            _ = try APIClient(baseURLString: vm.serverURL, token: vm.sessionToken)
            guard let base = URL(string: vm.serverURL) else { return }
            func get<T: Decodable>(_ path: String) async throws -> T {
                var req = URLRequest(url: base.appendingPathComponent(path))
                req.setValue("Bearer \(vm.sessionToken)", forHTTPHeaderField: "Authorization")
                let (data, _) = try await URLSession.shared.data(for: req)
                return try JSONDecoder().decode(T.self, from: data)
            }
            audioModels = try await get("audio/models")
            voices = try await get("voices")
            audioAssets = try await get("audio/assets")
            if selectedVoiceID == nil { selectedVoiceID = voices.first(where: { $0.language == "tr" })?.id ?? voices.first?.id }
            if selectedAudioID == nil, let first = audioAssets.first {
                selectedAudioID = first.id
                await loadAudioPreview(assetID: first.id)
            }
        } catch {
            errorMessage = Self.friendlyErrorMessage(error.localizedDescription)
        }
    }

    private static func friendlyErrorMessage(_ raw: String) -> String {
        if let start = raw.firstIndex(of: "{"),
           let data = raw[start...].data(using: .utf8),
           let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
           let detail = obj["detail"] as? [String: Any],
           let msg = detail["message"] as? String,
           !msg.isEmpty {
            return msg
        }
        return raw
    }

    private func generateSpeech() async {
        isGenerating = true
        errorMessage = nil
        statusMessage = nil
        defer { isGenerating = false }
        do {
            _ = try APIClient(baseURLString: vm.serverURL, token: vm.sessionToken)
            guard let base = URL(string: vm.serverURL) else { return }
            var req = URLRequest(url: base.appendingPathComponent("audio/generate"))
            req.httpMethod = "POST"
            req.setValue("Bearer \(vm.sessionToken)", forHTTPHeaderField: "Authorization")
            req.setValue("application/json", forHTTPHeaderField: "Content-Type")
            req.timeoutInterval = 300
            let body: [String: Any] = [
                "text": scriptText,
                "voice_profile_id": selectedVoice?.id as Any,
                "language": selectedLanguage,
                "speed": kokoroSpeed,
                "exaggeration": exaggeration,
                "cfg_weight": cfgWeight,
                "temperature": temperature,
                "normalize": normalizeAudio,
            ]
            req.httpBody = try JSONSerialization.data(withJSONObject: body.compactMapValues { $0 })
            let (data, resp) = try await URLSession.shared.data(for: req)
            guard let http = resp as? HTTPURLResponse, (200...299).contains(http.statusCode) else {
                throw NSError(domain: "MyGent", code: 500, userInfo: [NSLocalizedDescriptionKey: String(data: data, encoding: .utf8) ?? "Generation failed"])
            }
            let created = try JSONDecoder().decode(AudioAssetDTO.self, from: data)
            audioAssets.insert(created, at: 0)
            selectedAudioID = created.id
            statusMessage = String(format: "Generated %.2fs (RTF %.3f)", created.durationS, created.rtf)
            await loadAudioPreview(assetID: created.id)
        } catch {
            errorMessage = Self.friendlyErrorMessage(error.localizedDescription)
        }
    }

    private func loadAudioPreview(assetID: String) async {
        do {
            guard let base = URL(string: vm.serverURL) else { return }
            var req = URLRequest(url: base.appendingPathComponent("audio/assets/\(assetID)/file"))
            req.setValue("Bearer \(vm.sessionToken)", forHTTPHeaderField: "Authorization")
            let (data, _) = try await URLSession.shared.data(for: req)
            let tmpURL = FileManager.default.temporaryDirectory.appendingPathComponent("\(assetID).wav")
            try data.write(to: tmpURL)
            player = try AVAudioPlayer(contentsOf: tmpURL)
            player?.prepareToPlay()
            isPlaying = false
            waveformSamples = Self.decodeWaveform(from: tmpURL, buckets: 96)
        } catch {
            waveformSamples = []
        }
    }

    private func togglePlayback() {
        guard let p = player else { return }
        if p.isPlaying {
            p.pause()
            isPlaying = false
        } else {
            p.play()
            isPlaying = true
        }
    }

    /// Downsample real decoded PCM samples into normalized peak amplitude buckets.
    private static func decodeWaveform(from url: URL, buckets: Int) -> [Float] {
        guard let file = try? AVAudioFile(forReading: url),
              let buf = AVAudioPCMBuffer(pcmFormat: file.processingFormat, frameCapacity: AVAudioFrameCount(file.length)) else {
            return []
        }
        try? file.read(into: buf)
        guard let ch = buf.floatChannelData?[0] else { return [] }
        let total = Int(buf.frameLength)
        guard total > 0, buckets > 0 else { return [] }
        let step = max(1, total / buckets)
        var out: [Float] = []
        out.reserveCapacity(buckets)
        for i in stride(from: 0, to: total, by: step) {
            let end = min(total, i + step)
            var peak: Float = 0
            for j in i..<end { peak = max(peak, abs(ch[j])) }
            out.append(min(1.0, peak))
        }
        return out
    }
}
