import Foundation

public enum APIError: LocalizedError, Sendable {
    case invalidLoopbackURL
    case httpStatus(Int, String)
    case decodingFailed(String)

    public var errorDescription: String? {
        switch self {
        case .invalidLoopbackURL:
            return "API URL must point to loopback (127.0.0.1 or localhost)."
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

    public func health() async throws -> HealthResponse {
        try await request("GET", path: "/health", requiresAuth: false)
    }

    public func systemInfo() async throws -> SystemInfo {
        try await request("GET", path: "/system")
    }

    public func listModels() async throws -> [ModelRecord] {
        try await request("GET", path: "/models")
    }

    public func listJobs() async throws -> [JobRecord] {
        try await request("GET", path: "/jobs")
    }

    public func listAssets() async throws -> [AssetRecord] {
        try await request("GET", path: "/assets")
    }

    public func listCharacters() async throws -> [CharacterRecord] {
        try await request("GET", path: "/characters")
    }

    public func listWorkflows() async throws -> [WorkflowRunRecord] {
        try await request("GET", path: "/workflows")
    }

    public func listAgents() async throws -> [AgentProfileRecord] {
        try await request("GET", path: "/agents")
    }

    public func listProjects() async throws -> [ProjectRecord] {
        try await request("GET", path: "/projects")
    }

    public func createProject(name: String, description: String) async throws -> ProjectRecord {
        struct Payload: Codable { let name: String; let description: String }
        return try await request("POST", path: "/projects", body: Payload(name: name, description: description))
    }

    public func listReviews(assetID: String) async throws -> [ReviewRecord] {
        try await request("GET", path: "/assets/\(assetID)/reviews")
    }

    public func fetchAssetBytes(assetID: String) async throws -> Data {
        var req = URLRequest(url: baseURL.appendingPathComponent("/assets/\(assetID)/file"))
        req.httpMethod = "GET"
        if !token.isEmpty {
            req.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization")
        }
        let (data, response) = try await session.data(for: req)
        try validate(response, data: data)
        return data
    }

    public func exportAssetBytes(assetID: String, mode: String) async throws -> Data {
        var comps = URLComponents(url: baseURL.appendingPathComponent("/assets/\(assetID)/export"), resolvingAgainstBaseURL: false)!
        comps.queryItems = [URLQueryItem(name: "mode", value: mode)]
        guard let url = comps.url else {
            throw APIError.invalidLoopbackURL
        }
        var req = URLRequest(url: url)
        req.httpMethod = "GET"
        if !token.isEmpty {
            req.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization")
        }
        let (data, response) = try await session.data(for: req)
        try validate(response, data: data)
        return data
    }

    public func enqueueGeneration(_ body: GenerateRequestBody) async throws -> GenerateJobEnvelope {
        try await request("POST", path: "/jobs/generate", body: body)
    }

    public func cancelJob(jobID: String) async throws -> JobRecord {
        try await request("POST", path: "/jobs/\(jobID)/cancel")
    }

    public func deleteJob(jobID: String) async throws {
        try await requestDelete(path: "/jobs/\(jobID)")
    }

    public func deleteAsset(assetID: String) async throws {
        try await requestDelete(path: "/assets/\(assetID)")
    }

    public func cancelWorkflow(runID: String) async throws {
        let _: EmptyResponse = try await requestIgnoreBody("POST", path: "/workflows/\(runID)/cancel", body: EmptyResponse())
    }

    public func deleteWorkflow(runID: String) async throws {
        try await requestDelete(path: "/workflows/\(runID)")
    }

    private func requestDelete(path: String) async throws {
        let req = makeRequest("DELETE", path: path, requiresAuth: true)
        let (data, response) = try await session.data(for: req)
        try validate(response, data: data)
    }

    public func createCharacter(name: String, appearance: String, style: String) async throws -> CharacterRecord {
        struct Payload: Codable {
            let name: String
            let appearance: String
            let style: String
        }
        return try await request("POST", path: "/characters", body: Payload(name: name, appearance: appearance, style: style))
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

    public func runWorkflow(_ body: WorkflowRunRequestBody) async throws -> WorkflowRunEnvelope {
        try await request("POST", path: "/workflows/run", body: body)
    }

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

    private struct EmptyResponse: Codable {}

    private func request<T: Decodable>(
        _ method: String,
        path: String,
        requiresAuth: Bool = true
    ) async throws -> T {
        let req = makeRequest(method, path: path, requiresAuth: requiresAuth)
        let (data, response) = try await session.data(for: req)
        try validate(response, data: data)
        do {
            return try JSONDecoder().decode(T.self, from: data)
        } catch {
            throw APIError.decodingFailed(error.localizedDescription)
        }
    }

    private func request<T: Decodable, B: Encodable>(
        _ method: String,
        path: String,
        body: B,
        requiresAuth: Bool = true
    ) async throws -> T {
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

    private func requestIgnoreBody<B: Encodable>(
        _ method: String,
        path: String,
        body: B
    ) async throws -> EmptyResponse {
        var req = makeRequest(method, path: path, requiresAuth: true)
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        req.httpBody = try JSONEncoder().encode(body)
        let (data, response) = try await session.data(for: req)
        try validate(response, data: data)
        return EmptyResponse()
    }

    private func makeRequest(_ method: String, path: String, requiresAuth: Bool) -> URLRequest {
        var req = URLRequest(url: baseURL.appendingPathComponent(path))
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
}
