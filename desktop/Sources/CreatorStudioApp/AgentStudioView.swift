import SwiftUI

public struct AgentProfileRecord: Codable, Identifiable, Sendable {
    public let id: String
    public let name: String
    public let description: String
    public let role: String
    public let systemPrompt: String
    public let modelID: String
    public let runtime: String
    public let allowedTools: [String]
    public let maxRetries: Int
    public let executionBudgetS: Int
    public let enabled: Bool
    public let isTemplate: Bool

    enum CodingKeys: String, CodingKey {
        case id, name, description, role, runtime, enabled
        case systemPrompt = "system_prompt"
        case modelID = "model_id"
        case allowedTools = "allowed_tools"
        case maxRetries = "max_retries"
        case executionBudgetS = "execution_budget_s"
        case isTemplate = "is_template"
    }
}

public struct ProjectRecord: Codable, Identifiable, Sendable {
    public let id: String
    public let name: String
    public let description: String
    public let createdAt: String

    enum CodingKeys: String, CodingKey {
        case id, name, description
        case createdAt = "created_at"
    }
}

public struct AgentStudioView: View {
    @Environment(\.theme) private var theme
    @ObservedObject var vm: StudioViewModel
    @State private var search: String = ""
    @State private var selectedID: String?
    @State private var draftName: String = ""
    @State private var draftDesc: String = ""
    @State private var draftPrompt: String = ""
    @State private var draftModel: String = "qwen3-4b-4bit"
    @State private var draftRetries: Int = 2
    @State private var draftBudget: Int = 120
    @State private var draftEnabled: Bool = true
    @State private var memKey: String = ""
    @State private var memValue: String = ""

    public init(vm: StudioViewModel) {
        self.vm = vm
    }

    private var filtered: [AgentProfileRecord] {
        if search.trimmingCharacters(in: .whitespaces).isEmpty { return vm.agents }
        return vm.agents.filter { $0.name.localizedCaseInsensitiveContains(search) || $0.role.localizedCaseInsensitiveContains(search) }
    }

    private var selected: AgentProfileRecord? {
        vm.agents.first(where: { $0.id == selectedID }) ?? filtered.first
    }

    public var body: some View {
        VStack(spacing: 0) {
            WorkspaceHeader(
                AppStrings.t("Agent Studio", tr: "Ajan Stüdyosu"),
                subtitle: AppStrings.t("Configurable templates, permissions, memory, and execution logs", tr: "Yapılandırılabilir şablonlar, izinler, bellek ve çalışma günlükleri")
            ) {
                Button(AppStrings.t("Refresh", tr: "Yenile")) { Task { await vm.refreshAll() } }
                    .buttonStyle(.bordered)
            }
            HSplitView {
                VStack(spacing: 0) {
                    TextField(AppStrings.t("Search agents…", tr: "Ajan ara…"), text: $search)
                        .textFieldStyle(.roundedBorder)
                        .padding(Spacing.sm)
                    List(filtered, selection: $selectedID) { a in
                        VStack(alignment: .leading, spacing: 2) {
                            HStack {
                                Text(a.name).font(AppTypography.body.weight(.medium))
                                Spacer()
                                if a.isTemplate { StatusBadge("TPL", tone: .accent) }
                            }
                            Text("\(a.role) · \(a.modelID)").font(AppTypography.mono).foregroundStyle(theme.textMuted)
                        }
                        .tag(a.id)
                    }
                }
                .frame(minWidth: 230, maxWidth: 290)

                ScrollView {
                    if let agent = selected {
                        VStack(alignment: .leading, spacing: Spacing.md) {
                            InspectorSection(AppStrings.t("Configuration", tr: "Yapılandırma")) {
                                TextField(AppStrings.t("Name", tr: "Ad"), text: $draftName).textFieldStyle(.roundedBorder)
                                TextField(AppStrings.t("Description", tr: "Açıklama"), text: $draftDesc).textFieldStyle(.roundedBorder)
                                Picker(AppStrings.t("Model", tr: "Model"), selection: $draftModel) {
                                    ForEach(vm.models) { m in Text(m.id).tag(m.id) }
                                }
                                Text(AppStrings.t("System Prompt", tr: "Sistem İstemi")).font(AppTypography.metadata).foregroundStyle(theme.textMuted)
                                TextEditor(text: $draftPrompt)
                                    .font(AppTypography.monoBody)
                                    .frame(minHeight: 110)
                                    .overlay(RoundedRectangle(cornerRadius: Radii.control).stroke(theme.border))
                                HStack {
                                    Stepper(AppStrings.t("Retries: \(draftRetries)", tr: "Tekrar: \(draftRetries)"), value: $draftRetries, in: 0...5)
                                    Spacer()
                                    Stepper(AppStrings.t("Budget: \(draftBudget)s", tr: "Süre: \(draftBudget)sn"), value: $draftBudget, in: 30...600, step: 30)
                                }
                                Toggle(AppStrings.t("Enabled", tr: "Etkin"), isOn: $draftEnabled)
                                Text("Allowed tools: \(agent.allowedTools.joined(separator: ", "))")
                                    .font(AppTypography.mono)
                                    .foregroundStyle(theme.textMuted)
                                HStack {
                                    Button(AppStrings.t("Save Changes", tr: "Kaydet")) {
                                        Task {
                                            await vm.updateAgent(
                                                id: agent.id,
                                                name: draftName,
                                                description: draftDesc,
                                                systemPrompt: draftPrompt,
                                                modelID: draftModel,
                                                maxRetries: draftRetries,
                                                executionBudgetS: draftBudget,
                                                enabled: draftEnabled
                                            )
                                        }
                                    }
                                    .buttonStyle(.borderedProminent)
                                    .tint(theme.accent)
                                    Button(AppStrings.t("Revert", tr: "Geri Al")) { loadDraft(agent) }
                                        .buttonStyle(.bordered)
                                }
                            }
                            InspectorSection(AppStrings.t("Project Memory", tr: "Proje Belleği")) {
                                ForEach(vm.agentMemory[agent.id] ?? []) { m in
                                    Text("• \(m.key): \(m.value)").font(AppTypography.mono)
                                }
                                HStack {
                                    TextField("key", text: $memKey).textFieldStyle(.roundedBorder).frame(maxWidth: 120)
                                    TextField("value", text: $memValue).textFieldStyle(.roundedBorder)
                                    Button(AppStrings.t("Add", tr: "Ekle")) {
                                        Task {
                                            await vm.addAgentMemory(agentID: agent.id, key: memKey, value: memValue)
                                            memKey = ""; memValue = ""
                                        }
                                    }
                                    .disabled(memKey.isEmpty || memValue.isEmpty)
                                }
                            }
                            InspectorSection(AppStrings.t("Execution History", tr: "Çalışma Geçmişi")) {
                                let logs = vm.agentExecutions[agent.id] ?? []
                                if logs.isEmpty {
                                    Text(AppStrings.t("No execution records yet.", tr: "Henüz çalışma kaydı yok."))
                                        .font(AppTypography.secondary)
                                        .foregroundStyle(theme.textMuted)
                                } else {
                                    ForEach(logs) { l in
                                        HStack {
                                            StatusBadge(l.status.uppercased(), tone: l.status == "succeeded" ? .success : .error)
                                            Text("\(l.elapsedMS) ms").font(AppTypography.mono)
                                            if let err = l.errorMessage { Text(err).font(AppTypography.metadata).lineLimit(1).foregroundStyle(theme.error) }
                                        }
                                    }
                                }
                            }
                        }
                        .padding(Spacing.xl)
                        .task(id: agent.id) {
                            loadDraft(agent)
                            await vm.loadAgentDetails(agent.id)
                        }
                    } else {
                        EmptyStateCard(
                            icon: "person.3",
                            title: AppStrings.t("No Agent Selected", tr: "Ajan Seçilmedi"),
                            message: AppStrings.t("Connect to the local API to configure agents.", tr: "Ajanları yapılandırmak için yerel API'ye bağlanın.")
                        )
                    }
                }
            }
        }
        .background(theme.canvas)
    }

    private func loadDraft(_ a: AgentProfileRecord) {
        draftName = a.name
        draftDesc = a.description
        draftPrompt = a.systemPrompt
        draftModel = a.modelID
        draftRetries = a.maxRetries
        draftBudget = a.executionBudgetS
        draftEnabled = a.enabled
    }
}
