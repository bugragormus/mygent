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
    public let capabilities: [String]
    public let freeDiskGB: Double
    public let minFreeDiskGB: Double
    public let memoryFreePct: Int?

    enum CodingKeys: String, CodingKey {
        case version, capabilities
        case workerMode = "worker_mode"
        case agentMode = "agent_mode"
        case runtimeAvailable = "runtime_available"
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
    public let createdAt: String

    enum CodingKeys: String, CodingKey {
        case id, name, appearance, style
        case isSynthetic = "is_synthetic"
        case consentNote = "consent_note"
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

    public init(
        modelID: String,
        prompt: String,
        width: Int,
        height: Int,
        steps: Int,
        seed: Int,
        sourceAssetID: String? = nil
    ) {
        self.modelID = modelID
        self.prompt = prompt
        self.width = width
        self.height = height
        self.steps = steps
        self.seed = seed
        self.sourceAssetID = sourceAssetID
    }

    enum CodingKeys: String, CodingKey {
        case prompt, width, height, steps, seed
        case modelID = "model_id"
        case sourceAssetID = "source_asset_id"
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
