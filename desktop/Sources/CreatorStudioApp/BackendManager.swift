import Foundation

/// Manages optional automatic start/stop of the local loopback FastAPI backend process.
@MainActor
public final class BackendManager: ObservableObject {
    @Published public private(set) var isRunning: Bool = false
    private var process: Process?

    public init() {}

    public func startIfNeeded(repoRoot: String, token: String, agentMode: String = "mlx", port: Int = 8765) {
        guard process == nil else { return }
        let candidates = [
            "/opt/homebrew/bin/uv",
            "/usr/local/bin/uv",
            "\(NSHomeDirectory())/.local/bin/uv",
        ]
        guard let uvPath = candidates.first(where: { FileManager.default.isExecutableFile(atPath: $0) }) else {
            return
        }
        guard !repoRoot.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else { return }
        let backendDir = URL(fileURLWithPath: repoRoot).appendingPathComponent("backend")
        guard FileManager.default.fileExists(atPath: backendDir.appendingPathComponent("pyproject.toml").path) else { return }

        let proc = Process()
        proc.executableURL = URL(fileURLWithPath: uvPath)
        proc.currentDirectoryURL = backendDir
        proc.arguments = ["run", "python", "-m", "studio.api.main"]

        var env = ProcessInfo.processInfo.environment
        env["STUDIO_SESSION_TOKEN"] = token
        env["STUDIO_AGENT_MODE"] = agentMode
        env["STUDIO_PORT"] = String(port)
        proc.environment = env

        proc.terminationHandler = { [weak self] _ in
            Task { @MainActor in
                self?.process = nil
                self?.isRunning = false
            }
        }
        do {
            try proc.run()
            self.process = proc
            self.isRunning = true
        } catch {
            self.process = nil
            self.isRunning = false
        }
    }

    public func stop() {
        if let proc = process, proc.isRunning {
            proc.terminate()
        }
        process = nil
        isRunning = false
    }
}
