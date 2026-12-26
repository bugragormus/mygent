import Foundation

public struct ProductRecord: Codable, Identifiable, Sendable {
    public let id: String
    public let projectID: String?
    public let name: String
    public let description: String
    public let category: String
    public let brandName: String
    public let referenceAssetIDs: [String]
    public let lockedReferenceIDs: [String]
    public let isLocked: Bool
    public let isSynthetic: Bool
    public let commercialStatus: String
    public let createdAt: String
    public let updatedAt: String

    enum CodingKeys: String, CodingKey {
        case id, name, description, category
        case projectID = "project_id"
        case brandName = "brand_name"
        case referenceAssetIDs = "reference_asset_ids"
        case lockedReferenceIDs = "locked_reference_ids"
        case isLocked = "is_locked"
        case isSynthetic = "is_synthetic"
        case commercialStatus = "commercial_status"
        case createdAt = "created_at"
        case updatedAt = "updated_at"
    }
}

public struct CampaignItemRecord: Codable, Identifiable, Sendable {
    public let id: String
    public let campaignID: String
    public let sceneIndex: Int
    public let kind: String
    public let assetID: String?
    public let prompt: String
    public let qaStatus: String
    public let qaSummary: String
    public let approved: Bool
    public let commercialAllowed: Bool

    enum CodingKeys: String, CodingKey {
        case id, kind, prompt, approved
        case campaignID = "campaign_id"
        case sceneIndex = "scene_index"
        case assetID = "asset_id"
        case qaStatus = "qa_status"
        case qaSummary = "qa_summary"
        case commercialAllowed = "commercial_allowed"
    }
}

public struct CampaignStoryboardScene: Codable, Sendable {
    public var sceneIndex: Int?
    public var visualPrompt: String
    public var caption: String?

    public init(sceneIndex: Int? = nil, visualPrompt: String = "", caption: String? = nil) {
        self.sceneIndex = sceneIndex
        self.visualPrompt = visualPrompt
        self.caption = caption
    }

    enum CodingKeys: String, CodingKey {
        case caption
        case sceneIndex = "scene_index"
        case visualPrompt = "visual_prompt"
    }
}

public struct CampaignRecord: Codable, Identifiable, Sendable {
    public let id: String
    public let projectID: String?
    public let templateID: String
    public let name: String
    public let brief: String
    public let language: String
    public let aspect: String
    public let sceneCount: Int
    public let characterID: String?
    public let productID: String?
    public let voiceProfileID: String?
    public let status: String
    public let currentStage: String
    public let storyboard: [CampaignStoryboardScene]?
    public let adCopy: String
    public let narrationScript: String
    public let audioAssetID: String?
    public let videoProjectID: String?
    public let videoRenderID: String?
    public let packagePath: String?
    public let packageSHA256: String?
    public let errorMessage: String?
    public let items: [CampaignItemRecord]

    enum CodingKeys: String, CodingKey {
        case id, name, brief, language, aspect, status, items, storyboard
        case projectID = "project_id"
        case templateID = "template_id"
        case sceneCount = "scene_count"
        case characterID = "character_id"
        case productID = "product_id"
        case voiceProfileID = "voice_profile_id"
        case currentStage = "current_stage"
        case adCopy = "ad_copy"
        case narrationScript = "narration_script"
        case audioAssetID = "audio_asset_id"
        case videoProjectID = "video_project_id"
        case videoRenderID = "video_render_id"
        case packagePath = "package_path"
        case packageSHA256 = "package_sha256"
        case errorMessage = "error_message"
    }
}

public func friendlyAPIError(_ raw: String) -> String {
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
