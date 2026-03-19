import ARKit
import RealityKit

// MARK: - AR Service
@MainActor
final class ARService {
    static let shared = ARService()

    private init() {}

    /// Returns a world-tracking configuration with horizontal + vertical plane detection.
    func defaultConfiguration() -> ARWorldTrackingConfiguration {
        let config = ARWorldTrackingConfiguration()
        config.planeDetection = [.horizontal, .vertical]
        config.environmentTexturing = .automatic
        if ARWorldTrackingConfiguration.supportsSceneReconstruction(.mesh) {
            config.sceneReconstruction = .mesh
        }
        return config
    }

    /// Map a recommendation name to the best matching procedural model name.
    func bestModelName(for recommendationName: String) -> String {
        let lower = recommendationName.lowercased()
        if lower.contains("sofa") || lower.contains("couch") { return "sofa" }
        if lower.contains("chair") || lower.contains("seat") || lower.contains("stool") { return "chair" }
        if lower.contains("coffee table") { return "coffeetable" }
        if lower.contains("table") || lower.contains("desk") { return "table" }
        if lower.contains("lamp") || lower.contains("light") || lower.contains("chandelier") { return "lamp" }
        if lower.contains("bed") { return "bed" }
        if lower.contains("shelf") || lower.contains("bookcase") || lower.contains("bookshelf") { return "shelf" }
        if lower.contains("cabinet") || lower.contains("wardrobe") || lower.contains("cupboard") { return "cabinet" }
        if lower.contains("plant") || lower.contains("vase") { return "plant" }
        if lower.contains("rug") || lower.contains("carpet") { return "rug" }
        return "generic"
    }

    /// Builds a recognizable 3D model entity for the given furniture item.
    func buildFurnitureEntity(for item: FurnitureItem) -> ModelEntity {
        // If this is a generated model with a USDZ file, try to load it
        if let modelURL = item.generatedModelURL {
            if let loaded = try? ModelEntity.loadModel(contentsOf: modelURL) {
                loaded.generateCollisionShapes(recursive: true)
                return loaded
            }
            // Fall through to procedural if USDZ load fails
        }

        return buildProceduralEntity(for: item.modelName)
    }

    /// Build a procedural entity from a model name.
    private func buildProceduralEntity(for modelName: String) -> ModelEntity {
        let (mesh, size, children) = meshForFurniture(modelName)
        var material = SimpleMaterial()
        material.color = .init(tint: tintColor(for: modelName))
        material.roughness = .float(0.6)
        material.metallic = .float(0.1)
        let entity = ModelEntity(mesh: mesh, materials: [material])
        entity.position.y = size.y / 2

        // Attach child parts (e.g. backrests, legs, lamp shades)
        for child in children {
            var childMat = SimpleMaterial()
            childMat.color = .init(tint: child.color)
            childMat.roughness = .float(child.roughness)
            childMat.metallic = .float(child.metallic)
            let childEntity = ModelEntity(mesh: child.mesh, materials: [childMat])
            childEntity.position = child.position
            entity.addChild(childEntity)
        }

        return entity
    }

    // MARK: - Child Part Descriptor

    private struct ChildPart {
        let mesh: MeshResource
        let position: SIMD3<Float>
        let color: UIColor
        let roughness: Float
        let metallic: Float
    }

    // MARK: - Per-Type Meshes

    private func meshForFurniture(_ name: String) -> (MeshResource, SIMD3<Float>, [ChildPart]) {
        switch name {
        case "sofa":
            let seat = MeshResource.generateBox(size: [0.9, 0.18, 0.45], cornerRadius: 0.03)
            let backrest = ChildPart(
                mesh: MeshResource.generateBox(size: [0.9, 0.28, 0.07], cornerRadius: 0.02),
                position: SIMD3(0, 0.14, -0.19),
                color: .systemBrown.withAlphaComponent(0.9),
                roughness: 0.7, metallic: 0.05
            )
            let armL = ChildPart(
                mesh: MeshResource.generateBox(size: [0.07, 0.14, 0.45], cornerRadius: 0.02),
                position: SIMD3(-0.42, 0.07, 0),
                color: .systemBrown.withAlphaComponent(0.85),
                roughness: 0.7, metallic: 0.05
            )
            let armR = ChildPart(
                mesh: MeshResource.generateBox(size: [0.07, 0.14, 0.45], cornerRadius: 0.02),
                position: SIMD3(0.42, 0.07, 0),
                color: .systemBrown.withAlphaComponent(0.85),
                roughness: 0.7, metallic: 0.05
            )
            return (seat, SIMD3(0.9, 0.18, 0.45), [backrest, armL, armR])

        case "chair":
            let seat = MeshResource.generateBox(size: [0.4, 0.04, 0.4], cornerRadius: 0.01)
            let back = ChildPart(
                mesh: MeshResource.generateBox(size: [0.4, 0.35, 0.03], cornerRadius: 0.01),
                position: SIMD3(0, 0.17, -0.19),
                color: .systemOrange, roughness: 0.6, metallic: 0.1
            )
            // Four legs
            let legMesh = MeshResource.generateBox(size: [0.03, 0.35, 0.03], cornerRadius: 0.005)
            let legs: [ChildPart] = [
                ChildPart(mesh: legMesh, position: SIMD3(-0.17, -0.17, -0.17), color: .systemGray2, roughness: 0.4, metallic: 0.3),
                ChildPart(mesh: legMesh, position: SIMD3(0.17, -0.17, -0.17), color: .systemGray2, roughness: 0.4, metallic: 0.3),
                ChildPart(mesh: legMesh, position: SIMD3(-0.17, -0.17, 0.17), color: .systemGray2, roughness: 0.4, metallic: 0.3),
                ChildPart(mesh: legMesh, position: SIMD3(0.17, -0.17, 0.17), color: .systemGray2, roughness: 0.4, metallic: 0.3),
            ]
            return (seat, SIMD3(0.4, 0.04, 0.4), [back] + legs)

        case "table":
            let top = MeshResource.generateBox(size: [0.7, 0.04, 0.7], cornerRadius: 0.01)
            let legMesh = MeshResource.generateBox(size: [0.04, 0.36, 0.04], cornerRadius: 0.005)
            let legs: [ChildPart] = [
                ChildPart(mesh: legMesh, position: SIMD3(-0.3, -0.2, -0.3), color: .systemGray3, roughness: 0.4, metallic: 0.2),
                ChildPart(mesh: legMesh, position: SIMD3(0.3, -0.2, -0.3), color: .systemGray3, roughness: 0.4, metallic: 0.2),
                ChildPart(mesh: legMesh, position: SIMD3(-0.3, -0.2, 0.3), color: .systemGray3, roughness: 0.4, metallic: 0.2),
                ChildPart(mesh: legMesh, position: SIMD3(0.3, -0.2, 0.3), color: .systemGray3, roughness: 0.4, metallic: 0.2),
            ]
            return (top, SIMD3(0.7, 0.04, 0.7), legs)

        case "coffeetable":
            let top = MeshResource.generateBox(size: [0.6, 0.03, 0.4], cornerRadius: 0.01)
            let legMesh = MeshResource.generateBox(size: [0.03, 0.2, 0.03], cornerRadius: 0.005)
            let legs: [ChildPart] = [
                ChildPart(mesh: legMesh, position: SIMD3(-0.26, -0.12, -0.16), color: .systemGray3, roughness: 0.4, metallic: 0.15),
                ChildPart(mesh: legMesh, position: SIMD3(0.26, -0.12, -0.16), color: .systemGray3, roughness: 0.4, metallic: 0.15),
                ChildPart(mesh: legMesh, position: SIMD3(-0.26, -0.12, 0.16), color: .systemGray3, roughness: 0.4, metallic: 0.15),
                ChildPart(mesh: legMesh, position: SIMD3(0.26, -0.12, 0.16), color: .systemGray3, roughness: 0.4, metallic: 0.15),
            ]
            return (top, SIMD3(0.6, 0.03, 0.4), legs)

        case "lamp":
            let base = MeshResource.generateBox(size: [0.15, 0.02, 0.15], cornerRadius: 0.02)
            let pole = ChildPart(
                mesh: MeshResource.generateBox(size: [0.03, 0.55, 0.03], cornerRadius: 0.01),
                position: SIMD3(0, 0.28, 0),
                color: .systemGray, roughness: 0.3, metallic: 0.6
            )
            let shade = ChildPart(
                mesh: MeshResource.generateBox(size: [0.2, 0.12, 0.2], cornerRadius: 0.03),
                position: SIMD3(0, 0.56, 0),
                color: .systemYellow.withAlphaComponent(0.8),
                roughness: 0.8, metallic: 0.0
            )
            return (base, SIMD3(0.15, 0.02, 0.15), [pole, shade])

        case "plant":
            let pot = MeshResource.generateBox(size: [0.15, 0.15, 0.15], cornerRadius: 0.02)
            let foliage = ChildPart(
                mesh: MeshResource.generateSphere(radius: 0.14),
                position: SIMD3(0, 0.2, 0),
                color: .systemGreen, roughness: 0.9, metallic: 0.0
            )
            return (pot, SIMD3(0.15, 0.15, 0.15), [foliage])

        case "shelf":
            let frame = MeshResource.generateBox(size: [0.6, 0.8, 0.22], cornerRadius: 0.01)
            let shelf1 = ChildPart(
                mesh: MeshResource.generateBox(size: [0.56, 0.015, 0.2], cornerRadius: 0),
                position: SIMD3(0, -0.15, 0),
                color: .systemGray4, roughness: 0.5, metallic: 0.1
            )
            let shelf2 = ChildPart(
                mesh: MeshResource.generateBox(size: [0.56, 0.015, 0.2], cornerRadius: 0),
                position: SIMD3(0, 0.15, 0),
                color: .systemGray4, roughness: 0.5, metallic: 0.1
            )
            return (frame, SIMD3(0.6, 0.8, 0.22), [shelf1, shelf2])

        case "bed":
            let mattress = MeshResource.generateBox(size: [1.4, 0.15, 0.9], cornerRadius: 0.03)
            let headboard = ChildPart(
                mesh: MeshResource.generateBox(size: [1.4, 0.4, 0.05], cornerRadius: 0.01),
                position: SIMD3(0, 0.2, -0.43),
                color: .systemBrown.withAlphaComponent(0.8),
                roughness: 0.7, metallic: 0.05
            )
            let frame = ChildPart(
                mesh: MeshResource.generateBox(size: [1.44, 0.12, 0.94], cornerRadius: 0.01),
                position: SIMD3(0, -0.1, 0),
                color: .systemGray3, roughness: 0.4, metallic: 0.15
            )
            return (mattress, SIMD3(1.4, 0.15, 0.9), [headboard, frame])

        case "cabinet":
            let body = MeshResource.generateBox(size: [0.5, 0.6, 0.3], cornerRadius: 0.01)
            let door = ChildPart(
                mesh: MeshResource.generateBox(size: [0.48, 0.56, 0.015], cornerRadius: 0.005),
                position: SIMD3(0, 0, 0.155),
                color: .systemGray5, roughness: 0.4, metallic: 0.2
            )
            return (body, SIMD3(0.5, 0.6, 0.3), [door])

        case "rug":
            let rug = MeshResource.generateBox(size: [1.2, 0.01, 0.8], cornerRadius: 0)
            return (rug, SIMD3(1.2, 0.01, 0.8), [])

        default: // "generic"
            return (MeshResource.generateBox(size: [0.3, 0.3, 0.3], cornerRadius: 0.02),
                    SIMD3(0.3, 0.3, 0.3), [])
        }
    }

    private func tintColor(for name: String) -> UIColor {
        switch name {
        case "sofa":        return .systemBrown
        case "chair":       return .systemOrange
        case "table":       return UIColor.systemGray
        case "coffeetable": return UIColor(red: 0.55, green: 0.45, blue: 0.35, alpha: 1)
        case "lamp":        return .systemGray2
        case "plant":       return UIColor(red: 0.45, green: 0.32, blue: 0.22, alpha: 1) // terracotta pot
        case "shelf":       return .systemTeal
        case "bed":         return UIColor(red: 0.9, green: 0.88, blue: 0.85, alpha: 1) // white mattress
        case "cabinet":     return UIColor(red: 0.6, green: 0.5, blue: 0.38, alpha: 1) // wood
        case "rug":         return UIColor(red: 0.65, green: 0.55, blue: 0.5, alpha: 1)
        default:            return .systemIndigo
        }
    }
}
