import Foundation

public enum APIError: LocalizedError, Sendable {
    case invalidLoopbackURL
    case httpStatus(Int, String)
    case decodingFailed(String)

    public var errorDescription: String? {
        switch self {
        case .invalidLoopbackURL:
            return AppStrings.t(
                "API URL must point to loopback (127.0.0.1 or localhost).",
                tr: "API adresi yerel loopback (127.0.0.1 veya localhost) olmalıdır."
            )
        case .httpStatus(let code, let detail):
            return "HTTP \(code): \(detail)"
        case .decodingFailed(let message):
            return "Decode error: \(message)"
        }
    }
}

public actor APIClient {
    private let baseURL: URL
    private let token: String
    private let session: URLSession

    public init(baseURLString: String, token: String, session: URLSession = .shared) throws {
        guard
            let url = URL(string: baseURLString.trimmingCharacters(in: .whitespacesAndNewlines)),
            let host = url.host,
            host == "127.0.0.1" || host == "localhost"
        else {
            throw APIError.invalidLoopbackURL
        }
        self.baseURL = url
        self.token = token
        self.session = session
    }

    // MARK: - System & Models
    public func health() async throws -> HealthResponse {
        try await request("GET", path: "/health", requiresAuth: false)
    }

    public func systemInfo() async throws -> SystemInfo {
        try await request("GET", path: "/system")
    }

    public func listModels() async throws -> [ModelRecord] {
        try await request("GET", path: "/models")
    }

    public func listModelsWithStatus() async throws -> [ModelStatusRecord] {
        try await request("GET", path: "/models/status")
    }

    public func searchHub(query: String, limit: Int = 15) async throws -> [HubSearchItem] {
        let encoded = query.addingPercentEncoding(withAllowedCharacters: .urlQueryAllowed) ?? query
        let res: HubSearchResponse = try await request("GET", path: "/hub/search?q=\(encoded)&limit=\(limit)")
        return res.results
    }

    public func downloadModel(modelID: String) async throws -> ModelDownloadRecord {
        struct Payload: Codable { let model_id: String }
        return try await request("POST", path: "/models/download", body: Payload(model_id: modelID))
    }

    public func listModelDownloads() async throws -> [ModelDownloadRecord] {
        try await request("GET", path: "/models/downloads")
    }

    public func cancelModelDownload(id: String) async throws -> ModelDownloadRecord {
        try await request("POST", path: "/models/downloads/\(id)/cancel")
    }

    public func resumeModelDownload(id: String) async throws -> ModelDownloadRecord {
        try await request("POST", path: "/models/downloads/\(id)/resume")
    }

    // MARK: - Jobs
    public func listJobs() async throws -> [JobRecord] {
        try await request("GET", path: "/jobs")
    }

    public func enqueueGeneration(_ body: GenerateRequestBody) async throws -> GenerateJobEnvelope {
        try await request("POST", path: "/jobs/generate", body: body)
    }

    public func cancelJob(jobID: String) async throws -> JobRecord {
        try await request("POST", path: "/jobs/\(jobID)/cancel")
    }

    public func resumeJob(jobID: String) async throws -> JobRecord {
        try await request("POST", path: "/jobs/\(jobID)/resume")
    }

    public func deleteJob(jobID: String) async throws {
        try await requestDelete(path: "/jobs/\(jobID)")
    }

    // MARK: - Assets
    public func listAssets() async throws -> [AssetRecord] {
        try await request("GET", path: "/assets")
    }

    public func fetchAssetBytes(assetID: String) async throws -> Data {
        let req = makeRequest("GET", path: "/assets/\(assetID)/file", requiresAuth: true)
        let (data, response) = try await session.data(for: req)
        try validate(response, data: data)
        return data
    }

    public func exportAssetBytes(assetID: String, mode: String) async throws -> Data {
        let req = makeRequest("GET", path: "/assets/\(assetID)/export?mode=\(mode)", requiresAuth: true)
        let (data, response) = try await session.data(for: req)
        try validate(response, data: data)
        return data
    }

    public func listReviews(assetID: String) async throws -> [ReviewRecord] {
        try await request("GET", path: "/assets/\(assetID)/reviews")
    }

    public func approveAsset(assetID: String, approved: Bool, commercialExport: Bool) async throws {
        struct Payload: Codable {
            let approved: Bool
            let commercial_export_requested: Bool
        }
        let _: EmptyResponse = try await requestIgnoreBody(
            "POST",
            path: "/assets/\(assetID)/approve",
            body: Payload(approved: approved, commercial_export_requested: commercialExport)
        )
    }

    public func deleteAsset(assetID: String) async throws {
        try await requestDelete(path: "/assets/\(assetID)")
    }

    // MARK: - Characters
    public func listCharacters() async throws -> [CharacterRecord] {
        try await request("GET", path: "/characters")
    }

    public func createCharacter(name: String, appearance: String, style: String) async throws -> CharacterRecord {
        struct Payload: Codable { let name: String; let appearance: String; let style: String }
        return try await request("POST", path: "/characters", body: Payload(name: name, appearance: appearance, style: style))
    }

    public func updateCharacter(id: String, name: String, appearance: String, style: String, note: String = "updated") async throws -> CharacterRecord {
        struct Payload: Codable { let name: String; let appearance: String; let style: String; let change_note: String }
        return try await request("PUT", path: "/characters/\(id)", body: Payload(name: name, appearance: appearance, style: style, change_note: note))
    }

    public func deleteCharacter(id: String) async throws {
        try await requestDelete(path: "/characters/\(id)")
    }

    public struct ImportAssetResponse: Codable, Sendable {
        public let asset: AssetRecord
        public let media_type: String
        public let mime_type: String
        public let character: CharacterRecord?
    }

    public func importLocalAsset(
        filePath: String,
        projectID: String? = nil,
        characterID: String? = nil,
        attachAsReference: Bool = false,
        label: String = "",
        notes: String = ""
    ) async throws -> ImportAssetResponse {
        struct Payload: Codable {
            let file_path: String
            let project_id: String?
            let character_id: String?
            let attach_as_reference: Bool
            let label: String
            let notes: String
        }
        return try await request(
            "POST",
            path: "/assets/import",
            body: Payload(
                file_path: filePath,
                project_id: projectID,
                character_id: characterID,
                attach_as_reference: attachAsReference,
                label: label,
                notes: notes
            )
        )
    }

    public func addCharacterReference(characterID: String, assetID: String) async throws -> CharacterRecord {
        struct Payload: Codable { let asset_id: String }
        return try await request("POST", path: "/characters/\(characterID)/references", body: Payload(asset_id: assetID))
    }

    public func listCharacterVersions(characterID: String) async throws -> [CharacterVersionRecord] {
        try await request("GET", path: "/characters/\(characterID)/versions")
    }

    // MARK: - Projects
    public func listProjects() async throws -> [ProjectRecord] {
        try await request("GET", path: "/projects")
    }

    public func createProject(name: String, description: String) async throws -> ProjectRecord {
        struct Payload: Codable { let name: String; let description: String }
        return try await request("POST", path: "/projects", body: Payload(name: name, description: description))
    }

    public func updateProject(id: String, name: String, description: String) async throws -> ProjectRecord {
        struct Payload: Codable { let name: String; let description: String }
        return try await request("PUT", path: "/projects/\(id)", body: Payload(name: name, description: description))
    }

    public func deleteProject(id: String) async throws {
        try await requestDelete(path: "/projects/\(id)")
    }

    public func listProjectAssets(id: String) async throws -> [AssetRecord] {
        try await request("GET", path: "/projects/\(id)/assets")
    }

    public func listProjectAssignments(id: String) async throws -> ProjectAssignmentsRecord {
        try await request("GET", path: "/projects/\(id)/assignments")
    }

    public func assignToProject(projectID: String, kind: String, targetID: String) async throws -> ProjectAssignmentsRecord {
        struct Payload: Codable { let kind: String; let target_id: String }
        return try await request("POST", path: "/projects/\(projectID)/assignments", body: Payload(kind: kind, target_id: targetID))
    }

    // MARK: - Agents
    public func listAgents() async throws -> [AgentProfileRecord] {
        try await request("GET", path: "/agents")
    }

    public func updateAgent(
        id: String,
        name: String,
        description: String,
        systemPrompt: String,
        modelID: String,
        maxRetries: Int,
        executionBudgetS: Int,
        enabled: Bool
    ) async throws -> AgentProfileRecord {
        struct Payload: Codable {
            let name: String
            let description: String
            let system_prompt: String
            let model_id: String
            let max_retries: Int
            let execution_budget_s: Int
            let enabled: Bool
        }
        return try await request(
            "PUT",
            path: "/agents/\(id)",
            body: Payload(
                name: name,
                description: description,
                system_prompt: systemPrompt,
                model_id: modelID,
                max_retries: maxRetries,
                execution_budget_s: executionBudgetS,
                enabled: enabled
            )
        )
    }

    public func deleteAgent(id: String) async throws {
        try await requestDelete(path: "/agents/\(id)")
    }

    public func listAgentMemory(agentID: String) async throws -> [AgentMemoryRecord] {
        try await request("GET", path: "/agents/\(agentID)/memory")
    }

    public func upsertAgentMemory(agentID: String, key: String, value: String, projectID: String? = nil) async throws -> AgentMemoryRecord {
        struct Payload: Codable { let key: String; let value: String; let project_id: String? }
        return try await request("POST", path: "/agents/\(agentID)/memory", body: Payload(key: key, value: value, project_id: projectID))
    }

    public func listAgentExecutions(agentID: String) async throws -> [AgentExecutionRecord] {
        try await request("GET", path: "/agents/\(agentID)/executions")
    }

    // MARK: - Workflows
    public func listWorkflows() async throws -> [WorkflowRunRecord] {
        try await request("GET", path: "/workflows")
    }

    public func runWorkflow(_ body: WorkflowRunRequestBody) async throws -> WorkflowRunEnvelope {
        try await request("POST", path: "/workflows/run", body: body)
    }

    public func cancelWorkflow(runID: String) async throws {
        let _: EmptyResponse = try await requestIgnoreBody("POST", path: "/workflows/\(runID)/cancel", body: EmptyResponse())
    }

    public func deleteWorkflow(runID: String) async throws {
        try await requestDelete(path: "/workflows/\(runID)")
    }

    public func listWorkflowDefinitions() async throws -> [WorkflowDefinitionRecord] {
        try await request("GET", path: "/workflow-definitions")
    }

    public func deleteWorkflowDefinition(id: String) async throws {
        try await requestDelete(path: "/workflow-definitions/\(id)")
    }

    // MARK: - Phase 5 Visual Workflow Graphs
    public func getGraphCatalog() async throws -> [NodeTypeSpecDTO] {
        let res: GraphCatalogResponse = try await request("GET", path: "/graph-catalog")
        return res.nodes
    }

    public func listGraphs() async throws -> [GraphWorkflowDTO] {
        try await request("GET", path: "/graphs")
    }

    public func updateGraph(id: String, name: String, graph: GraphPayloadDTO) async throws -> GraphWorkflowDTO {
        struct Payload: Codable { let name: String; let graph: GraphPayloadDTO }
        return try await request("PUT", path: "/graphs/\(id)", body: Payload(name: name, graph: graph))
    }

    public func duplicateGraph(id: String) async throws -> GraphWorkflowDTO {
        try await request("POST", path: "/graphs/\(id)/duplicate")
    }

    public func publishGraph(id: String) async throws -> GraphWorkflowDTO {
        try await request("POST", path: "/graphs/\(id)/publish")
    }

    public func validateGraph(id: String) async throws -> GraphValidationDTO {
        try await request("POST", path: "/graphs/\(id)/validate")
    }

    public func runGraph(id: String) async throws -> GraphRunDTO {
        try await request("POST", path: "/graphs/\(id)/run")
    }

    public func listGraphRuns() async throws -> [GraphRunDTO] {
        try await request("GET", path: "/graph-runs")
    }

    public func cancelGraphRun(id: String) async throws -> GraphRunDTO {
        try await request("POST", path: "/graph-runs/\(id)/cancel")
    }

    // MARK: - SSE Stream
    public func streamEvents(onEvent: @escaping @Sendable (String, Data?) -> Void) async throws {
        let req = makeRequest("GET", path: "/events", requiresAuth: true)
        let (bytes, response) = try await session.bytes(for: req)
        if let http = response as? HTTPURLResponse, !(200...299).contains(http.statusCode) {
            var body = Data()
            for try await b in bytes {
                body.append(b)
                if body.count >= 256 { break }
            }
            try validate(response, data: body)
        }
        var currentEvent = ""
        for try await line in bytes.lines {
            if line.hasPrefix("event:") {
                currentEvent = line.dropFirst(6).trimmingCharacters(in: .whitespaces)
            } else if line.hasPrefix("data:") {
                let raw = line.dropFirst(5).trimmingCharacters(in: .whitespaces)
                if !currentEvent.isEmpty && currentEvent != "connected" {
                    onEvent(currentEvent, raw.data(using: .utf8))
                }
                currentEvent = ""
            }
        }
    }

    // MARK: - Helpers
    private struct EmptyResponse: Codable {}

    private func request<T: Decodable>(_ method: String, path: String, requiresAuth: Bool = true) async throws -> T {
        let req = makeRequest(method, path: path, requiresAuth: requiresAuth)
        let (data, response) = try await session.data(for: req)
        try validate(response, data: data)
        do {
            return try JSONDecoder().decode(T.self, from: data)
        } catch {
            throw APIError.decodingFailed(error.localizedDescription)
        }
    }

    private func request<T: Decodable, B: Encodable>(_ method: String, path: String, body: B, requiresAuth: Bool = true) async throws -> T {
        var req = makeRequest(method, path: path, requiresAuth: requiresAuth)
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        req.httpBody = try JSONEncoder().encode(body)
        let (data, response) = try await session.data(for: req)
        try validate(response, data: data)
        do {
            return try JSONDecoder().decode(T.self, from: data)
        } catch {
            throw APIError.decodingFailed(error.localizedDescription)
        }
    }

    private func requestIgnoreBody<B: Encodable>(_ method: String, path: String, body: B) async throws -> EmptyResponse {
        var req = makeRequest(method, path: path, requiresAuth: true)
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        req.httpBody = try JSONEncoder().encode(body)
        let (data, response) = try await session.data(for: req)
        try validate(response, data: data)
        return EmptyResponse()
    }

    private func requestDelete(path: String) async throws {
        let req = makeRequest("DELETE", path: path, requiresAuth: true)
        let (data, response) = try await session.data(for: req)
        try validate(response, data: data)
    }

    private func makeRequest(_ method: String, path: String, requiresAuth: Bool) -> URLRequest {
        var comps = URLComponents(url: baseURL, resolvingAgainstBaseURL: false)!
        if let qIndex = path.firstIndex(of: "?") {
            comps.path = String(path[..<qIndex])
            comps.query = String(path[path.index(after: qIndex)...])
        } else {
            comps.path = path
        }
        var req = URLRequest(url: comps.url ?? baseURL)
        req.httpMethod = method
        req.timeoutInterval = 180
        if requiresAuth && !token.isEmpty {
            req.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization")
        }
        return req
    }

    private func validate(_ response: URLResponse, data: Data) throws {
        guard let http = response as? HTTPURLResponse else {
            throw APIError.httpStatus(0, "Non-HTTP response")
        }
        guard (200...299).contains(http.statusCode) else {
            let text = String(data: data, encoding: .utf8) ?? ""
            throw APIError.httpStatus(http.statusCode, String(text.prefix(240)))
        }
    }

    // MARK: - Phase 6.7B: LoRA Registry & Dataset Studio

    public func listLoras(includeArchived: Bool = false) async throws -> [LoraAdapterRecord] {
        try await request("GET", path: "/loras?include_archived=\(includeArchived)")
    }

    public func registerLora(
        name: String,
        description: String,
        filePath: String,
        baseModelID: String,
        baseArchitecture: String,
        baseRevision: String,
        triggerTokens: [String],
        recommendedStrength: Double,
        license: String,
        commercialAllowed: Bool
    ) async throws -> LoraAdapterRecord {
        struct Body: Encodable {
            let name: String
            let description: String
            let file_path: String
            let base_model_id: String
            let base_architecture: String
            let base_revision: String
            let trigger_tokens: [String]
            let recommended_strength: Double
            let license: String
            let commercial_allowed: Bool
        }
        return try await request(
            "POST",
            path: "/loras",
            body: Body(
                name: name,
                description: description,
                file_path: filePath,
                base_model_id: baseModelID,
                base_architecture: baseArchitecture,
                base_revision: baseRevision,
                trigger_tokens: triggerTokens,
                recommended_strength: recommendedStrength,
                license: license,
                commercial_allowed: commercialAllowed
            )
        )
    }

    public func updateLora(
        id: String,
        recommendedStrength: Double? = nil,
        triggerTokens: [String]? = nil,
        archived: Bool? = nil,
        characterID: String? = nil,
        projectID: String? = nil
    ) async throws -> LoraAdapterRecord {
        struct Body: Encodable {
            let character_id: String?
            let project_id: String?
            let recommended_strength: Double?
            let trigger_tokens: [String]?
            let archived: Bool?
        }
        return try await request(
            "PATCH",
            path: "/loras/\(id)",
            body: Body(
                character_id: characterID,
                project_id: projectID,
                recommended_strength: recommendedStrength,
                trigger_tokens: triggerTokens,
                archived: archived
            )
        )
    }

    public func deleteLora(_ id: String) async throws {
        try await requestDelete(path: "/loras/\(id)")
    }

    public func listDatasets() async throws -> [DatasetRecord] {
        try await request("GET", path: "/datasets")
    }

    public func createDataset(name: String, triggerToken: String, rightsConfirmed: Bool, commercialAllowed: Bool = false) async throws -> DatasetRecord {
        struct Body: Encodable {
            let name: String
            let trigger_token: String
            let rights_confirmed: Bool
            let commercial_allowed: Bool
        }
        return try await request("POST", path: "/datasets", body: Body(name: name, trigger_token: triggerToken, rights_confirmed: rightsConfirmed, commercial_allowed: commercialAllowed))
    }

    public func deleteDataset(_ id: String) async throws {
        try await requestDelete(path: "/datasets/\(id)")
    }

    public func listDatasetItems(datasetID: String) async throws -> [DatasetItemRecord] {
        try await request("GET", path: "/datasets/\(datasetID)/items")
    }

    public func addDatasetItem(datasetID: String, imagePath: String, caption: String, split: String) async throws -> DatasetItemRecord {
        struct Body: Encodable {
            let image_path: String
            let caption: String
            let split: String
        }
        return try await request("POST", path: "/datasets/\(datasetID)/items", body: Body(image_path: imagePath, caption: caption, split: split))
    }

    public func updateDatasetItem(datasetID: String, itemID: String, caption: String?, split: String?, excluded: Bool?) async throws -> DatasetItemRecord {
        struct Body: Encodable {
            let caption: String?
            let split: String?
            let excluded: Bool?
        }
        return try await request("PATCH", path: "/datasets/\(datasetID)/items/\(itemID)", body: Body(caption: caption, split: split, excluded: excluded))
    }

    public func deleteDatasetItem(datasetID: String, itemID: String) async throws {
        try await requestDelete(path: "/datasets/\(datasetID)/items/\(itemID)")
    }

    public func snapshotDatasetVersion(datasetID: String) async throws -> DatasetVersionRecord {
        struct Body: Encodable {}
        return try await request("POST", path: "/datasets/\(datasetID)/snapshot", body: Body())
    }

    public func listDatasetVersions(datasetID: String) async throws -> [DatasetVersionRecord] {
        try await request("GET", path: "/datasets/\(datasetID)/versions")
    }

    public func captionDatasetItem(datasetID: String, itemID: String) async throws -> CaptionResponse {
        struct Body: Encodable {}
        return try await request("POST", path: "/datasets/\(datasetID)/items/\(itemID)/caption", body: Body())
    }

    public func fetchRawData(path: String) async throws -> Data {
        let req = makeRequest("GET", path: path, requiresAuth: true)
        let (data, response) = try await session.data(for: req)
        try validate(response, data: data)
        return data
    }

    public func getTrainingReadiness() async throws -> TrainingReadinessResponse {
        try await request("GET", path: "/training/readiness")
    }

    // MARK: - Phase 6.5B: Deterministic Video Studio

    public func listVideoProjects() async throws -> [VideoProjectRecord] {
        try await request("GET", path: "/video/projects")
    }

    public func createVideoProject(name: String, aspect: String, quality: String) async throws -> VideoProjectRecord {
        struct Body: Encodable {
            let name: String
            let aspect: String
            let quality: String
        }
        return try await request("POST", path: "/video/projects", body: Body(name: name, aspect: aspect, quality: quality))
    }

    public func updateVideoProject(
        id: String,
        name: String,
        aspect: String,
        quality: String,
        fps: Int,
        scenes: [VideoSceneItem],
        voiceoverAssetID: String?,
        bgmPath: String?,
        subtitles: [VideoSubtitleItem]
    ) async throws -> VideoProjectRecord {
        struct Body: Encodable {
            let name: String
            let aspect: String
            let quality: String
            let fps: Int
            let scenes: [VideoSceneItem]
            let voiceover_asset_id: String?
            let bgm_path: String?
            let subtitles: [VideoSubtitleItem]
        }
        return try await request(
            "PUT",
            path: "/video/projects/\(id)",
            body: Body(
                name: name,
                aspect: aspect,
                quality: quality,
                fps: fps,
                scenes: scenes,
                voiceover_asset_id: voiceoverAssetID,
                bgm_path: bgmPath,
                subtitles: subtitles
            )
        )
    }

    public func deleteVideoProject(_ id: String) async throws {
        try await requestDelete(path: "/video/projects/\(id)")
    }

    public func listVideoRenders() async throws -> [VideoRenderRecord] {
        try await request("GET", path: "/video/renders")
    }

    public func renderVideoProject(_ id: String) async throws -> VideoRenderRecord {
        struct Body: Encodable {}
        return try await request("POST", path: "/video/projects/\(id)/render", body: Body())
    }
}
