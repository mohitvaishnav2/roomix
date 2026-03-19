import Foundation

// MARK: - Unified Room Scene Specification
// Matches backend scene/schemas.py exactly.
// All input paths (image, multi-image, chat) produce this structure.
// The VR renderer consumes this and only this.

enum SceneSourceType: String, Codable {
    case image = "image"
    case multiImage = "multi_image"
    case chat = "chat"
    case demo = "demo"
}

struct SceneObject: Identifiable, Codable, Equatable {
    var id: String { objectId }
    let objectId: String
    let category: String
    let label: String
    var assetType: String
    var assetId: String?
    var material: String
    var color: String
    var colorHex: String
    var style: String
    var count: Int
    var position: [Double]
    var rotation: [Double]
    var scale: [Double]
    var zone: String
    var sourceConfidence: Double
    var editable: Bool

    enum CodingKeys: String, CodingKey {
        case objectId = "object_id"
        case category, label
        case assetType = "asset_type"
        case assetId = "asset_id"
        case material, color
        case colorHex = "color_hex"
        case style, count, position, rotation, scale, zone
        case sourceConfidence = "source_confidence"
        case editable
    }
}

struct WallData: Identifiable, Codable, Equatable {
    var id: String { wallId }
    let wallId: String
    var colorHex: String
    var material: String
    var textureHint: String
    var hasWindow: Bool
    var hasDoor: Bool

    enum CodingKeys: String, CodingKey {
        case wallId = "wall_id"
        case colorHex = "color_hex"
        case material
        case textureHint = "texture_hint"
        case hasWindow = "has_window"
        case hasDoor = "has_door"
    }
}

struct FloorData: Codable, Equatable {
    var colorHex: String
    var material: String
    var textureHint: String

    enum CodingKeys: String, CodingKey {
        case colorHex = "color_hex"
        case material
        case textureHint = "texture_hint"
    }
}

struct RoomScene: Codable, Equatable {
    let sceneId: String
    let sourceType: SceneSourceType
    var roomType: String
    var style: String
    var theme: String
    var culture: String
    var dimensionsEstimate: String
    var roomWidth: Double
    var roomDepth: Double
    var roomHeight: Double
    var walls: [WallData]
    var floor: FloorData
    var palette: [String]
    var objects: [SceneObject]
    var notes: String
    var confidence: Double
    var fallbackUsed: Bool
    var generationMethod: String

    enum CodingKeys: String, CodingKey {
        case sceneId = "scene_id"
        case sourceType = "source_type"
        case roomType = "room_type"
        case style, theme, culture
        case dimensionsEstimate = "dimensions_estimate"
        case roomWidth = "room_width"
        case roomDepth = "room_depth"
        case roomHeight = "room_height"
        case walls, floor, palette, objects, notes, confidence
        case fallbackUsed = "fallback_used"
        case generationMethod = "generation_method"
    }
}
