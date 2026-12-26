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
    public let archived: Bool?

    enum CodingKeys: String, CodingKey {
        case id, name, description, language, version, archived
        case modelID = "model_id"
        case modelRevision = "model_revision"
        case voiceType = "voice_type"
        case presetVoice = "preset_voice"
        case consentConfirmed = "consent_confirmed"
        case commercialAllowed = "commercial_allowed"
    }
}

public struct VoiceProfileVersionDTO: Identifiable, Decodable, Sendable {
    public var id: String { "\(version)-\(createdAt ?? "")" }
    public let version: Int
    public let changeNote: String?
    public let createdAt: String?

    enum CodingKeys: String, CodingKey {
        case version
        case changeNote = "change_note"
        case createdAt = "created_at"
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

public struct DialogueTurnDraft: Identifiable, Sendable {
    public let id = UUID()
    public var speaker: String
    public var voiceProfileID: String
    public var text: String
    public var language: String
    public var pauseS: Double
}

private struct DialogueAPIResponse: Decodable {
    let assembled: AudioAssetDTO
    let segment_ids: [String]
}

/// Native macOS Audio & Voice Studio powered by Kokoro-82M-bf16 (EN) and Chatterbox Multilingual V3 (TR/EN).
/// Includes Single Voice synthesis, Multi-Speaker Dialogue builder, and full Voice Profile CRUD + versioning.
public struct AudioStudioView: View {
    @Environment(\.theme) private var theme
    @ObservedObject var vm: StudioViewModel

    enum Mode: String, CaseIterable, Identifiable {
        case single
        case dialogue
        case profiles
        var id: String { rawValue }
        var label: String {
            switch self {
            case .single: return AppStrings.t("Single Voice", tr: "Tek Ses")
            case .dialogue: return AppStrings.t("Dialogue", tr: "Diyalog")
            case .profiles: return AppStrings.t("Voice Profiles", tr: "Ses Profilleri")
            }
        }
    }

    @State private var mode: Mode = .single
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

    // Multi-speaker dialogue builder state
    @State private var dialogueTurns: [DialogueTurnDraft] = []
    @State private var dialogueNormalize: Bool = true

    // Voice profile CRUD state
    @State private var showArchivedVoices: Bool = false
    @State private var newVoiceName: String = ""
    @State private var newVoiceDesc: String = ""
    @State private var newVoiceModel: String = "chatterbox-mtl-v3"
    @State private var newVoiceLang: String = "tr"
    @State private var newVoiceType: String = "preset"
    @State private var newVoicePreset: String = "af_heart"
    @State private var newVoiceConsent: Bool = false
    @State private var newVoiceCommercial: Bool = true

    @State private var editVoiceName: String = ""
    @State private var editVoiceDesc: String = ""
    @State private var editVoiceLang: String = "tr"
    @State private var editVoicePreset: String = ""
    @State private var editVoiceChangeNote: String = ""
    @State private var voiceVersions: [VoiceProfileVersionDTO] = []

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

    private var kokoroPresets: [String] {
        audioModels.first(where: { $0.id == "kokoro-82m-bf16" })?.presets
            ?? ["af_heart", "af_bella", "am_adam", "bf_emma", "bm_george"]
    }

    public var body: some View {
        VStack(spacing: 0) {
            WorkspaceHeader(
                AppStrings.t("Audio & Voice Studio", tr: "Ses ve Dublaj Stüdyosu"),
                subtitle: AppStrings.t("Local Kokoro-82M (EN) & Chatterbox Multilingual V3 (TR/EN)", tr: "Yerel Kokoro-82M (EN) ve Chatterbox Multilingual V3 (TR/EN)")
            ) {
                Picker("", selection: $mode) {
                    ForEach(Mode.allCases) { m in Text(m.label).tag(m) }
                }
                .pickerStyle(.segmented)
                .frame(width: 300)
                if isGenerating {
                    ProgressView().controlSize(.small)
                }
            }

            if let err = errorMessage {
                ErrorBanner(message: err) { errorMessage = nil }
            }
            if let msg = statusMessage {
                HStack {
                    Image(systemName: "checkmark.circle").foregroundStyle(theme.success)
                    Text(msg).font(AppTypography.mono).foregroundStyle(theme.textSecondary)
                    Spacer()
                    Button { statusMessage = nil } label: { Image(systemName: "xmark") }.buttonStyle(.plain)
                }
                .padding(.horizontal, Spacing.lg)
                .padding(.vertical, Spacing.xs)
                .background(theme.elevated)
            }

            switch mode {
            case .single: singleVoiceLayout
            case .dialogue: dialogueLayout
            case .profiles: voiceProfilesLayout
            }
        }
        .background(theme.canvas)
        .task(id: vm.isConnected) {
            guard vm.isConnected else { return }
            await reloadAll()
        }
    }

    // MARK: - Single Voice Layout

    private var singleVoiceLayout: some View {
        HSplitView {
            // Left: Voice Library
            VStack(alignment: .leading, spacing: 0) {
                HStack {
                    Text(AppStrings.t("Voice Library", tr: "Ses Kütüphanesi"))
                        .font(AppTypography.body.weight(.semibold))
                    Spacer()
                    Button { mode = .profiles } label: { Image(systemName: "plus.circle") }
                        .buttonStyle(.plain)
                        .help(AppStrings.t("Manage Voice Profiles", tr: "Ses Profillerini Yönet"))
                }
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
                }

                waveformPreviewSection
                generatedTakesSection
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
                            Text(AppStrings.t(
                                "Note: Chatterbox uses one default voice unless a reference WAV is attached. For distinct voices right now, use Kokoro presets (EN) or attach a reference WAV.",
                                tr: "Not: Referans WAV eklenmediğinde Chatterbox tek varsayılan ses kullanır. Farklı sesler için EN'de Kokoro hazır seslerini seçin veya referans WAV ekleyin."
                            ))
                            .font(AppTypography.metadata)
                            .foregroundStyle(theme.warning)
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

    // MARK: - Multi-Speaker Dialogue Builder Layout

    private var dialogueLayout: some View {
        HSplitView {
            VStack(alignment: .leading, spacing: Spacing.md) {
                HStack {
                    Text(AppStrings.t("Multi-Speaker Dialogue Builder", tr: "Çok Konuşmacılı Diyalog Oluşturucu"))
                        .font(AppTypography.sectionTitle)
                    Spacer()
                    Toggle(AppStrings.t("Normalize (-16 LUFS)", tr: "Normalleştir"), isOn: $dialogueNormalize)
                        .toggleStyle(.checkbox)
                        .font(AppTypography.metadata)
                    Button {
                        addDialogueTurn()
                    } label: {
                        Label(AppStrings.t("Add Turn", tr: "Satır Ekle"), systemImage: "plus")
                    }
                    .buttonStyle(.bordered)
                    .disabled(voices.isEmpty)

                    Button {
                        Task { await generateDialogue() }
                    } label: {
                        Label(isGenerating ? AppStrings.t("Rendering…", tr: "Üretiliyor…") : AppStrings.t("Generate Dialogue", tr: "Diyalog Üret"), systemImage: "waveform.badge.plus")
                    }
                    .buttonStyle(.borderedProminent)
                    .tint(theme.accent)
                    .disabled(isGenerating || dialogueTurns.isEmpty || dialogueTurns.contains { $0.text.trimmingCharacters(in: .whitespaces).isEmpty })
                }

                if dialogueTurns.isEmpty {
                    ContentUnavailableView(
                        AppStrings.t("No dialogue turns yet", tr: "Henüz diyalog satırı yok"),
                        systemImage: "person.2.wave.2",
                        description: Text(AppStrings.t("Add speaker turns and assign a voice profile to each speaker.", tr: "Konuşmacı satırları ekleyin ve her birine bir ses profili atayın."))
                    )
                } else {
                    ScrollView {
                        VStack(spacing: Spacing.sm) {
                            ForEach(dialogueTurns.indices, id: \.self) { idx in
                                dialogueTurnCard(index: idx)
                            }
                        }
                    }
                }
            }
            .padding(Spacing.md)
            .frame(minWidth: 480)

            VStack(alignment: .leading, spacing: Spacing.md) {
                waveformPreviewSection
                generatedTakesSection
            }
            .padding(Spacing.md)
            .frame(minWidth: 320, maxWidth: 440)
            .background(theme.sidebar)
        }
        .onAppear {
            if dialogueTurns.isEmpty, let firstVoice = voices.first {
                let secondVoice = voices.dropFirst().first ?? firstVoice
                dialogueTurns = [
                    DialogueTurnDraft(speaker: "Host", voiceProfileID: firstVoice.id, text: "", language: firstVoice.language, pauseS: 0.25),
                    DialogueTurnDraft(speaker: "Guest", voiceProfileID: secondVoice.id, text: "", language: secondVoice.language, pauseS: 0.25),
                ]
            }
        }
    }

    private func dialogueTurnCard(index: Int) -> some View {
        let turn = $dialogueTurns[index]
        return VStack(alignment: .leading, spacing: 6) {
            HStack(spacing: 8) {
                Text("#\(index + 1)").font(AppTypography.mono).foregroundStyle(theme.textMuted)
                TextField(AppStrings.t("Speaker", tr: "Konuşmacı"), text: turn.speaker)
                    .textFieldStyle(.roundedBorder)
                    .frame(width: 110)
                Picker("", selection: turn.voiceProfileID) {
                    ForEach(voices) { v in
                        Text("\(v.name) (\(v.language.uppercased()))").tag(v.id)
                    }
                }
                .labelsHidden()
                Picker("", selection: turn.language) {
                    Text("TR").tag("tr")
                    Text("EN").tag("en")
                }
                .labelsHidden()
                .frame(width: 62)
                HStack(spacing: 4) {
                    Text("Pause").font(AppTypography.metadata).foregroundStyle(theme.textMuted)
                    TextField("", value: turn.pauseS, format: .number)
                        .textFieldStyle(.roundedBorder)
                        .frame(width: 48)
                    Text("s").font(AppTypography.metadata).foregroundStyle(theme.textMuted)
                }
                Spacer()
                Button {
                    if index > 0 { dialogueTurns.swapAt(index, index - 1) }
                } label: { Image(systemName: "arrow.up") }
                .buttonStyle(.borderless)
                .disabled(index == 0)
                Button {
                    if index < dialogueTurns.count - 1 { dialogueTurns.swapAt(index, index + 1) }
                } label: { Image(systemName: "arrow.down") }
                .buttonStyle(.borderless)
                .disabled(index == dialogueTurns.count - 1)
                Button(role: .destructive) {
                    dialogueTurns.remove(at: index)
                } label: { Image(systemName: "trash") }
                .buttonStyle(.borderless)
            }
            TextEditor(text: turn.text)
                .font(AppTypography.secondary)
                .frame(minHeight: 48, maxHeight: 72)
                .scrollContentBackground(.hidden)
                .padding(4)
                .background(theme.canvas)
                .overlay(RoundedRectangle(cornerRadius: 6).stroke(theme.border, lineWidth: 1))
                .cornerRadius(6)
        }
        .padding(Spacing.sm)
        .background(theme.surface)
        .overlay(RoundedRectangle(cornerRadius: Radii.panel).stroke(theme.border, lineWidth: 1))
        .cornerRadius(Radii.panel)
    }

    // MARK: - Voice Profile CRUD Layout

    private var voiceProfilesLayout: some View {
        HSplitView {
            // Left: Existing profiles
            VStack(alignment: .leading, spacing: Spacing.xs) {
                HStack {
                    Text(AppStrings.t("Profiles", tr: "Profiller")).font(AppTypography.body.weight(.semibold))
                    Spacer()
                    Toggle(AppStrings.t("Archived", tr: "Arşiv"), isOn: $showArchivedVoices)
                        .toggleStyle(.checkbox)
                        .font(AppTypography.metadata)
                        .onChange(of: showArchivedVoices) { _, _ in
                            Task { await reloadVoices() }
                        }
                }
                .padding(Spacing.sm)
                Divider()
                List(voices, selection: $selectedVoiceID) { v in
                    VStack(alignment: .leading, spacing: 2) {
                        HStack {
                            Text(v.name).font(AppTypography.body).lineLimit(1)
                            Spacer()
                            if v.archived == true {
                                StatusBadge("ARCHIVED", tone: .neutral)
                            } else {
                                StatusBadge(v.language.uppercased(), tone: v.language == "tr" ? .accent : .neutral)
                            }
                        }
                        Text("\(v.modelID) · v\(v.version) · \(v.commercialAllowed ? "COMM" : "RESTRICTED")")
                            .font(AppTypography.mono).foregroundStyle(theme.textMuted)
                    }
                    .tag(v.id)
                }
                .onChange(of: selectedVoiceID) { _, id in
                    syncSelectedVoiceEditor(id)
                    Task { await loadVoiceVersions(id) }
                }
            }
            .frame(minWidth: 260, maxWidth: 330)

            // Right: Edit selected + Create new
            ScrollView {
                VStack(alignment: .leading, spacing: Spacing.md) {
                    if let v = selectedVoice {
                        InspectorSection(AppStrings.t("Edit Selected Profile", tr: "Seçili Profili Düzenle")) {
                            HStack {
                                Text(v.name).font(AppTypography.sectionTitle)
                                StatusBadge("v\(v.version)", tone: .neutral)
                                StatusBadge(v.commercialAllowed ? "COMMERCIAL" : "RESTRICTED", tone: v.commercialAllowed ? .success : .warning)
                            }
                            TextField(AppStrings.t("Name", tr: "Ad"), text: $editVoiceName).textFieldStyle(.roundedBorder)
                            TextField(AppStrings.t("Description", tr: "Açıklama"), text: $editVoiceDesc).textFieldStyle(.roundedBorder)
                            HStack {
                                Picker(AppStrings.t("Language", tr: "Dil"), selection: $editVoiceLang) {
                                    Text("Turkish (tr)").tag("tr")
                                    Text("English (en)").tag("en")
                                }
                                if v.modelID == "kokoro-82m-bf16" {
                                    Picker(AppStrings.t("Preset", tr: "Ön Ayar"), selection: $editVoicePreset) {
                                        ForEach(kokoroPresets, id: \.self) { Text($0).tag($0) }
                                    }
                                }
                            }
                            TextField(AppStrings.t("Change note", tr: "Değişiklik notu"), text: $editVoiceChangeNote).textFieldStyle(.roundedBorder)
                            HStack(spacing: 8) {
                                Button(AppStrings.t("Save Profile", tr: "Profili Kaydet")) {
                                    Task { await updateVoiceProfile(v) }
                                }
                                .buttonStyle(.borderedProminent)
                                .tint(theme.accent)
                                .disabled(isGenerating || editVoiceName.trimmingCharacters(in: .whitespaces).isEmpty)

                                Button((v.archived == true) ? AppStrings.t("Unarchive", tr: "Arşivden Çıkar") : AppStrings.t("Archive", tr: "Arşivle")) {
                                    Task { await toggleArchiveVoice(v) }
                                }
                                .buttonStyle(.bordered)
                                .disabled(isGenerating)

                                Spacer()

                                Button(role: .destructive) {
                                    Task { await deleteVoiceProfile(v.id) }
                                } label: {
                                    Label(AppStrings.t("Delete", tr: "Sil"), systemImage: "trash")
                                }
                                .buttonStyle(.bordered)
                                .disabled(isGenerating)
                            }

                            if !voiceVersions.isEmpty {
                                Divider()
                                Text(AppStrings.t("Version History", tr: "Sürüm Geçmişi")).font(AppTypography.metadata).foregroundStyle(theme.textMuted)
                                ForEach(voiceVersions) { ver in
                                    Text("v\(ver.version) — \(ver.changeNote ?? "updated")")
                                        .font(AppTypography.mono).foregroundStyle(theme.textSecondary)
                                }
                            }
                        }
                    }

                    InspectorSection(AppStrings.t("Create New Voice Profile", tr: "Yeni Ses Profili Oluştur")) {
                        TextField(AppStrings.t("Profile name", tr: "Profil adı"), text: $newVoiceName).textFieldStyle(.roundedBorder)
                        TextField(AppStrings.t("Description", tr: "Açıklama"), text: $newVoiceDesc).textFieldStyle(.roundedBorder)
                        HStack {
                            Picker(AppStrings.t("Model", tr: "Model"), selection: $newVoiceModel) {
                                Text("Chatterbox Multilingual V3").tag("chatterbox-mtl-v3")
                                Text("Kokoro 82M (EN)").tag("kokoro-82m-bf16")
                            }
                            Picker(AppStrings.t("Language", tr: "Dil"), selection: $newVoiceLang) {
                                Text("Turkish (tr)").tag("tr")
                                Text("English (en)").tag("en")
                            }
                        }
                        HStack {
                            Picker(AppStrings.t("Type", tr: "Tür"), selection: $newVoiceType) {
                                Text("Preset").tag("preset")
                                Text("Custom Preset").tag("custom_preset")
                                Text("Reference").tag("reference")
                            }
                            if newVoiceModel == "kokoro-82m-bf16" {
                                Picker(AppStrings.t("Preset Voice", tr: "Hazır Ses"), selection: $newVoicePreset) {
                                    ForEach(kokoroPresets, id: \.self) { Text($0).tag($0) }
                                }
                            }
                        }
                        if newVoiceType == "reference" {
                            Toggle(AppStrings.t("I confirm rights & consent for this reference voice", tr: "Bu referans ses için hak ve rıza onayı veriyorum"), isOn: $newVoiceConsent)
                                .font(AppTypography.metadata)
                        }
                        Toggle(AppStrings.t("Commercial usage allowed", tr: "Ticari kullanım izni"), isOn: $newVoiceCommercial)
                            .font(AppTypography.metadata)
                        Button(AppStrings.t("Create Voice Profile", tr: "Ses Profili Oluştur")) {
                            Task { await createVoiceProfile() }
                        }
                        .buttonStyle(.borderedProminent)
                        .tint(theme.accent)
                        .disabled(isGenerating || newVoiceName.trimmingCharacters(in: .whitespaces).isEmpty)
                    }
                }
                .padding(Spacing.md)
            }
            .frame(maxWidth: .infinity, maxHeight: .infinity)
        }
    }

    // MARK: - Shared Sections

    private var waveformPreviewSection: some View {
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
                if let a = selectedAudio {
                    Button(role: .destructive) {
                        Task { await deleteAudioAsset(a.id) }
                    } label: {
                        Image(systemName: "trash")
                    }
                    .buttonStyle(.borderless)
                    .help(AppStrings.t("Delete Take", tr: "Kaydı Sil"))
                }
            }
        }
    }

    private var generatedTakesSection: some View {
        VStack(alignment: .leading, spacing: 6) {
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
    }

    // MARK: - Networking

    private func reloadAll() async {
        do {
            guard let base = URL(string: vm.serverURL) else { return }
            func get<T: Decodable>(_ path: String) async throws -> T {
                var req = URLRequest(url: base.appendingPathComponent(path))
                req.setValue("Bearer \(vm.sessionToken)", forHTTPHeaderField: "Authorization")
                let (data, _) = try await URLSession.shared.data(for: req)
                return try JSONDecoder().decode(T.self, from: data)
            }
            audioModels = try await get("audio/models")
            await reloadVoices()
            audioAssets = try await get("audio/assets")
            if selectedVoiceID == nil {
                selectedVoiceID = voices.first(where: { $0.language == "tr" })?.id ?? voices.first?.id
            }
            syncSelectedVoiceEditor(selectedVoiceID)
            await loadVoiceVersions(selectedVoiceID)
            if selectedAudioID == nil, let first = audioAssets.first {
                selectedAudioID = first.id
                await loadAudioPreview(assetID: first.id)
            }
        } catch {
            errorMessage = Self.friendlyErrorMessage(error.localizedDescription)
        }
    }

    private func reloadVoices() async {
        guard let base = URL(string: vm.serverURL) else { return }
        var comps = URLComponents(url: base.appendingPathComponent("voices"), resolvingAgainstBaseURL: false)!
        comps.queryItems = [URLQueryItem(name: "include_archived", value: showArchivedVoices ? "true" : "false")]
        var req = URLRequest(url: comps.url!)
        req.setValue("Bearer \(vm.sessionToken)", forHTTPHeaderField: "Authorization")
        if let (data, _) = try? await URLSession.shared.data(for: req),
           let decoded = try? JSONDecoder().decode([VoiceProfileDTO].self, from: data) {
            voices = decoded
        }
    }

    private func syncSelectedVoiceEditor(_ id: String?) {
        guard let v = voices.first(where: { $0.id == id }) else { return }
        editVoiceName = v.name
        editVoiceDesc = v.description
        editVoiceLang = v.language
        editVoicePreset = v.presetVoice ?? ""
        editVoiceChangeNote = ""
    }

    private func loadVoiceVersions(_ id: String?) async {
        guard let id, let base = URL(string: vm.serverURL) else { voiceVersions = []; return }
        var req = URLRequest(url: base.appendingPathComponent("voices/\(id)/versions"))
        req.setValue("Bearer \(vm.sessionToken)", forHTTPHeaderField: "Authorization")
        if let (data, resp) = try? await URLSession.shared.data(for: req),
           let http = resp as? HTTPURLResponse, (200...299).contains(http.statusCode),
           let decoded = try? JSONDecoder().decode([VoiceProfileVersionDTO].self, from: data) {
            voiceVersions = decoded
        } else {
            voiceVersions = []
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
            guard let base = URL(string: vm.serverURL) else { return }
            var req = URLRequest(url: base.appendingPathComponent("audio/generate"))
            req.httpMethod = "POST"
            req.setValue("Bearer \(vm.sessionToken)", forHTTPHeaderField: "Authorization")
            req.setValue("application/json", forHTTPHeaderField: "Content-Type")
            req.timeoutInterval = 300
            let body: [String: Any?] = [
                "text": scriptText,
                "voice_profile_id": selectedVoice?.id,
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

    private func addDialogueTurn() {
        let fallback = voices.first
        dialogueTurns.append(
            DialogueTurnDraft(
                speaker: "Speaker \(dialogueTurns.count + 1)",
                voiceProfileID: fallback?.id ?? "",
                text: "",
                language: fallback?.language ?? "tr",
                pauseS: 0.25
            )
        )
    }

    private func generateDialogue() async {
        isGenerating = true
        errorMessage = nil
        statusMessage = nil
        defer { isGenerating = false }
        do {
            guard let base = URL(string: vm.serverURL) else { return }
            var req = URLRequest(url: base.appendingPathComponent("audio/dialogue"))
            req.httpMethod = "POST"
            req.setValue("Bearer \(vm.sessionToken)", forHTTPHeaderField: "Authorization")
            req.setValue("application/json", forHTTPHeaderField: "Content-Type")
            req.timeoutInterval = 360
            let segs = dialogueTurns.map { t -> [String: Any] in
                [
                    "speaker": t.speaker,
                    "voice_profile_id": t.voiceProfileID,
                    "text": t.text,
                    "language": t.language,
                    "pause_s": t.pauseS,
                ]
            }
            req.httpBody = try JSONSerialization.data(withJSONObject: ["segments": segs, "normalize": dialogueNormalize])
            let (data, resp) = try await URLSession.shared.data(for: req)
            guard let http = resp as? HTTPURLResponse, (200...299).contains(http.statusCode) else {
                throw NSError(domain: "MyGent", code: 500, userInfo: [NSLocalizedDescriptionKey: String(data: data, encoding: .utf8) ?? "Dialogue failed"])
            }
            let res = try JSONDecoder().decode(DialogueAPIResponse.self, from: data)
            audioAssets.insert(res.assembled, at: 0)
            selectedAudioID = res.assembled.id
            statusMessage = String(format: "Dialogue assembled: %d turns · %.2fs", res.segment_ids.count, res.assembled.durationS)
            await loadAudioPreview(assetID: res.assembled.id)
        } catch {
            errorMessage = Self.friendlyErrorMessage(error.localizedDescription)
        }
    }

    private func createVoiceProfile() async {
        isGenerating = true
        errorMessage = nil
        defer { isGenerating = false }
        do {
            guard let base = URL(string: vm.serverURL) else { return }
            var req = URLRequest(url: base.appendingPathComponent("voices"))
            req.httpMethod = "POST"
            req.setValue("Bearer \(vm.sessionToken)", forHTTPHeaderField: "Authorization")
            req.setValue("application/json", forHTTPHeaderField: "Content-Type")
            var body: [String: Any] = [
                "name": newVoiceName.trimmingCharacters(in: .whitespaces),
                "description": newVoiceDesc,
                "model_id": newVoiceModel,
                "language": newVoiceLang,
                "voice_type": newVoiceType,
                "consent_confirmed": newVoiceConsent,
                "commercial_allowed": newVoiceCommercial,
            ]
            if newVoiceModel == "kokoro-82m-bf16" { body["preset_voice"] = newVoicePreset }
            req.httpBody = try JSONSerialization.data(withJSONObject: body)
            let (data, resp) = try await URLSession.shared.data(for: req)
            guard let http = resp as? HTTPURLResponse, (200...299).contains(http.statusCode) else {
                throw NSError(domain: "MyGent", code: 400, userInfo: [NSLocalizedDescriptionKey: String(data: data, encoding: .utf8) ?? "Create failed"])
            }
            let created = try JSONDecoder().decode(VoiceProfileDTO.self, from: data)
            voices.insert(created, at: 0)
            selectedVoiceID = created.id
            syncSelectedVoiceEditor(created.id)
            newVoiceName = ""
            newVoiceDesc = ""
            statusMessage = "Created voice profile \(created.name)"
        } catch {
            errorMessage = Self.friendlyErrorMessage(error.localizedDescription)
        }
    }

    private func updateVoiceProfile(_ v: VoiceProfileDTO) async {
        isGenerating = true
        errorMessage = nil
        defer { isGenerating = false }
        do {
            guard let base = URL(string: vm.serverURL) else { return }
            var req = URLRequest(url: base.appendingPathComponent("voices/\(v.id)"))
            req.httpMethod = "PUT"
            req.setValue("Bearer \(vm.sessionToken)", forHTTPHeaderField: "Authorization")
            req.setValue("application/json", forHTTPHeaderField: "Content-Type")
            var body: [String: Any] = [
                "name": editVoiceName.trimmingCharacters(in: .whitespaces),
                "description": editVoiceDesc,
                "language": editVoiceLang,
                "change_note": editVoiceChangeNote.isEmpty ? "updated" : editVoiceChangeNote,
            ]
            if !editVoicePreset.isEmpty { body["preset_voice"] = editVoicePreset }
            req.httpBody = try JSONSerialization.data(withJSONObject: body)
            let (data, resp) = try await URLSession.shared.data(for: req)
            guard let http = resp as? HTTPURLResponse, (200...299).contains(http.statusCode) else {
                throw NSError(domain: "MyGent", code: 400, userInfo: [NSLocalizedDescriptionKey: String(data: data, encoding: .utf8) ?? "Update failed"])
            }
            let updated = try JSONDecoder().decode(VoiceProfileDTO.self, from: data)
            if let idx = voices.firstIndex(where: { $0.id == v.id }) { voices[idx] = updated }
            await loadVoiceVersions(v.id)
            statusMessage = "Saved \(updated.name) (v\(updated.version))"
        } catch {
            errorMessage = Self.friendlyErrorMessage(error.localizedDescription)
        }
    }

    private func toggleArchiveVoice(_ v: VoiceProfileDTO) async {
        isGenerating = true
        errorMessage = nil
        defer { isGenerating = false }
        do {
            guard let base = URL(string: vm.serverURL) else { return }
            var req = URLRequest(url: base.appendingPathComponent("voices/\(v.id)"))
            req.httpMethod = "PUT"
            req.setValue("Bearer \(vm.sessionToken)", forHTTPHeaderField: "Authorization")
            req.setValue("application/json", forHTTPHeaderField: "Content-Type")
            let nextArchived = !(v.archived == true)
            req.httpBody = try JSONSerialization.data(withJSONObject: ["archived": nextArchived, "change_note": nextArchived ? "archived" : "unarchived"])
            let (_, resp) = try await URLSession.shared.data(for: req)
            guard let http = resp as? HTTPURLResponse, (200...299).contains(http.statusCode) else {
                throw NSError(domain: "MyGent", code: 400, userInfo: [NSLocalizedDescriptionKey: "Archive toggle failed"])
            }
            await reloadVoices()
            statusMessage = nextArchived ? "Archived \(v.name)" : "Unarchived \(v.name)"
        } catch {
            errorMessage = Self.friendlyErrorMessage(error.localizedDescription)
        }
    }

    private func deleteVoiceProfile(_ id: String) async {
        isGenerating = true
        errorMessage = nil
        defer { isGenerating = false }
        do {
            guard let base = URL(string: vm.serverURL) else { return }
            var req = URLRequest(url: base.appendingPathComponent("voices/\(id)"))
            req.httpMethod = "DELETE"
            req.setValue("Bearer \(vm.sessionToken)", forHTTPHeaderField: "Authorization")
            let (data, resp) = try await URLSession.shared.data(for: req)
            guard let http = resp as? HTTPURLResponse, (200...299).contains(http.statusCode) else {
                throw NSError(domain: "MyGent", code: 409, userInfo: [NSLocalizedDescriptionKey: String(data: data, encoding: .utf8) ?? "Delete failed"])
            }
            voices.removeAll { $0.id == id }
            selectedVoiceID = voices.first?.id
            syncSelectedVoiceEditor(selectedVoiceID)
            statusMessage = "Deleted voice profile"
        } catch {
            errorMessage = Self.friendlyErrorMessage(error.localizedDescription)
        }
    }

    private func deleteAudioAsset(_ id: String) async {
        do {
            guard let base = URL(string: vm.serverURL) else { return }
            var req = URLRequest(url: base.appendingPathComponent("audio/assets/\(id)"))
            req.httpMethod = "DELETE"
            req.setValue("Bearer \(vm.sessionToken)", forHTTPHeaderField: "Authorization")
            let (_, resp) = try await URLSession.shared.data(for: req)
            guard let http = resp as? HTTPURLResponse, (200...299).contains(http.statusCode) else { return }
            audioAssets.removeAll { $0.id == id }
            if selectedAudioID == id {
                player?.stop()
                waveformSamples = []
                selectedAudioID = audioAssets.first?.id
            }
            statusMessage = "Deleted audio take"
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
