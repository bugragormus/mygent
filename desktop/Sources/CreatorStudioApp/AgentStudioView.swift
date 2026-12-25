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
    public let agents: [AgentProfileRecord]
    public let onRefresh: () -> Void

    public init(agents: [AgentProfileRecord], onRefresh: @escaping () -> Void) {
        self.agents = agents
        self.onRefresh = onRefresh
    }

    public var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                Text(AppStrings.t("Agent Studio", tr: "Ajan Stüdyosu"))
                    .font(.title3.bold())
                Spacer()
                Button(AppStrings.t("Refresh", tr: "Yenile"), action: onRefresh)
                    .accessibilityLabel("Refresh agent profiles")
            }
            if agents.isEmpty {
                ContentUnavailableView(
                    AppStrings.t("No Agents Loaded", tr: "Ajan Bulunamadı"),
                    systemImage: "person.3",
                    description: Text(AppStrings.t("Connect to the local API to view configured agent templates.", tr: "Ajan şablonlarını görmek için yerel API'ye bağlanın."))
                )
            } else {
                List(agents) { a in
                    VStack(alignment: .leading, spacing: 4) {
                        HStack {
                            Text(a.name).font(.headline)
                            if a.isTemplate {
                                Text("TEMPLATE")
                                    .font(.caption2.bold())
                                    .padding(.horizontal, 5)
                                    .padding(.vertical, 2)
                                    .background(Color.accentColor.opacity(0.18))
                                    .cornerRadius(4)
                            }
                            Spacer()
                            Text(a.enabled ? "ON" : "OFF")
                                .font(.caption2.bold())
                                .foregroundStyle(a.enabled ? .green : .secondary)
                        }
                        Text("\(a.role) · \(a.modelID) (\(a.runtime)) · retries: \(a.maxRetries) · budget: \(a.executionBudgetS)s")
                            .font(.caption)
                            .foregroundStyle(.secondary)
                        if !a.allowedTools.isEmpty {
                            Text("Tools: \(a.allowedTools.joined(separator: ", "))")
                                .font(.caption2)
                                .foregroundStyle(.secondary)
                        }
                    }
                    .padding(.vertical, 4)
                    .accessibilityElement(children: .combine)
                }
            }
        }
        .padding(16)
    }
}

public struct ProjectsView: View {
    public let projects: [ProjectRecord]
    @State private var newName: String = ""
    @State private var newDescription: String = ""
    public let onCreate: (String, String) -> Void

    public init(projects: [ProjectRecord], onCreate: @escaping (String, String) -> Void) {
        self.projects = projects
        self.onCreate = onCreate
    }

    public var body: some View {
        Form {
            Section(AppStrings.t("New Project", tr: "Yeni Proje")) {
                TextField(AppStrings.t("Name", tr: "Ad"), text: $newName)
                TextField(AppStrings.t("Description", tr: "Açıklama"), text: $newDescription)
                Button(AppStrings.t("Create Project", tr: "Proje Oluştur")) {
                    onCreate(newName, newDescription)
                    newName = ""
                    newDescription = ""
                }
                .disabled(newName.trimmingCharacters(in: .whitespaces).isEmpty)
                .accessibilityLabel("Create project")
            }
            Section(AppStrings.t("Projects", tr: "Projeler")) {
                if projects.isEmpty {
                    Text(AppStrings.t("No projects yet.", tr: "Henüz proje yok."))
                        .foregroundStyle(.secondary)
                } else {
                    ForEach(projects) { p in
                        VStack(alignment: .leading) {
                            Text(p.name).font(.headline)
                            Text(p.description).font(.caption).foregroundStyle(.secondary)
                        }
                    }
                }
            }
        }
        .formStyle(.grouped)
    }
}
