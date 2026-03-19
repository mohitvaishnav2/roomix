import Foundation

// MARK: - Room Analysis (from backend)
struct RoomAnalysis: Codable, Equatable {
    let dimensions: String
    let currentStyle: String
    let furniture: [String]
    let lighting: String
    let composition: String

    static let placeholder = RoomAnalysis(
        dimensions: "Approximately 4m × 5m",
        currentStyle: "Modern casual",
        furniture: ["Sofa", "Coffee table", "Floor lamp", "Bookshelf"],
        lighting: "Natural light from two windows, overhead ceiling light",
        composition: "Open layout with seating area and reading corner"
    )
}

// MARK: - Full Recommendations (from backend)
struct AIRecommendations: Codable, Equatable {
    let furniture: [FurnitureRecommendation]
    let colors: [ColorRecommendation]
    let lighting: [LightingSuggestion]
    let layout: [LayoutTip]
}

struct FurnitureRecommendation: Identifiable, Codable, Equatable {
    var id: String { name }
    let name: String
    let description: String
    let reason: String
}

struct ColorRecommendation: Identifiable, Codable, Equatable {
    var id: String { name }
    let name: String
    let hex: String
    let usage: String
}

struct LightingSuggestion: Identifiable, Codable, Equatable {
    var id: String { name }
    let name: String
    let description: String
}

struct LayoutTip: Identifiable, Codable, Equatable {
    var id: String { title }
    let title: String
    let description: String
}

// MARK: - API Request / Response DTOs

struct AnalyzeRoomRequest: Encodable {
    let image_base64: String
}

struct AnalyzeRoomResponse: Decodable {
    let analysis: RoomAnalysis
}

struct RecommendationsRequest: Encodable {
    let analysis: RoomAnalysis
    let culture: String
    let theme: String
}

struct RecommendationsResponse: Decodable {
    let recommendations: AIRecommendations
}

struct ChatRequest: Encodable {
    let message: String
    let history: [ChatMessageDTO]
    // Agent context fields (optional — backend uses defaults if missing)
    var session_id: String?
    var user_id: String?
    var current_culture: String?
    var current_theme: String?
}

struct ChatMessageDTO: Codable {
    let role: String
    let content: String
}

struct ChatResponse: Decodable {
    let response: String
    // Agent metadata (optional — old backends omit these)
    var intent_detected: String?
    var tools_used: [String]?
    var has_room_context: Bool?
    var has_recommendations: Bool?
    var generated_scene: RoomScene?
}

// MARK: - Scene Generation Requests

struct GenerateSceneRequest: Encodable {
    let analysis: RoomAnalysis
    var culture: String = ""
    var theme: String = ""
    var recommendations: [String: AnyCodable]? = nil
}

struct GenerateSceneMultiRequest: Encodable {
    let analyses: [RoomAnalysis]
    var wall_labels: [String] = ["front", "left", "right", "back"]
    var culture: String = ""
    var theme: String = ""
}

struct GenerateSceneChatRequest: Encodable {
    let description: String
    var culture: String = ""
    var theme: String = ""
}

/// Type-erased Codable wrapper for mixed JSON values.
struct AnyCodable: Encodable {
    let value: Any
    
    func encode(to encoder: Encoder) throws {
        var container = encoder.singleValueContainer()
        if let v = value as? String { try container.encode(v) }
        else if let v = value as? Int { try container.encode(v) }
        else if let v = value as? Double { try container.encode(v) }
        else if let v = value as? Bool { try container.encode(v) }
        else if let v = value as? [String: Any] {
            let wrapped = v.mapValues { AnyCodable(value: $0) }
            try container.encode(wrapped)
        } else if let v = value as? [Any] {
            let wrapped = v.map { AnyCodable(value: $0) }
            try container.encode(wrapped)
        } else {
            try container.encodeNil()
        }
    }
}

// MARK: - Furniture 3D Generation

struct Furniture3DGenerateRequest: Encodable {
    let prompt: String
    var furniture_name: String = ""
    var furniture_type: String = ""
    var style: String = ""
    var material: String = ""
    var color: String = ""
    var dimensions: [String: Double]?
    var reference_image_base64: String?
    var desired_output_format: String = "glb"
    var user_id: String?
}

struct Furniture3DArtifact: Decodable {
    let format: String
    let file_path: String
    let size_bytes: Int
}

struct Furniture3DMaterialInfo: Decodable {
    let part: String
    let type: String
    let color: String
    let color_hex: String
}

struct Furniture3DSpec: Decodable {
    let category: String
    let subcategory: String
    let style: String
    let dimensions_cm: [String: Double]
    let materials: [Furniture3DMaterialInfo]
    let leg_style: String
    let arm_style: String
    let back_style: String
    let cushion_count: Int
}

struct Furniture3DResponse: Decodable {
    let request_id: String
    let status: String
    let confidence: Double
    let fallback_used: Bool
    let generation_notes: String
    let processing_time_ms: Int
    let artifacts: [Furniture3DArtifact]
    let thumbnail_path: String?
    let normalized_spec: Furniture3DSpec?
    let download_urls: [String: String]
}
