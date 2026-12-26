import AppKit
import Foundation
import SwiftUI
import UniformTypeIdentifiers

@MainActor
public final class StudioViewModel: ObservableObject {
    @Published public var serverURL: String = "http://127.0.0.1:8765"
    @Published public var sessionToken: String = ""

    @Published public var isConnected: Bool = false
    @Published public var isLoading: Bool = false
    @Published public var isGenerating: Bool = false
    @Published public var isRunningWorkflow: Bool = false
    @Published public var statusMessage: String = "Offline — configure loopback URL & token in Settings."
    @Published public var errorMessage: String?

    private var pollTask: Task<Void, Never>?
    private var sseTask: Task<Void, Never>?

    @Published public var systemInfo: SystemInfo?
    @Published public var models: [ModelRecord] = []
    @Published public var jobs: [JobRecord] = []
    @Published public var assets: [AssetRecord] = []
    @Published public var characters: [CharacterRecord] = []
    @Published public var workflows: [WorkflowRunRecord] = []
    @Published public var agents: [AgentProfileRecord] = []
    @Published public var projects: [ProjectRecord] = []
    @Published public var modelStatuses: [ModelStatusRecord] = []
    @Published public var hubResults: [HubSearchItem] = []
    @Published public var modelDownloads: [ModelDownloadRecord] = []
    @Published public var workflowDefinitions: [WorkflowDefinitionRecord] = []
    @Published public var graphCatalog: [NodeTypeSpecDTO] = []
    @Published public var graphWorkflows: [GraphWorkflowDTO] = []
    @Published public var graphRuns: [GraphRunDTO] = []
    @Published public var characterVersions: [String: [CharacterVersionRecord]] = [:]
    @Published public var projectAssignments: [String: ProjectAssignmentsRecord] = [:]
    @Published public var projectAssets: [String: [AssetRecord]] = [:]
    @Published public var agentMemory: [String: [AgentMemoryRecord]] = [:]
    @Published public var agentExecutions: [String: [AgentExecutionRecord]] = [:]
    @Published public var selectedProjectID: String?
    @Published public var reviewsByAsset: [String: [ReviewRecord]] = [:]
    @Published public var photoAgentByAsset: [String: PhotoAgentResultDTO] = [:]
    @Published public var thumbnails: [String: NSImage] = [:]
    @Published public var selectedAssetID: String?
    @Published public var previewImage: NSImage?

    // Image Studio inputs
    @Published public var prompt: String = "A ceramic coffee mug on a wooden table, soft natural window light"
    @Published public var selectedModelID: String = "z-image-turbo-q4"
    @Published public var width: Int = 512
    @Published public var height: Int = 512
    @Published public var steps: Int = 9
    @Published public var seed: Int = 42
    @Published public var studioMode: String = "t2i" // "t2i" | "character"
    @Published public var studioCharacterID: String?

    // Production inputs
    @Published public var brief: String = "Minimalist artisan ceramic coffee mug campaign"
    @Published public var shotCount: Int = 3
    @Published public var selectedCharacterID: String?

    public init() {
        if let saved = KeychainStore.loadToken(), !saved.isEmpty {
            self.sessionToken = saved
        }
    }

    public func saveTokenToKeychain() {
        if !sessionToken.isEmpty {
            _ = KeychainStore.saveToken(sessionToken)
        }
    }

    public func refreshAll() async {
        isLoading = true
        errorMessage = nil
        defer { isLoading = false }
        do {
            saveTokenToKeychain()
            let client = try APIClient(baseURLString: serverURL, token: sessionToken)
            let info = try await client.systemInfo()
            async let modelsTask = client.listModels()
            async let jobsTask = client.listJobs()
            async let assetsTask = client.listAssets()
            async let charsTask = client.listCharacters()
            async let workflowsTask = client.listWorkflows()
            async let agentsTask = client.listAgents()
            async let projectsTask = client.listProjects()
            async let statusTask = client.listModelsWithStatus()
            async let downloadsTask = client.listModelDownloads()
            async let wfDefsTask = client.listWorkflowDefinitions()
            async let catTask = client.getGraphCatalog()
            async let graphsTask = client.listGraphs()
            async let graphRunsTask = client.listGraphRuns()

            self.systemInfo = info
            self.models = try await modelsTask
            self.jobs = try await jobsTask
            self.assets = try await assetsTask
            self.characters = try await charsTask
            self.workflows = try await workflowsTask
            self.agents = try await agentsTask
            self.projects = try await projectsTask
            self.modelStatuses = try await statusTask
            self.modelDownloads = try await downloadsTask
            self.workflowDefinitions = try await wfDefsTask
            self.graphCatalog = try await catTask
            self.graphWorkflows = try await graphsTask
            self.graphRuns = try await graphRunsTask
            self.isConnected = true
            self.statusMessage = "Connected (v\(info.version), \(info.workerMode), agents: \(info.agentMode ?? "unknown"))"
            startEventStreamIfNeeded()
        } catch {
            self.isConnected = false
            self.errorMessage = error.localizedDescription
            self.statusMessage = "Disconnected"
        }
    }

    public func generateImage() async {
        guard !isGenerating else { return }
        isGenerating = true
        errorMessage = nil
        statusMessage = AppStrings.t("Submitting generation job…", tr: "Üretim işi gönderiliyor…")
        defer { isGenerating = false }
        do {
            let client = try APIClient(baseURLString: serverURL, token: sessionToken)
            let activeCharID: String? = (studioMode == "character" || studioCharacterID != nil) ? studioCharacterID : nil
            let activeChar = activeCharID.flatMap { id in characters.first(where: { $0.id == id }) }
            let refs: [String]? = {
                guard studioMode == "character", let c = activeChar, !c.referenceAssetIDs.isEmpty else { return nil }
                return Array(c.referenceAssetIDs.prefix(4))
            }()
            let effectiveModelID: String = {
                if refs != nil, let m = models.first(where: { $0.id == selectedModelID }), !m.capabilities.contains("image-edit") {
                    return "flux2-klein-4b-q4"
                }
                return selectedModelID
            }()
            let env = try await client.enqueueGeneration(
                GenerateRequestBody(
                    modelID: effectiveModelID,
                    prompt: prompt,
                    width: width,
                    height: height,
                    steps: steps,
                    seed: seed,
                    characterID: activeCharID,
                    referenceAssetIDs: refs
                )
            )
            // Insert immediately so user sees feedback without waiting for refresh round-trip.
            if !jobs.contains(where: { $0.id == env.job.id }) {
                jobs.insert(env.job, at: 0)
            }
            if let refs, !refs.isEmpty {
                statusMessage = AppStrings.t(
                    "Queued job \(env.job.id.prefix(8)) with \(refs.count) character reference(s) (\(effectiveModelID))…",
                    tr: "İş \(env.job.id.prefix(8)) sıraya alındı · \(refs.count) karakter referansı (\(effectiveModelID))…"
                )
            } else {
                statusMessage = AppStrings.t(
                    "Queued job \(env.job.id.prefix(8))… running in background",
                    tr: "İş \(env.job.id.prefix(8)) sıraya alındı… arka planda çalışıyor"
                )
            }
            startPollingIfNeeded()
        } catch {
            errorMessage = error.localizedDescription
        }
    }

    public func editAsset(_ asset: AssetRecord, editPrompt: String) async {
        guard !isGenerating else { return }
        let trimmed = editPrompt.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else { return }
        isGenerating = true
        errorMessage = nil
        statusMessage = "Submitting edit job (FLUX.2 Klein 4B)…"
        defer { isGenerating = false }
        do {
            let client = try APIClient(baseURLString: serverURL, token: sessionToken)
            let env = try await client.enqueueGeneration(
                GenerateRequestBody(
                    modelID: "flux2-klein-4b-q4",
                    prompt: trimmed,
                    width: asset.width,
                    height: asset.height,
                    steps: 4,
                    seed: asset.seed + 1,
                    sourceAssetID: asset.id
                )
            )
            if !jobs.contains(where: { $0.id == env.job.id }) {
                jobs.insert(env.job, at: 0)
            }
            statusMessage = "Queued edit job \(env.job.id.prefix(8))…"
            startPollingIfNeeded()
        } catch {
            errorMessage = error.localizedDescription
        }
    }

    public func cancelJob(_ jobID: String) async {
        errorMessage = nil
        do {
            let client = try APIClient(baseURLString: serverURL, token: sessionToken)
            _ = try await client.cancelJob(jobID: jobID)
            statusMessage = "Cancelled job \(jobID.prefix(8))"
            await refreshAll()
        } catch {
            errorMessage = error.localizedDescription
        }
    }

    public func deleteJob(_ jobID: String) async {
        errorMessage = nil
        do {
            let client = try APIClient(baseURLString: serverURL, token: sessionToken)
            try await client.deleteJob(jobID: jobID)
            jobs.removeAll { $0.id == jobID }
            statusMessage = "Deleted job \(jobID.prefix(8))"
        } catch {
            errorMessage = error.localizedDescription
        }
    }

    public func deleteAsset(_ assetID: String) async {
        errorMessage = nil
        do {
            let client = try APIClient(baseURLString: serverURL, token: sessionToken)
            try await client.deleteAsset(assetID: assetID)
            assets.removeAll { $0.id == assetID }
            reviewsByAsset.removeValue(forKey: assetID)
            thumbnails.removeValue(forKey: assetID)
            if selectedAssetID == assetID {
                selectedAssetID = nil
            }
            statusMessage = "Deleted asset \(assetID.prefix(8))"
        } catch {
            errorMessage = error.localizedDescription
        }
    }

    public func loadThumbnail(for assetID: String) async {
        if thumbnails[assetID] != nil { return }
        do {
            let client = try APIClient(baseURLString: serverURL, token: sessionToken)
            let data = try await client.fetchAssetBytes(assetID: assetID)
            if let img = NSImage(data: data) {
                thumbnails[assetID] = img
            }
        } catch {
            // Keep placeholder gracefully if fetch fails transiently.
        }
    }

    public func cancelWorkflow(_ runID: String) async {
        errorMessage = nil
        do {
            let client = try APIClient(baseURLString: serverURL, token: sessionToken)
            try await client.cancelWorkflow(runID: runID)
            statusMessage = "Stop requested for workflow \(runID.prefix(8))"
            await refreshAll()
        } catch {
            errorMessage = error.localizedDescription
        }
    }

    public func deleteWorkflow(_ runID: String) async {
        errorMessage = nil
        do {
            let client = try APIClient(baseURLString: serverURL, token: sessionToken)
            try await client.deleteWorkflow(runID: runID)
            workflows.removeAll { $0.id == runID }
            statusMessage = "Deleted workflow \(runID.prefix(8))"
        } catch {
            errorMessage = error.localizedDescription
        }
    }

    private func startPollingIfNeeded() {
        pollTask?.cancel()
        pollTask = Task { [weak self] in
            while !Task.isCancelled {
                try? await Task.sleep(nanoseconds: 2_000_000_000)
                guard let self else { return }
                await self.refreshAll()
                let hasActive = self.jobs.contains { $0.status == "queued" || $0.status == "running" }
                    || self.workflows.contains { $0.status == "running" || $0.status == "planned" }
                if !hasActive && !self.isRunningWorkflow {
                    break
                }
            }
        }
    }

    public func loadPreview(for assetID: String) async {
        errorMessage = nil
        do {
            let client = try APIClient(baseURLString: serverURL, token: sessionToken)
            let data = try await client.fetchAssetBytes(assetID: assetID)
            self.previewImage = NSImage(data: data)
        } catch {
            errorMessage = error.localizedDescription
        }
    }

    public func approveAsset(_ assetID: String, commercialExport: Bool) async {
        errorMessage = nil
        do {
            let client = try APIClient(baseURLString: serverURL, token: sessionToken)
            try await client.approveAsset(assetID: assetID, approved: true, commercialExport: commercialExport)
            statusMessage = commercialExport ? "Approved for commercial export" : "Approved (internal)"
            await refreshAll()
        } catch {
            errorMessage = error.localizedDescription
        }
    }

    public func loadReviews(for assetID: String) async {
        errorMessage = nil
        do {
            let client = try APIClient(baseURLString: serverURL, token: sessionToken)
            let items = try await client.listReviews(assetID: assetID)
            reviewsByAsset[assetID] = items
        } catch {
            errorMessage = error.localizedDescription
        }
    }

    public func exportAsset(_ asset: AssetRecord, mode: String = "internal") async {
        errorMessage = nil
        do {
            let client = try APIClient(baseURLString: serverURL, token: sessionToken)
            let data = try await client.exportAssetBytes(assetID: asset.id, mode: mode)
            let panel = NSSavePanel()
            panel.nameFieldStringValue = "studio_\(asset.id.prefix(8))_\(mode)_seed\(asset.seed).png"
            panel.allowedContentTypes = [.png]
            if panel.runModal() == .OK, let url = panel.url {
                try data.write(to: url, options: .atomic)
                statusMessage = "Exported (\(mode)) PNG to \(url.lastPathComponent)"
            }
        } catch {
            errorMessage = error.localizedDescription
        }
    }

    public func createCharacter(name: String, appearance: String, style: String) async {
        errorMessage = nil
        do {
            let client = try APIClient(baseURLString: serverURL, token: sessionToken)
            _ = try await client.createCharacter(name: name, appearance: appearance, style: style)
            await refreshAll()
        } catch {
            errorMessage = error.localizedDescription
        }
    }

    public func runWorkflow() async {
        guard !isRunningWorkflow else { return }
        isRunningWorkflow = true
        errorMessage = nil
        statusMessage = "Starting workflow…"
        defer { isRunningWorkflow = false }
        do {
            let client = try APIClient(baseURLString: serverURL, token: sessionToken)
            let env = try await client.runWorkflow(
                WorkflowRunRequestBody(
                    brief: brief,
                    modelID: selectedModelID,
                    shotCount: shotCount,
                    characterID: selectedCharacterID
                )
            )
            if !workflows.contains(where: { $0.id == env.workflowRun.id }) {
                workflows.insert(env.workflowRun, at: 0)
            }
            statusMessage = "Workflow \(env.workflowRun.id.prefix(8)) running in background…"
            startPollingIfNeeded()
        } catch {
            errorMessage = error.localizedDescription
        }
    }

    public func createProject(name: String, description: String) async {
        errorMessage = nil
        do {
            let client = try APIClient(baseURLString: serverURL, token: sessionToken)
            let p = try await client.createProject(name: name, description: description)
            projects.insert(p, at: 0)
            selectedProjectID = p.id
            statusMessage = "Created project \(p.name)"
        } catch {
            errorMessage = error.localizedDescription
        }
    }

    public func updateProject(id: String, name: String, description: String) async {
        errorMessage = nil
        do {
            let client = try APIClient(baseURLString: serverURL, token: sessionToken)
            let updated = try await client.updateProject(id: id, name: name, description: description)
            if let i = projects.firstIndex(where: { $0.id == id }) { projects[i] = updated }
            statusMessage = "Saved project \(updated.name)"
        } catch { errorMessage = error.localizedDescription }
    }

    public func deleteProject(_ id: String) async {
        errorMessage = nil
        do {
            let client = try APIClient(baseURLString: serverURL, token: sessionToken)
            try await client.deleteProject(id: id)
            projects.removeAll { $0.id == id }
            if selectedProjectID == id { selectedProjectID = nil }
        } catch { errorMessage = error.localizedDescription }
    }

    public func loadProjectDetails(_ id: String) async {
        do {
            let client = try APIClient(baseURLString: serverURL, token: sessionToken)
            async let a = client.listProjectAssignments(id: id)
            async let ast = client.listProjectAssets(id: id)
            projectAssignments[id] = try await a
            projectAssets[id] = try await ast
        } catch { errorMessage = error.localizedDescription }
    }

    public func assignToProject(projectID: String, kind: String, targetID: String) async {
        do {
            let client = try APIClient(baseURLString: serverURL, token: sessionToken)
            projectAssignments[projectID] = try await client.assignToProject(projectID: projectID, kind: kind, targetID: targetID)
        } catch { errorMessage = error.localizedDescription }
    }

    public func searchHub(query: String) async {
        errorMessage = nil
        do {
            let client = try APIClient(baseURLString: serverURL, token: sessionToken)
            hubResults = try await client.searchHub(query: query)
        } catch { errorMessage = error.localizedDescription }
    }

    public func startModelDownload(_ modelID: String) async {
        errorMessage = nil
        do {
            let client = try APIClient(baseURLString: serverURL, token: sessionToken)
            let dl = try await client.downloadModel(modelID: modelID)
            modelDownloads.insert(dl, at: 0)
            statusMessage = "Download started for \(modelID)"
        } catch { errorMessage = error.localizedDescription }
    }

    public func cancelModelDownload(_ id: String) async {
        do {
            let client = try APIClient(baseURLString: serverURL, token: sessionToken)
            let dl = try await client.cancelModelDownload(id: id)
            if let i = modelDownloads.firstIndex(where: { $0.id == id }) { modelDownloads[i] = dl }
        } catch { errorMessage = error.localizedDescription }
    }

    public func resumeModelDownload(_ id: String) async {
        do {
            let client = try APIClient(baseURLString: serverURL, token: sessionToken)
            let dl = try await client.resumeModelDownload(id: id)
            if let i = modelDownloads.firstIndex(where: { $0.id == id }) { modelDownloads[i] = dl }
        } catch { errorMessage = error.localizedDescription }
    }

    public func deleteWorkflowDefinition(_ id: String) async {
        do {
            let client = try APIClient(baseURLString: serverURL, token: sessionToken)
            try await client.deleteWorkflowDefinition(id: id)
            workflowDefinitions.removeAll { $0.id == id }
        } catch { errorMessage = error.localizedDescription }
    }

    public func saveGraphWorkflow(id: String, name: String, graph: GraphPayloadDTO) async {
        do {
            let client = try APIClient(baseURLString: serverURL, token: sessionToken)
            let updated = try await client.updateGraph(id: id, name: name, graph: graph)
            if let i = graphWorkflows.firstIndex(where: { $0.id == id }) { graphWorkflows[i] = updated }
            statusMessage = "Saved graph draft \(updated.name)"
        } catch { errorMessage = error.localizedDescription }
    }

    public func duplicateGraphWorkflow(_ id: String) async -> GraphWorkflowDTO? {
        do {
            let client = try APIClient(baseURLString: serverURL, token: sessionToken)
            let clone = try await client.duplicateGraph(id: id)
            graphWorkflows.insert(clone, at: 0)
            statusMessage = "Duplicated workflow \(clone.name)"
            return clone
        } catch { errorMessage = error.localizedDescription; return nil }
    }

    public func publishGraphWorkflow(_ id: String) async {
        do {
            let client = try APIClient(baseURLString: serverURL, token: sessionToken)
            let pub = try await client.publishGraph(id: id)
            if let i = graphWorkflows.firstIndex(where: { $0.id == id }) { graphWorkflows[i] = pub }
            statusMessage = "Published immutable v\(pub.version)"
        } catch { errorMessage = error.localizedDescription }
    }

    public func validateGraphWorkflow(_ id: String) async -> GraphValidationDTO? {
        do {
            let client = try APIClient(baseURLString: serverURL, token: sessionToken)
            return try await client.validateGraph(id: id)
        } catch { errorMessage = error.localizedDescription; return nil }
    }

    public func runGraphWorkflow(_ id: String) async -> GraphRunDTO? {
        do {
            let client = try APIClient(baseURLString: serverURL, token: sessionToken)
            let run = try await client.runGraph(id: id)
            graphRuns.insert(run, at: 0)
            statusMessage = "Started graph run \(run.id.prefix(8))"
            return run
        } catch { errorMessage = error.localizedDescription; return nil }
    }

    public func cancelGraphRun(_ id: String) async -> GraphRunDTO? {
        do {
            let client = try APIClient(baseURLString: serverURL, token: sessionToken)
            let run = try await client.cancelGraphRun(id: id)
            if let i = graphRuns.firstIndex(where: { $0.id == id }) { graphRuns[i] = run }
            return run
        } catch { errorMessage = error.localizedDescription; return nil }
    }

    public func updateAgent(id: String, name: String, description: String, systemPrompt: String, modelID: String, maxRetries: Int, executionBudgetS: Int, enabled: Bool) async {
        do {
            let client = try APIClient(baseURLString: serverURL, token: sessionToken)
            let updated = try await client.updateAgent(id: id, name: name, description: description, systemPrompt: systemPrompt, modelID: modelID, maxRetries: maxRetries, executionBudgetS: executionBudgetS, enabled: enabled)
            if let i = agents.firstIndex(where: { $0.id == id }) { agents[i] = updated }
            statusMessage = "Saved agent \(updated.name)"
        } catch { errorMessage = error.localizedDescription }
    }

    public func loadAgentDetails(_ id: String) async {
        do {
            let client = try APIClient(baseURLString: serverURL, token: sessionToken)
            async let mem = client.listAgentMemory(agentID: id)
            async let execs = client.listAgentExecutions(agentID: id)
            agentMemory[id] = try await mem
            agentExecutions[id] = try await execs
        } catch { errorMessage = error.localizedDescription }
    }

    public func addAgentMemory(agentID: String, key: String, value: String) async {
        do {
            let client = try APIClient(baseURLString: serverURL, token: sessionToken)
            let m = try await client.upsertAgentMemory(agentID: agentID, key: key, value: value)
            var list = agentMemory[agentID] ?? []
            list.removeAll { $0.key == m.key }
            list.insert(m, at: 0)
            agentMemory[agentID] = list
        } catch { errorMessage = error.localizedDescription }
    }

    public func loadCharacterVersions(_ id: String) async {
        do {
            let client = try APIClient(baseURLString: serverURL, token: sessionToken)
            characterVersions[id] = try await client.listCharacterVersions(characterID: id)
        } catch { errorMessage = error.localizedDescription }
    }

    public func importLocalAssets(
        urls: [URL],
        projectID: String? = nil,
        characterID: String? = nil,
        attachAsReference: Bool = false
    ) async -> Int {
        guard !urls.isEmpty else { return 0 }
        errorMessage = nil
        var importedCount = 0
        var lastError: String?
        do {
            let client = try APIClient(baseURLString: serverURL, token: sessionToken)
            for url in urls {
                do {
                    let resp = try await client.importLocalAsset(
                        filePath: url.path,
                        projectID: projectID,
                        characterID: characterID,
                        attachAsReference: attachAsReference
                    )
                    assets.removeAll { $0.id == resp.asset.id }
                    assets.insert(resp.asset, at: 0)
                    if resp.media_type == "image" {
                        await loadThumbnail(for: resp.asset.id)
                    }
                    if let updatedChar = resp.character,
                       let idx = characters.firstIndex(where: { $0.id == updatedChar.id }) {
                        characters[idx] = updatedChar
                    }
                    importedCount += 1
                } catch {
                    lastError = "\(url.lastPathComponent): \(error.localizedDescription)"
                }
            }
            if attachAsReference, let characterID {
                await loadCharacterVersions(characterID)
            }
            if let lastError {
                errorMessage = lastError
            }
            if importedCount > 0 {
                statusMessage = AppStrings.t(
                    "Imported \(importedCount) file(s).",
                    tr: "\(importedCount) dosya içe aktarıldı."
                )
            }
        } catch {
            errorMessage = error.localizedDescription
        }
        return importedCount
    }

    public func attachCharacterReference(characterID: String, assetID: String) async {
        do {
            let client = try APIClient(baseURLString: serverURL, token: sessionToken)
            let updated = try await client.addCharacterReference(characterID: characterID, assetID: assetID)
            if let i = characters.firstIndex(where: { $0.id == characterID }) { characters[i] = updated }
            await loadCharacterVersions(characterID)
        } catch { errorMessage = error.localizedDescription }
    }

    public func updateCharacter(id: String, name: String, appearance: String, style: String, note: String = "profile updated") async {
        errorMessage = nil
        do {
            let client = try APIClient(baseURLString: serverURL, token: sessionToken)
            let updated = try await client.updateCharacter(id: id, name: name, appearance: appearance, style: style, note: note)
            if let i = characters.firstIndex(where: { $0.id == id }) { characters[i] = updated }
            await loadCharacterVersions(id)
            statusMessage = "Saved character \(updated.name)"
        } catch { errorMessage = error.localizedDescription }
    }

    public func deleteCharacter(_ id: String) async {
        do {
            let client = try APIClient(baseURLString: serverURL, token: sessionToken)
            try await client.deleteCharacter(id: id)
            characters.removeAll { $0.id == id }
        } catch { errorMessage = error.localizedDescription }
    }

    private func applyTargetedEvent(type: String, data: Data?) {
        guard let data else { return }
        let decoder = JSONDecoder()
        switch type {
        case "job_updated":
            if let job = try? decoder.decode(JobRecord.self, from: data) {
                if let idx = jobs.firstIndex(where: { $0.id == job.id }) {
                    jobs[idx] = job
                } else {
                    jobs.insert(job, at: 0)
                }
            }
        case "asset_created":
            if let asset = try? decoder.decode(AssetRecord.self, from: data) {
                if !assets.contains(where: { $0.id == asset.id }) {
                    assets.insert(asset, at: 0)
                }
            }
        case "asset_deleted":
            if let obj = try? decoder.decode([String: String].self, from: data), let id = obj["id"] {
                assets.removeAll { $0.id == id }
                thumbnails.removeValue(forKey: id)
            }
        case "workflow_updated", "workflow_completed":
            if let wf = try? decoder.decode(WorkflowRunRecord.self, from: data) {
                if let idx = workflows.firstIndex(where: { $0.id == wf.id }) {
                    workflows[idx] = wf
                } else {
                    workflows.insert(wf, at: 0)
                }
            }
        case "graph_run_completed":
            if let run = try? decoder.decode(GraphRunDTO.self, from: data) {
                if let idx = graphRuns.firstIndex(where: { $0.id == run.id }) {
                    graphRuns[idx] = run
                } else {
                    graphRuns.insert(run, at: 0)
                }
            }
        default:
            break
        }
    }

    public struct PhotoAgentResultDTO: Decodable, Sendable {
        public let assetID: String
        public let rawResponse: String
        public let parsedRating: Int?
        public let normalizedLinearTransform: Double?
        public let parsingStatus: String
        public let modelID: String
        public let modelRevision: String
        public let quantization: String
        public let durationMS: Int

        enum CodingKeys: String, CodingKey {
            case assetID = "asset_id"
            case rawResponse = "raw_response"
            case parsedRating = "parsed_rating"
            case normalizedLinearTransform = "normalized_linear_transform"
            case parsingStatus = "parsing_status"
            case modelID = "model_id"
            case modelRevision = "model_revision"
            case quantization
            case durationMS = "duration_ms"
        }
    }

    public func evaluateAesthetic(for assetID: String) async throws -> PhotoAgentResultDTO {
        _ = try APIClient(baseURLString: serverURL, token: sessionToken)
        guard let base = URL(string: serverURL) else {
            throw NSError(domain: "MyGent", code: 400, userInfo: [NSLocalizedDescriptionKey: "Invalid server URL"])
        }
        var req = URLRequest(url: base.appendingPathComponent("assets/\(assetID)/evaluate-aesthetic"))
        req.httpMethod = "POST"
        req.setValue("Bearer \(sessionToken)", forHTTPHeaderField: "Authorization")
        req.timeoutInterval = 240
        let (data, resp) = try await URLSession.shared.data(for: req)
        guard let http = resp as? HTTPURLResponse, (200...299).contains(http.statusCode) else {
            let msg = String(data: data, encoding: .utf8) ?? "PhotoAgent evaluation failed"
            throw NSError(domain: "MyGent", code: (resp as? HTTPURLResponse)?.statusCode ?? 500, userInfo: [NSLocalizedDescriptionKey: msg])
        }
        let decoded = try JSONDecoder().decode(PhotoAgentResultDTO.self, from: data)
        photoAgentByAsset[assetID] = decoded
        return decoded
    }

    public func makeClient() -> APIClient? {
        try? APIClient(baseURLString: serverURL, token: sessionToken)
    }

    public func upscaleAsset(
        assetID: String,
        resolution: Int,
        softness: Double,
        seed: Int,
        quantize: Int,
        lowRAM: Bool
    ) async throws -> AssetRecord {
        _ = try APIClient(baseURLString: serverURL, token: sessionToken)
        guard let base = URL(string: serverURL) else {
            throw NSError(domain: "MyGent", code: 400, userInfo: [NSLocalizedDescriptionKey: "Invalid server URL"])
        }
        var req = URLRequest(url: base.appendingPathComponent("assets/\(assetID)/upscale"))
        req.httpMethod = "POST"
        req.setValue("Bearer \(sessionToken)", forHTTPHeaderField: "Authorization")
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        req.timeoutInterval = 480
        let payload: [String: Any] = [
            "resolution": resolution,
            "softness": softness,
            "seed": seed,
            "quantize": quantize,
            "low_ram": lowRAM,
        ]
        req.httpBody = try JSONSerialization.data(withJSONObject: payload)
        let (data, resp) = try await URLSession.shared.data(for: req)
        guard let http = resp as? HTTPURLResponse, (200...299).contains(http.statusCode) else {
            let msg = String(data: data, encoding: .utf8) ?? "SeedVR2 upscale failed"
            throw NSError(domain: "MyGent", code: (resp as? HTTPURLResponse)?.statusCode ?? 500, userInfo: [NSLocalizedDescriptionKey: msg])
        }
        struct UpscaleEnvelope: Decodable { let asset: AssetRecord }
        let env = try JSONDecoder().decode(UpscaleEnvelope.self, from: data)
        if !assets.contains(where: { $0.id == env.asset.id }) {
            assets.insert(env.asset, at: 0)
        }
        await loadThumbnail(for: env.asset.id)
        return env.asset
    }

    private func startEventStreamIfNeeded() {
        guard sseTask == nil else { return }
        let urlString = serverURL
        let token = sessionToken
        sseTask = Task { [weak self] in
            defer {
                Task { @MainActor in self?.sseTask = nil }
            }
            do {
                let client = try APIClient(baseURLString: urlString, token: token)
                try await client.streamEvents { [weak self] evt, payload in
                    Task { @MainActor in
                        self?.applyTargetedEvent(type: evt, data: payload)
                    }
                }
            } catch {
                // SSE stream closed or unreachable; fallback polling still works when jobs are active.
            }
        }
    }
}
