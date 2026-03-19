import SwiftUI
import ARKit
import RealityKit

@MainActor
final class ARViewModel: ObservableObject {
    // MARK: - Published State
    @Published var selectedFurniture: FurnitureItem?
    @Published var placedItems: [FurnitureItem] = []
    @Published var selectedEntity: ModelEntity?
    @Published var placedCount: Int = 0
    @Published var planesDetected: Bool = false
    @Published var statusMessage: String = "Move your device to scan surfaces"

    var arView: ARView?
    private var placedAnchors: [AnchorEntity] = []
    private var entityMap: [ModelEntity: (anchor: AnchorEntity, item: FurnitureItem)] = [:]
    private(set) var draggedEntity: ModelEntity?

    /// Stores the original materials for highlighted entities so we can restore them.
    private var originalMaterials: [ModelEntity: [RealityKit.Material]] = [:]

    // Rotation gesture state
    private var rotationStart: Float = 0

    // MARK: - Scene Management

    func resetScene() {
        guard let arView else { return }
        placedAnchors.forEach { arView.scene.removeAnchor($0) }
        placedAnchors.removeAll()
        placedItems.removeAll()
        entityMap.removeAll()
        originalMaterials.removeAll()
        selectedFurniture = nil
        selectedEntity = nil
        draggedEntity = nil
        placedCount = 0
        statusMessage = "Scene reset — scan a surface to begin"
    }

    func onPlanesDetected() {
        guard !planesDetected else { return }
        planesDetected = true
        if selectedFurniture != nil {
            statusMessage = "Tap a surface to place furniture"
        } else {
            statusMessage = "Surface found! Select furniture below"
        }
    }

    // MARK: - Place Furniture

    func placeFurniture(_ item: FurnitureItem, at result: ARRaycastResult) {
        guard let arView else { return }

        let entity = ARService.shared.buildFurnitureEntity(for: item)
        entity.generateCollisionShapes(recursive: true)

        let anchor = AnchorEntity(world: result.worldTransform)
        anchor.addChild(entity)
        arView.scene.addAnchor(anchor)

        placedAnchors.append(anchor)
        placedItems.append(item)
        entityMap[entity] = (anchor, item)
        placedCount += 1

        selectEntity(entity)
        statusMessage = "\(item.name) placed — drag to move, two-finger rotate"
    }

    // MARK: - Selection

    func selectEntity(_ entity: ModelEntity?) {
        if let prev = selectedEntity {
            removeHighlight(from: prev)
        }
        selectedEntity = entity
        if let entity {
            addHighlight(to: entity)
            if let entry = entityMap[entity] {
                statusMessage = "\(entry.item.name) selected"
            }
        }
    }

    func trySelectEntity(at location: CGPoint) -> Bool {
        guard let arView else { return false }
        let hits = arView.entities(at: location)
        for hit in hits {
            if let model = findPlacedEntity(from: hit) {
                selectEntity(model)
                return true
            }
        }
        return false
    }

    // MARK: - Drag (Pan Gesture)

    func beginDrag(at location: CGPoint) {
        guard let arView else { return }
        let hits = arView.entities(at: location)
        for hit in hits {
            if let model = findPlacedEntity(from: hit) {
                draggedEntity = model
                selectEntity(model)
                return
            }
        }
        draggedEntity = nil
    }

    func continueDrag(to location: CGPoint) {
        guard let arView, let entity = draggedEntity else { return }
        let results = arView.raycast(from: location, allowing: .estimatedPlane, alignment: .horizontal)
        guard let hit = results.first else { return }
        if let entry = entityMap[entity] {
            entry.anchor.reanchor(.world(transform: hit.worldTransform))
        }
    }

    func endDrag() {
        draggedEntity = nil
    }

    // MARK: - Rotation (Two-Finger Rotation Gesture)

    func beginRotation(initialAngle: Float) {
        guard let entity = selectedEntity else { return }
        rotationStart = entity.transform.rotation.angle
    }

    func updateRotation(angle: Float) {
        guard let entity = selectedEntity else { return }
        let newRotation = simd_quatf(angle: rotationStart + angle, axis: SIMD3<Float>(0, 1, 0))
        entity.transform.rotation = newRotation
    }

    // MARK: - Scale (Pinch Gesture)

    func applyScale(factor: Float) {
        guard let entity = selectedEntity else { return }
        let clamped = min(max(factor, 0.5), 2.0) // clamp between 50% and 200%
        entity.scale = SIMD3<Float>(repeating: clamped)
    }

    // MARK: - Delete Selected

    func deleteSelected() {
        guard let entity = selectedEntity,
              let arView,
              let entry = entityMap[entity] else { return }
        arView.scene.removeAnchor(entry.anchor)
        placedAnchors.removeAll { $0 === entry.anchor }
        placedItems.removeAll { $0.id == entry.item.id }
        entityMap.removeValue(forKey: entity)
        originalMaterials.removeValue(forKey: entity)
        selectedEntity = nil
        placedCount -= 1
        statusMessage = "Deleted — \(placedCount) items remaining"
    }

    // MARK: - Helpers

    func findPlacedEntity(from entity: Entity) -> ModelEntity? {
        if let model = entity as? ModelEntity, entityMap[model] != nil {
            return model
        }
        var parent = entity.parent
        while let p = parent {
            if let model = p as? ModelEntity, entityMap[model] != nil {
                return model
            }
            parent = p.parent
        }
        return nil
    }

    private func addHighlight(to entity: ModelEntity) {
        // Save original materials if not already saved
        if originalMaterials[entity] == nil {
            originalMaterials[entity] = entity.model?.materials ?? []
        }

        // Apply highlight: slight Y offset + tinted outline material
        var transform = entity.transform
        transform.translation.y += 0.005
        entity.move(to: transform, relativeTo: entity.parent, duration: 0.15)

        // Create tinted version of materials
        if var model = entity.model {
            var highlightMaterials: [RealityKit.Material] = []
            for mat in model.materials {
                if var simple = mat as? SimpleMaterial {
                    let baseColor = simple.color.tint
                    simple.color = .init(tint: baseColor.withAlphaComponent(0.85))
                    simple.roughness = .float(0.3)
                    highlightMaterials.append(simple)
                } else {
                    // Fallback: yellow tint for non-simple materials
                    var highlight = SimpleMaterial()
                    highlight.color = .init(tint: .systemYellow.withAlphaComponent(0.5))
                    highlightMaterials.append(highlight)
                }
            }
            model.materials = highlightMaterials
            entity.model = model
        }
    }

    private func removeHighlight(from entity: ModelEntity) {
        // Restore original Y position
        var transform = entity.transform
        transform.translation.y = max(0, transform.translation.y - 0.005)
        entity.move(to: transform, relativeTo: entity.parent, duration: 0.15)

        // Restore original materials
        if let saved = originalMaterials[entity], var model = entity.model {
            model.materials = saved
            entity.model = model
            originalMaterials.removeValue(forKey: entity)
        }
    }
}
