import Foundation

public struct HealthResponse: Codable, Sendable {
    public let status: String
    public let version: String
    public let schemaVersion: Int

    enum CodingKeys: String, CodingKey {
        case status, version
        case schemaVersion = "schema_version"
    }
}

public struct SystemInfo: Codable, Sendable {
    public let version: String
    public let workerMode: String
    public let agentMode: String?
    public let runtimeAvailable: Bool
    public let activeResourceOwner: String?
    public let capabilities: [String]
    public let freeDiskGB: Double
    public let minFreeDiskGB: Double
    public let memoryFreePct: Int?

    enum CodingKeys: String, CodingKey {
        case version, capabilities
        case workerMode = "worker_mode"
        case agentMode = "agent_mode"
        case runtimeAvailable = "runtime_available"
        case activeResourceOwner = "active_resource_owner"
        case freeDiskGB = "free_disk_gb"
        case minFreeDiskGB = "min_free_disk_gb"
        case memoryFreePct = "memory_free_pct"
    }
}

public struct ModelRecord: Codable, Identifiable, Sendable {
    public let id: String
    public let repo: String
    public let revision: String
    public let runtime: String
    public let architecture: String
    public let capabilities: [String]
    public let quantization: String
    public let diskBytes: Int64
    public let measuredPeakMemoryMB: Double?
    public let license: String
    public let commercialStatus: String
    public let validationStatus: String

    public var diskSizeGB: Double {
        Double(diskBytes) / (1024 * 1024 * 1024)
    }

    public var isCommercialExportAllowed: Bool {
        commercialStatus == "allowed"
    }

    enum CodingKeys: String, CodingKey {
        case id, repo, revision, runtime, architecture, capabilities, quantization, license
        case diskBytes = "disk_bytes"
        case measuredPeakMemoryMB = "measured_peak_memory_mb"
        case commercialStatus = "commercial_status"
        case validationStatus = "validation_status"
    }
}

public struct JobRecord: Codable, Identifiable, Sendable {
    public let id: String
    public let kind: String
    public let status: String
    public let attempts: Int
    public let progress: Double?
    public let errorCode: String?
    public let errorMessage: String?
    public let assetID: String?
    public let createdAt: String

    enum CodingKeys: String, CodingKey {
        case id, kind, status, attempts, progress
        case errorCode = "error_code"
        case errorMessage = "error_message"
        case assetID = "asset_id"
        case createdAt = "created_at"
    }
}

public struct GenerateJobEnvelope: Codable, Sendable {
    public let job: JobRecord
    public let created: Bool
}

public struct AssetRecord: Codable, Identifiable, Sendable {
    public let id: String
    public let projectID: String?
    public let characterID: String?
    public let jobID: String?
    public let relativePath: String
    public let sha256: String
    public let byteSize: Int
    public let width: Int
    public let height: Int
    public let prompt: String
    public let seed: Int
    public let modelID: String
    public let modelRevision: String
    public let syntheticLabel: Bool
    public let commercialStatus: String
    public let approved: Bool
    public let createdAt: String

    enum CodingKeys: String, CodingKey {
        case id, sha256, width, height, prompt, seed, approved
        case projectID = "project_id"
        case characterID = "character_id"
        case jobID = "job_id"
        case relativePath = "relative_path"
        case byteSize = "byte_size"
        case modelID = "model_id"
        case modelRevision = "model_revision"
        case syntheticLabel = "synthetic_label"
        case commercialStatus = "commercial_status"
        case createdAt = "created_at"
    }
}

public struct CharacterRecord: Codable, Identifiable, Sendable {
    public let id: String
    public let name: String
    public let isSynthetic: Bool
    public let consentNote: String
    public let appearance: String
    public let style: String
    public let referenceAssetIDs: [String]
    public let createdAt: String

    enum CodingKeys: String, CodingKey {
        case id, name, appearance, style
        case isSynthetic = "is_synthetic"
        case consentNote = "consent_note"
        case referenceAssetIDs = "reference_asset_ids"
        case createdAt = "created_at"
    }
}

public struct ReviewRecord: Codable, Identifiable, Sendable {
    public let id: String
    public let assetID: String
    public let verdict: String
    public let issues: [String]
    public let evidence: [String]
    public let suggestedChanges: [String]
    public let reviewerModel: String

    enum CodingKeys: String, CodingKey {
        case id, verdict, issues, evidence
        case assetID = "asset_id"
        case suggestedChanges = "suggested_changes"
        case reviewerModel = "reviewer_model"
    }
}

public struct WorkflowRunRecord: Codable, Identifiable, Sendable {
    public let id: String
    public let brief: String
    public let status: String
    public let retryCount: Int
    public let maxRetries: Int
    public let createdAt: String

    enum CodingKeys: String, CodingKey {
        case id, brief, status
        case retryCount = "retry_count"
        case maxRetries = "max_retries"
        case createdAt = "created_at"
    }
}

public struct WorkflowRunEnvelope: Codable, Sendable {
    public let workflowRun: WorkflowRunRecord
    public let started: Bool

    enum CodingKeys: String, CodingKey {
        case started
        case workflowRun = "workflow_run"
    }
}

public struct GenerateRequestBody: Codable, Sendable {
    public let modelID: String
    public let prompt: String
    public let width: Int
    public let height: Int
    public let steps: Int
    public let seed: Int
    public let sourceAssetID: String?
    public let characterID: String?
    public let referenceAssetIDs: [String]?

    public init(
        modelID: String,
        prompt: String,
        width: Int,
        height: Int,
        steps: Int,
        seed: Int,
        sourceAssetID: String? = nil,
        characterID: String? = nil,
        referenceAssetIDs: [String]? = nil
    ) {
        self.modelID = modelID
        self.prompt = prompt
        self.width = width
        self.height = height
        self.steps = steps
        self.seed = seed
        self.sourceAssetID = sourceAssetID
        self.characterID = characterID
        self.referenceAssetIDs = referenceAssetIDs
    }

    enum CodingKeys: String, CodingKey {
        case prompt, width, height, steps, seed
        case modelID = "model_id"
        case sourceAssetID = "source_asset_id"
        case characterID = "character_id"
        case referenceAssetIDs = "reference_asset_ids"
    }
}

public struct WorkflowRunRequestBody: Codable, Sendable {
    public let brief: String
    public let modelID: String
    public let shotCount: Int
    public let maxRetries: Int
    public let characterID: String?

    public init(brief: String, modelID: String, shotCount: Int, maxRetries: Int = 2, characterID: String? = nil) {
        self.brief = brief
        self.modelID = modelID
        self.shotCount = shotCount
        self.maxRetries = maxRetries
        self.characterID = characterID
    }

    enum CodingKeys: String, CodingKey {
        case brief
        case modelID = "model_id"
        case shotCount = "shot_count"
        case maxRetries = "max_retries"
        case characterID = "character_id"
    }
}

public struct ModelStatusRecord: Codable, Identifiable, Sendable {
    public let id: String
    public let repo: String
    public let revision: String
    public let runtime: String
    public let architecture: String
    public let capabilities: [String]
    public let quantization: String
    public let diskBytes: Int64
    public let measuredPeakMemoryMB: Double?
    public let license: String
    public let commercialStatus: String
    public let validationStatus: String
    public let locallyCached: Bool
    public let compatibilityStatus: String
    public let adapterID: String?
    public let executable: Bool

    public var diskSizeGB: Double { Double(diskBytes) / (1024 * 1024 * 1024) }

    enum CodingKeys: String, CodingKey {
        case id, repo, revision, runtime, architecture, capabilities, quantization, license, executable
        case diskBytes = "disk_bytes"
        case measuredPeakMemoryMB = "measured_peak_memory_mb"
        case commercialStatus = "commercial_status"
        case validationStatus = "validation_status"
        case locallyCached = "locally_cached"
        case compatibilityStatus = "compatibility_status"
        case adapterID = "adapter_id"
    }
}

public struct HubSearchItem: Codable, Identifiable, Sendable {
    public var id: String { repo }
    public let repo: String
    public let revision: String
    public let runtime: String
    public let architecture: String
    public let quantization: String
    public let license: String
    public let downloads: Int?
    public let likes: Int?
    public let compatibilityStatus: String
    public let adapterID: String?
    public let executable: Bool
    public let runtimeRequirements: String

    enum CodingKeys: String, CodingKey {
        case repo, revision, runtime, architecture, quantization, license, downloads, likes, executable
        case compatibilityStatus = "compatibility_status"
        case adapterID = "adapter_id"
        case runtimeRequirements = "runtime_requirements"
    }
}

public struct HubSearchResponse: Codable, Sendable {
    public let query: String
    public let results: [HubSearchItem]
}

public struct ModelDownloadRecord: Codable, Identifiable, Sendable {
    public let id: String
    public let modelID: String
    public let repo: String
    public let revision: String
    public let status: String
    public let progress: Double
    public let checksum: String?
    public let errorMessage: String?

    enum CodingKeys: String, CodingKey {
        case id, repo, revision, status, progress, checksum
        case modelID = "model_id"
        case errorMessage = "error_message"
    }
}

public struct CharacterVersionRecord: Codable, Identifiable, Sendable {
    public let id: String
    public let version: Int
    public let name: String
    public let appearance: String
    public let style: String
    public let referenceAssetIDs: [String]
    public let changeNote: String
    public let createdAt: String

    enum CodingKeys: String, CodingKey {
        case id, version, name, appearance, style
        case referenceAssetIDs = "reference_asset_ids"
        case changeNote = "change_note"
        case createdAt = "created_at"
    }
}

public struct WorkflowStepRecord: Codable, Identifiable, Sendable {
    public let id: String
    public let agentID: String
    public let capability: String
    public let onSuccess: String
    public let onRetry: String?
    public let onFailure: String
    public let maxRetries: Int

    enum CodingKeys: String, CodingKey {
        case id, capability
        case agentID = "agent_id"
        case onSuccess = "on_success"
        case onRetry = "on_retry"
        case onFailure = "on_failure"
        case maxRetries = "max_retries"
    }
}

public struct WorkflowDefinitionRecord: Codable, Identifiable, Sendable {
    public let id: String
    public let name: String
    public let version: Int
    public let description: String
    public let entryStepID: String
    public let steps: [WorkflowStepRecord]

    enum CodingKeys: String, CodingKey {
        case id, name, version, description, steps
        case entryStepID = "entry_step_id"
    }
}

public struct AgentMemoryRecord: Codable, Identifiable, Sendable {
    public let id: String
    public let key: String
    public let value: String
    public let projectID: String?

    enum CodingKeys: String, CodingKey {
        case id, key, value
        case projectID = "project_id"
    }
}

public struct AgentExecutionRecord: Codable, Identifiable, Sendable {
    public let id: String
    public let status: String
    public let errorMessage: String?
    public let elapsedMS: Int
    public let createdAt: String

    enum CodingKeys: String, CodingKey {
        case id, status
        case errorMessage = "error_message"
        case elapsedMS = "elapsed_ms"
        case createdAt = "created_at"
    }
}

public struct ProjectAssignmentsRecord: Codable, Sendable {
    public let characters: [String]
    public let agents: [String]
}
