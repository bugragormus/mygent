import Foundation

public struct GraphPositionDTO: Codable, Sendable, Equatable {
    public var x: Double
    public var y: Double
    public init(x: Double = 0, y: Double = 0) { self.x = x; self.y = y }
}

public struct GraphPortSpecDTO: Codable, Sendable, Equatable, Identifiable {
    public var id: String { name }
    public let name: String
    public let portType: String
    public let required: Bool
    enum CodingKeys: String, CodingKey {
        case name, required
        case portType = "port_type"
    }
}

public struct NodeTypeSpecDTO: Codable, Sendable, Identifiable {
    public var id: String { type }
    public let type: String
    public let label: String
    public let category: String
    public let description: String
    public let inputs: [GraphPortSpecDTO]
    public let outputs: [GraphPortSpecDTO]
    public let supported: Bool
    public let requiresHeavySlot: Bool
    enum CodingKeys: String, CodingKey {
        case type, label, category, description, inputs, outputs, supported
        case requiresHeavySlot = "requires_heavy_slot"
    }
}

public struct GraphCatalogResponse: Codable, Sendable {
    public let nodes: [NodeTypeSpecDTO]
}

public struct GraphNodeDTO: Codable, Sendable, Identifiable, Equatable {
    public let id: String
    public let type: String
    public var label: String
    public var position: GraphPositionDTO
    public var params: [String: String]

    public init(id: String, type: String, label: String, position: GraphPositionDTO, params: [String: String] = [:]) {
        self.id = id; self.type = type; self.label = label; self.position = position; self.params = params
    }

    enum CodingKeys: String, CodingKey { case id, type, label, position, params }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        id = try c.decode(String.self, forKey: .id)
        type = try c.decode(String.self, forKey: .type)
        label = try c.decode(String.self, forKey: .label)
        position = (try? c.decode(GraphPositionDTO.self, forKey: .position)) ?? GraphPositionDTO()
        // Decode mixed JSON params safely as displayable strings for native inspector editing.
        if let raw = try? c.decode([String: JSONAny].self, forKey: .params) {
            params = raw.mapValues { $0.stringValue }
        } else {
            params = [:]
        }
    }
}

private enum JSONAny: Codable {
    case string(String), int(Int), double(Double), bool(Bool), other
    init(from decoder: Decoder) throws {
        let c = try decoder.singleValueContainer()
        if let s = try? c.decode(String.self) { self = .string(s) }
        else if let b = try? c.decode(Bool.self) { self = .bool(b) }
        else if let i = try? c.decode(Int.self) { self = .int(i) }
        else if let d = try? c.decode(Double.self) { self = .double(d) }
        else { self = .other }
    }
    func encode(to encoder: Encoder) throws {
        var c = encoder.singleValueContainer()
        switch self {
        case .string(let s): try c.encode(s)
        case .int(let i): try c.encode(i)
        case .double(let d): try c.encode(d)
        case .bool(let b): try c.encode(b)
        case .other: try c.encode("")
        }
    }
    var stringValue: String {
        switch self {
        case .string(let s): return s
        case .int(let i): return String(i)
        case .double(let d): return String(d)
        case .bool(let b): return String(b)
        case .other: return ""
        }
    }
}

public struct GraphEdgeDTO: Codable, Sendable, Identifiable, Equatable {
    public let id: String
    public let sourceNodeID: String
    public let sourcePort: String
    public let targetNodeID: String
    public let targetPort: String

    public init(id: String, sourceNodeID: String, sourcePort: String, targetNodeID: String, targetPort: String) {
        self.id = id; self.sourceNodeID = sourceNodeID; self.sourcePort = sourcePort; self.targetNodeID = targetNodeID; self.targetPort = targetPort
    }
    enum CodingKeys: String, CodingKey {
        case id
        case sourceNodeID = "source_node_id"
        case sourcePort = "source_port"
        case targetNodeID = "target_node_id"
        case targetPort = "target_port"
    }
}

public struct GraphPayloadDTO: Codable, Sendable, Equatable {
    public var nodes: [GraphNodeDTO]
    public var edges: [GraphEdgeDTO]
    public init(nodes: [GraphNodeDTO] = [], edges: [GraphEdgeDTO] = []) { self.nodes = nodes; self.edges = edges }
}

public struct GraphWorkflowDTO: Codable, Sendable, Identifiable {
    public let id: String
    public let projectID: String?
    public var name: String
    public var description: String
    public let version: Int
    public let status: String
    public let isTemplate: Bool
    public var graph: GraphPayloadDTO
    enum CodingKeys: String, CodingKey {
        case id, name, description, version, status, graph
        case projectID = "project_id"
        case isTemplate = "is_template"
    }
}

public struct GraphNodeStateDTO: Codable, Sendable {
    public let nodeID: String
    public let status: String
    public let elapsedMS: Int
    public let summary: String?
    public let assetID: String?
    public let error: String?
    enum CodingKeys: String, CodingKey {
        case status, summary, error
        case nodeID = "node_id"
        case elapsedMS = "elapsed_ms"
        case assetID = "asset_id"
    }
}

public struct GraphRunDTO: Codable, Sendable, Identifiable {
    public let id: String
    public let graphID: String
    public let graphVersion: Int
    public let status: String
    public let nodeStates: [String: GraphNodeStateDTO]
    public let errorMessage: String?
    enum CodingKeys: String, CodingKey {
        case id, status
        case graphID = "graph_id"
        case graphVersion = "graph_version"
        case nodeStates = "node_states"
        case errorMessage = "error_message"
    }
}

public struct GraphValidationDTO: Codable, Sendable {
    public let valid: Bool
    public let errors: [String]
    public let executionOrder: [String]
    enum CodingKeys: String, CodingKey {
        case valid, errors
        case executionOrder = "execution_order"
    }
}
