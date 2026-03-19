import Foundation
import RealityKit

// MARK: - Furniture Asset Manifest Entry
/// Describes a 3D furniture asset: where to find it, how to scale it, and fallback strategy.
struct FurnitureAssetEntry: Codable, Identifiable {
    let id: String                   // e.g. "sofa_scandinavian_minimal"
    let category: String             // "sofa", "chair", "table", etc.
    let cultureFit: [String]         // ["scandinavian", "western_modern"]
    let themeFit: [String]           // ["minimal", "classic"]
    let usdzFilename: String?        // "scandinavian_sofa.usdz" or nil
    let fallbackProcedural: String   // procedural model name e.g. "sofa"
    let scale: Float                 // overall scale multiplier (1.0 = default)
    let yOffset: Float               // additional Y offset from floor
    let defaultRotationY: Float      // initial Y rotation in radians

    var hasRealModel: Bool { usdzFilename != nil }
}

// MARK: - Asset Manifest
/// Central registry of all available furniture 3D assets.
/// Loads from a JSON manifest file, with a hardcoded fallback for initial development.
final class AssetManifest {
    static let shared = AssetManifest()

    private(set) var entries: [FurnitureAssetEntry] = []
    private var byCategory: [String: [FurnitureAssetEntry]] = [:]
    private var byId: [String: FurnitureAssetEntry] = [:]

    private init() {
        loadManifest()
    }

    /// Find the best asset for a given furniture name, optionally filtered by culture/theme.
    func bestAsset(
        for furnitureName: String,
        culture: String? = nil,
        theme: String? = nil
    ) -> FurnitureAssetEntry {
        let category = normalizeCategory(furnitureName)
        let candidates = byCategory[category] ?? []

        if candidates.isEmpty {
            return defaultEntry(category: category)
        }

        // Score each candidate by culture+theme fit
        var bestScore = -1
        var bestEntry = candidates[0]

        for entry in candidates {
            var score = 0
            if let culture = culture?.lowercased(),
               entry.cultureFit.contains(culture) {
                score += 2
            }
            if let theme = theme?.lowercased(),
               entry.themeFit.contains(theme) {
                score += 1
            }
            if entry.hasRealModel { score += 1 }
            if score > bestScore {
                bestScore = score
                bestEntry = entry
            }
        }

        return bestEntry
    }

    /// All entries for a given category.
    func assets(for category: String) -> [FurnitureAssetEntry] {
        byCategory[normalizeCategory(category)] ?? []
    }

    // MARK: - Loading

    private func loadManifest() {
        // Try loading from bundled JSON first
        if let url = Bundle.main.url(forResource: "furniture_manifest", withExtension: "json"),
           let data = try? Data(contentsOf: url),
           let loaded = try? JSONDecoder().decode([FurnitureAssetEntry].self, from: data) {
            entries = loaded
        } else {
            // Use built-in default manifest
            entries = Self.builtInManifest
        }

        // Build indices
        for entry in entries {
            byId[entry.id] = entry
            byCategory[entry.category, default: []].append(entry)
        }
    }

    private func normalizeCategory(_ name: String) -> String {
        let lower = name.lowercased()
        if lower.contains("sofa") || lower.contains("couch") { return "sofa" }
        if lower.contains("chair") || lower.contains("seat") || lower.contains("stool") { return "chair" }
        if lower.contains("coffee table") { return "coffeetable" }
        if lower.contains("dining table") { return "table" }
        if lower.contains("table") || lower.contains("desk") { return "table" }
        if lower.contains("lamp") || lower.contains("light") || lower.contains("chandelier") { return "lamp" }
        if lower.contains("bed") { return "bed" }
        if lower.contains("shelf") || lower.contains("bookcase") || lower.contains("bookshelf") { return "shelf" }
        if lower.contains("cabinet") || lower.contains("wardrobe") || lower.contains("cupboard") { return "cabinet" }
        if lower.contains("plant") || lower.contains("vase") { return "plant" }
        if lower.contains("rug") || lower.contains("carpet") { return "rug" }
        if lower.contains("mirror") { return "mirror" }
        if lower.contains("curtain") || lower.contains("drape") { return "curtain" }
        return "generic"
    }

    private func defaultEntry(category: String) -> FurnitureAssetEntry {
        FurnitureAssetEntry(
            id: "fallback_\(category)",
            category: category,
            cultureFit: [],
            themeFit: [],
            usdzFilename: nil,
            fallbackProcedural: category == "generic" ? "generic" : category,
            scale: 1.0,
            yOffset: 0,
            defaultRotationY: 0
        )
    }

    // MARK: - Built-in Manifest (development defaults)

    static let builtInManifest: [FurnitureAssetEntry] = [
        // Sofas
        FurnitureAssetEntry(id: "sofa_universal", category: "sofa", cultureFit: ["scandinavian", "western_modern", "japanese"], themeFit: ["minimal", "classic", "gen_z"], usdzFilename: nil, fallbackProcedural: "sofa", scale: 1.0, yOffset: 0, defaultRotationY: 0),
        FurnitureAssetEntry(id: "sofa_royal", category: "sofa", cultureFit: ["arabic", "indian_traditional", "mediterranean"], themeFit: ["royal", "classic"], usdzFilename: nil, fallbackProcedural: "sofa", scale: 1.1, yOffset: 0, defaultRotationY: 0),

        // Chairs
        FurnitureAssetEntry(id: "chair_universal", category: "chair", cultureFit: ["scandinavian", "western_modern", "japanese"], themeFit: ["minimal", "classic", "gen_z"], usdzFilename: nil, fallbackProcedural: "chair", scale: 1.0, yOffset: 0, defaultRotationY: 0),

        // Tables
        FurnitureAssetEntry(id: "table_dining", category: "table", cultureFit: ["scandinavian", "western_modern", "mediterranean"], themeFit: ["minimal", "classic"], usdzFilename: nil, fallbackProcedural: "table", scale: 1.0, yOffset: 0, defaultRotationY: 0),
        FurnitureAssetEntry(id: "coffeetable_modern", category: "coffeetable", cultureFit: ["scandinavian", "japanese", "western_modern"], themeFit: ["minimal", "gen_z"], usdzFilename: nil, fallbackProcedural: "coffeetable", scale: 1.0, yOffset: 0, defaultRotationY: 0),

        // Lamps
        FurnitureAssetEntry(id: "lamp_floor", category: "lamp", cultureFit: ["scandinavian", "western_modern", "japanese"], themeFit: ["minimal", "classic", "gen_z"], usdzFilename: nil, fallbackProcedural: "lamp", scale: 1.0, yOffset: 0, defaultRotationY: 0),
        FurnitureAssetEntry(id: "lamp_royal", category: "lamp", cultureFit: ["arabic", "indian_traditional"], themeFit: ["royal"], usdzFilename: nil, fallbackProcedural: "lamp", scale: 1.2, yOffset: 0, defaultRotationY: 0),

        // Beds
        FurnitureAssetEntry(id: "bed_universal", category: "bed", cultureFit: ["scandinavian", "western_modern", "japanese", "indian_traditional", "arabic", "mediterranean", "african"], themeFit: ["minimal", "classic", "royal", "gen_z"], usdzFilename: nil, fallbackProcedural: "bed", scale: 1.0, yOffset: 0, defaultRotationY: 0),

        // Shelves
        FurnitureAssetEntry(id: "shelf_universal", category: "shelf", cultureFit: ["scandinavian", "western_modern", "japanese"], themeFit: ["minimal", "classic"], usdzFilename: nil, fallbackProcedural: "shelf", scale: 1.0, yOffset: 0, defaultRotationY: 0),

        // Cabinets
        FurnitureAssetEntry(id: "cabinet_universal", category: "cabinet", cultureFit: ["scandinavian", "western_modern", "indian_traditional", "arabic"], themeFit: ["classic", "royal"], usdzFilename: nil, fallbackProcedural: "cabinet", scale: 1.0, yOffset: 0, defaultRotationY: 0),

        // Plants
        FurnitureAssetEntry(id: "plant_pot", category: "plant", cultureFit: ["scandinavian", "japanese", "mediterranean", "western_modern", "african"], themeFit: ["minimal", "classic", "gen_z"], usdzFilename: nil, fallbackProcedural: "plant", scale: 1.0, yOffset: 0, defaultRotationY: 0),

        // Rugs
        FurnitureAssetEntry(id: "rug_universal", category: "rug", cultureFit: ["arabic", "indian_traditional", "scandinavian", "mediterranean", "african"], themeFit: ["classic", "royal"], usdzFilename: nil, fallbackProcedural: "rug", scale: 1.0, yOffset: 0, defaultRotationY: 0),
    ]
}

// MARK: - Asset Loader
/// Handles loading USDZ models with caching and fallback to procedural generation.
final class AssetLoader {
    static let shared = AssetLoader()

    private var cache: [String: ModelEntity] = [:]
    private let assetsDirectory: URL? = Bundle.main.resourceURL?.appendingPathComponent("FurnitureModels")

    private init() {}

    /// Load or build a ModelEntity for a manifest entry, with caching.
    @MainActor
    func loadEntity(for entry: FurnitureAssetEntry) -> ModelEntity {
        if let cached = cache[entry.id] {
            return cached.clone(recursive: true)
        }

        var entity: ModelEntity

        // Try loading USDZ from bundle
        if let filename = entry.usdzFilename,
           let dir = assetsDirectory {
            let url = dir.appendingPathComponent(filename)
            if let loaded = try? ModelEntity.loadModel(contentsOf: url) {
                entity = loaded
            } else {
                // Fallback to procedural
                entity = ARService.shared.buildFurnitureEntity(
                    for: FurnitureItem(id: UUID(), name: entry.category, icon: "cube.fill", modelName: entry.fallbackProcedural)
                )
            }
        } else {
            // No USDZ specified — use procedural
            entity = ARService.shared.buildFurnitureEntity(
                for: FurnitureItem(id: UUID(), name: entry.category, icon: "cube.fill", modelName: entry.fallbackProcedural)
            )
        }

        // Apply manifest scale and rotation
        entity.scale *= SIMD3<Float>(repeating: entry.scale)
        entity.position.y += entry.yOffset
        if entry.defaultRotationY != 0 {
            entity.transform.rotation = simd_quatf(angle: entry.defaultRotationY, axis: SIMD3(0, 1, 0))
        }

        entity.generateCollisionShapes(recursive: true)
        cache[entry.id] = entity
        return entity.clone(recursive: true)
    }

    /// Clear the entity cache (e.g., on memory warning).
    func clearCache() {
        cache.removeAll()
    }
}
