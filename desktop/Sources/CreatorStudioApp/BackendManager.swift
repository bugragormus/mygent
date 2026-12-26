import Foundation

/// Manages optional automatic start/stop of the local loopback FastAPI backend process.
@MainActor
public final class BackendManager: ObservableObject {
    @Published public private(set) var isRunning: Bool = false
    @Published public private(set) var lastError: String?
    private var process: Process?

    public init() {}

    public func startIfNeeded(repoRoot: String, token: String, agentMode: String = "mlx", port: Int = 8765) {
        guard process == nil else { return }
        lastError = nil
        let mygentHome = ProcessInfo.processInfo.environment["MYGENT_HOME"]
            ?? "\(NSHomeDirectory())/Library/Application Support/MyGent"
        let managedBin = "\(mygentHome)/bin"
        let managedBackend = URL(fileURLWithPath: "\(mygentHome)/backend")
        let managedPython = managedBackend.appendingPathComponent(".venv/bin/python").path
        let logsDir = URL(fileURLWithPath: "\(mygentHome)/logs")
        try? FileManager.default.createDirectory(at: logsDir, withIntermediateDirectories: true)
        let logFile = logsDir.appendingPathComponent("backend.log")
        if !FileManager.default.fileExists(atPath: logFile.path) {
            FileManager.default.createFile(atPath: logFile.path, contents: nil)
        }
        let logHandle = try? FileHandle(forWritingTo: logFile)
        logHandle?.seekToEndOfFile()
        if let marker = "\n=== MyGent backend launch \(Date()) ===\n".data(using: .utf8) {
            logHandle?.write(marker)
        }

        let proc = Process()
        if FileManager.default.isExecutableFile(atPath: managedPython),
           FileManager.default.fileExists(atPath: managedBackend.appendingPathComponent("pyproject.toml").path) {
            proc.executableURL = URL(fileURLWithPath: managedPython)
            proc.currentDirectoryURL = managedBackend
            proc.arguments = ["-m", "studio.api.main"]
        } else {
            let candidates = [
                "\(managedBin)/uv",
                "/opt/homebrew/bin/uv",
                "/usr/local/bin/uv",
                "\(NSHomeDirectory())/.local/bin/uv",
            ]
            guard let uvPath = candidates.first(where: { FileManager.default.isExecutableFile(atPath: $0) }) else {
                lastError = "Managed Python and uv not found."
                return
            }
            guard !repoRoot.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else {
                lastError = "Repository root not configured."
                return
            }
            let backendDir = URL(fileURLWithPath: repoRoot).appendingPathComponent("backend")
            guard FileManager.default.fileExists(atPath: backendDir.appendingPathComponent("pyproject.toml").path) else {
                lastError = "Backend pyproject.toml not found."
                return
            }
            proc.executableURL = URL(fileURLWithPath: uvPath)
            proc.currentDirectoryURL = backendDir
            proc.arguments = ["run", "python", "-m", "studio.api.main"]
        }

        var env = ProcessInfo.processInfo.environment
        let currentPath = env["PATH"] ?? "/usr/bin:/bin:/usr/sbin:/sbin"
        env["MYGENT_HOME"] = mygentHome
        env["PATH"] = "\(managedBin):\(currentPath)"
        env["STUDIO_SESSION_TOKEN"] = token
        env["STUDIO_AGENT_MODE"] = agentMode
        env["STUDIO_PORT"] = String(port)
        proc.environment = env
        if let logHandle {
            proc.standardOutput = logHandle
            proc.standardError = logHandle
        }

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
            self.lastError = error.localizedDescription
            if let data = "Launch error: \(error.localizedDescription)\n".data(using: .utf8) {
                logHandle?.write(data)
            }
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
