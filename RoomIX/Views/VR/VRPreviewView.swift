import SwiftUI
import SceneKit

struct VRPreviewView: View {
    @EnvironmentObject private var flowVM: RoomFlowViewModel
    /// Optional direct scene injection (e.g. from chat)
    var externalScene: RoomScene?

    @State private var scene = SCNScene()
    @State private var selectedNode: SCNNode?

    /// Resolved scene: external > flowVM.roomScene > nil (fall back to recommendations)
    private var resolvedScene: RoomScene? { externalScene ?? flowVM.roomScene }

    var body: some View {
        ZStack(alignment: .bottom) {
            VRSceneContainer(
                scene: scene,
                selectedNode: $selectedNode
            )
            .ignoresSafeArea()

            // Info overlay
            VStack(spacing: 12) {
                if let culture = flowVM.selectedCulture, let theme = flowVM.selectedTheme {
                    HStack(spacing: 8) {
                        Text(culture.displayName.uppercased())
                            .font(.system(size: 10, weight: .bold))
                            .tracking(2)
                            .padding(.horizontal, 12)
                            .padding(.vertical, 6)
                            .background(Color.rixSecondaryFixed.opacity(0.9))
                            .foregroundStyle(Color(hex: 0x241A00))
                            .clipShape(Capsule())

                        Text(theme.displayName.uppercased())
                            .font(.system(size: 10, weight: .bold))
                            .tracking(2)
                            .padding(.horizontal, 12)
                            .padding(.vertical, 6)
                            .background(Color.rixPrimary.opacity(0.9))
                            .foregroundStyle(.white)
                            .clipShape(Capsule())
                    }
                }

                Text("Drag to move • Two-finger twist to rotate • Pinch to zoom")
                    .font(.system(size: 12))
                    .foregroundStyle(.white.opacity(0.7))
                    .padding(.horizontal, 20)
                    .padding(.vertical, 10)
                    .background(.ultraThinMaterial)
                    .clipShape(Capsule())
            }
            .padding(.bottom, 40)
        }
        .navigationTitle("VR Preview")
        .navigationBarTitleDisplayMode(.inline)
        .onAppear { buildScene() }
    }

    private func buildScene() {
        scene = SCNScene()
        scene.background.contents = UIColor(Color.rixSurfaceContainerHighest)

        if let rs = resolvedScene {
            buildSceneFromRoomScene(rs)
        } else {
            buildSceneFromRecommendations()
        }

        addLightsAndCamera()
    }

    // MARK: - Build from unified RoomScene

    private func buildSceneFromRoomScene(_ rs: RoomScene) {
        let roomW = CGFloat(rs.roomWidth)
        let roomD = CGFloat(rs.roomDepth)
        let roomH = CGFloat(rs.roomHeight)

        // Floor
        let floorColor = UIColor(hex: rs.floor.colorHex) ?? .systemGray5
        let floor = SCNFloor()
        floor.reflectivity = 0.08
        floor.firstMaterial?.diffuse.contents = floorColor
        let floorNode = SCNNode(geometry: floor)
        floorNode.name = "_floor"
        scene.rootNode.addChildNode(floorNode)

        // Walls from scene spec
        let wallDefs: [(width: CGFloat, height: CGFloat, pos: SCNVector3, rot: Float, wallIdx: Int)] = [
            (roomW, roomH, SCNVector3(0, Float(roomH / 2), Float(-roomD / 2)), 0, 0),            // back
            (roomD, roomH, SCNVector3(Float(-roomW / 2), Float(roomH / 2), 0), .pi / 2, 1),      // left
            (roomD, roomH, SCNVector3(Float(roomW / 2), Float(roomH / 2), 0), -.pi / 2, 2),      // right
        ]
        for def in wallDefs {
            let wallColor: UIColor
            if def.wallIdx < rs.walls.count, let hex = UIColor(hex: rs.walls[def.wallIdx].colorHex) {
                wallColor = hex
            } else {
                wallColor = .systemGray6
            }
            addWall(width: def.width, height: def.height, position: def.pos, rotation: def.rot, color: wallColor)
        }

        // Furniture from SceneObject list
        for obj in rs.objects {
            let modelType = modelTypeForName(obj.label)
            let node = buildFurnitureNode(type: modelType, name: obj.label)

            // Use scene-specified positions
            let pos = obj.position
            node.position = SCNVector3(Float(pos[0]), Float(pos[1]), Float(pos[2]))

            // Apply scene-specified rotation
            let rot = obj.rotation
            node.eulerAngles = SCNVector3(Float(rot[0]), Float(rot[1]), Float(rot[2]))

            // Apply scene-specified scale
            let sc = obj.scale
            node.scale = SCNVector3(Float(sc[0]), Float(sc[1]), Float(sc[2]))

            // Apply color from scene if available
            if !obj.colorHex.isEmpty, let color = UIColor(hex: obj.colorHex) {
                applyColor(color, to: node)
            }

            scene.rootNode.addChildNode(node)
        }
    }

    // MARK: - Build from recommendations (legacy path)

    private func buildSceneFromRecommendations() {
        // Use recommendation colors for room surfaces if available
        let wallColor: UIColor
        let floorColor: UIColor
        if let recs = flowVM.recommendations, let firstColor = recs.colors.first {
            wallColor = UIColor(hex: firstColor.hex) ?? .systemGray6
            floorColor = (recs.colors.count > 1)
                ? (UIColor(hex: recs.colors[1].hex) ?? .systemGray5)
                : .systemGray5
        } else {
            wallColor = .systemGray6
            floorColor = .systemGray5
        }

        // Floor
        let floor = SCNFloor()
        floor.reflectivity = 0.08
        floor.firstMaterial?.diffuse.contents = floorColor
        let floorNode = SCNNode(geometry: floor)
        floorNode.name = "_floor"
        scene.rootNode.addChildNode(floorNode)

        // Walls — use recommendation accent color
        addWall(width: 5, height: 3, position: SCNVector3(0, 1.5, -2.5), rotation: 0, color: wallColor)
        addWall(width: 5, height: 3, position: SCNVector3(-2.5, 1.5, 0), rotation: .pi / 2, color: wallColor.withAlphaComponent(0.9))
        addWall(width: 5, height: 3, position: SCNVector3(2.5, 1.5, 0), rotation: -.pi / 2, color: wallColor.withAlphaComponent(0.9))

        // Place furniture based on recommendations with proper geometry
        if let recs = flowVM.recommendations {
            for (i, furniture) in recs.furniture.prefix(5).enumerated() {
                addFurnitureModel(name: furniture.name, index: i)
            }
        } else {
            addFurnitureModel(name: "Sofa", index: 0)
            addFurnitureModel(name: "Table", index: 1)
            addFurnitureModel(name: "Lamp", index: 2)
        }
    }

    // MARK: - Lights & Camera

    private func addLightsAndCamera() {
        // Ambient light
        let ambientLight = SCNLight()
        ambientLight.type = .ambient
        ambientLight.intensity = 600
        ambientLight.color = UIColor.white
        let ambientNode = SCNNode()
        ambientNode.light = ambientLight
        scene.rootNode.addChildNode(ambientNode)

        // Directional light with shadows
        let dirLight = SCNLight()
        dirLight.type = .directional
        dirLight.intensity = 900
        dirLight.castsShadow = true
        dirLight.shadowRadius = 3
        dirLight.shadowColor = UIColor.black.withAlphaComponent(0.3)
        let dirNode = SCNNode()
        dirNode.light = dirLight
        dirNode.position = SCNVector3(2, 4, 2)
        dirNode.look(at: SCNVector3Zero)
        scene.rootNode.addChildNode(dirNode)

        // Camera
        let camera = SCNCamera()
        camera.fieldOfView = 55
        camera.wantsHDR = true
        let cameraNode = SCNNode()
        cameraNode.camera = camera
        cameraNode.position = SCNVector3(2.5, 2.0, 4.5)
        cameraNode.look(at: SCNVector3(0, 0.5, 0))
        scene.rootNode.addChildNode(cameraNode)
    }

    /// Apply color to all diffuse materials in a node subtree.
    private func applyColor(_ color: UIColor, to node: SCNNode) {
        node.enumerateChildNodes { child, _ in
            if let material = child.geometry?.firstMaterial {
                material.diffuse.contents = color
            }
        }
    }

    private func addWall(width: CGFloat, height: CGFloat, position: SCNVector3, rotation: Float, color: UIColor) {
        let wall = SCNBox(width: width, height: height, length: 0.05, chamferRadius: 0)
        wall.firstMaterial?.diffuse.contents = color
        wall.firstMaterial?.roughness.contents = NSNumber(value: 0.8)
        let node = SCNNode(geometry: wall)
        node.name = "_wall"
        node.position = position
        node.eulerAngles.y = rotation
        scene.rootNode.addChildNode(node)
    }

    // MARK: - Furniture geometry matching AR service categories

    private func addFurnitureModel(name: String, index: Int) {
        // Determine type from name
        let modelType = modelTypeForName(name)

        // Layout positions (staggered around the room)
        let positions: [SCNVector3] = [
            SCNVector3(0, 0, 0.3),          // center-ish (sofa)
            SCNVector3(-1.2, 0, -0.8),      // left-back (table)
            SCNVector3(1.8, 0, -1.5),       // right-back (lamp)
            SCNVector3(-0.5, 0, 1.5),       // left-front
            SCNVector3(1.0, 0, 0.8),        // right-front
        ]

        let pos = positions[index % positions.count]
        let node = buildFurnitureNode(type: modelType, name: name)
        node.position = pos
        scene.rootNode.addChildNode(node)
    }

    private func modelTypeForName(_ name: String) -> String {
        let lower = name.lowercased()
        if lower.contains("sofa") || lower.contains("couch") || lower.contains("diwan") || lower.contains("seating") { return "sofa" }
        if lower.contains("chair") || lower.contains("stool") || lower.contains("zaisu") { return "chair" }
        if lower.contains("coffee table") { return "coffeetable" }
        if lower.contains("table") || lower.contains("desk") || lower.contains("console") { return "table" }
        if lower.contains("lamp") || lower.contains("light") || lower.contains("chandelier") || lower.contains("lantern") { return "lamp" }
        if lower.contains("bed") || lower.contains("tatami") { return "bed" }
        if lower.contains("shelf") || lower.contains("bookcase") || lower.contains("bookshelf") || lower.contains("jharokha") { return "shelf" }
        if lower.contains("cabinet") || lower.contains("wardrobe") || lower.contains("tansu") || lower.contains("chest") { return "cabinet" }
        if lower.contains("plant") || lower.contains("urn") || lower.contains("vase") { return "plant" }
        if lower.contains("rug") || lower.contains("carpet") { return "rug" }
        if lower.contains("mirror") { return "mirror" }
        return "generic"
    }

    private func buildFurnitureNode(type: String, name: String) -> SCNNode {
        let node = SCNNode()
        node.name = "furniture_\(name)"

        switch type {
        case "sofa":
            // Seat
            let seat = SCNBox(width: 1.6, height: 0.3, length: 0.7, chamferRadius: 0.03)
            seat.firstMaterial?.diffuse.contents = UIColor.systemBrown
            let seatNode = SCNNode(geometry: seat)
            seatNode.position = SCNVector3(0, 0.15, 0)
            node.addChildNode(seatNode)
            // Backrest
            let back = SCNBox(width: 1.6, height: 0.45, length: 0.08, chamferRadius: 0.02)
            back.firstMaterial?.diffuse.contents = UIColor.systemBrown.withAlphaComponent(0.9)
            let backNode = SCNNode(geometry: back)
            backNode.position = SCNVector3(0, 0.38, -0.31)
            node.addChildNode(backNode)
            // Arms
            for x: Float in [-0.78, 0.78] {
                let arm = SCNBox(width: 0.06, height: 0.2, length: 0.7, chamferRadius: 0.02)
                arm.firstMaterial?.diffuse.contents = UIColor.systemBrown.withAlphaComponent(0.85)
                let armNode = SCNNode(geometry: arm)
                armNode.position = SCNVector3(x, 0.25, 0)
                node.addChildNode(armNode)
            }

        case "chair":
            let seat = SCNBox(width: 0.45, height: 0.04, length: 0.45, chamferRadius: 0.01)
            seat.firstMaterial?.diffuse.contents = UIColor.systemOrange
            let seatNode = SCNNode(geometry: seat)
            seatNode.position = SCNVector3(0, 0.38, 0)
            node.addChildNode(seatNode)
            let back = SCNBox(width: 0.45, height: 0.4, length: 0.03, chamferRadius: 0.01)
            back.firstMaterial?.diffuse.contents = UIColor.systemOrange
            let backNode = SCNNode(geometry: back)
            backNode.position = SCNVector3(0, 0.58, -0.22)
            node.addChildNode(backNode)
            // Legs
            for (x, z) in [(-0.18, -0.18), (0.18, -0.18), (-0.18, 0.18), (0.18, 0.18)] as [(Float, Float)] {
                let leg = SCNCylinder(radius: 0.015, height: 0.38)
                leg.firstMaterial?.diffuse.contents = UIColor.systemGray2
                let legNode = SCNNode(geometry: leg)
                legNode.position = SCNVector3(x, 0.19, z)
                node.addChildNode(legNode)
            }

        case "table", "coffeetable":
            let h: CGFloat = type == "coffeetable" ? 0.35 : 0.75
            let top = SCNBox(width: 0.8, height: 0.04, length: 0.8, chamferRadius: 0.01)
            top.firstMaterial?.diffuse.contents = UIColor(red: 0.55, green: 0.45, blue: 0.35, alpha: 1)
            let topNode = SCNNode(geometry: top)
            topNode.position = SCNVector3(0, Float(h), 0)
            node.addChildNode(topNode)
            for (x, z) in [(-0.35, -0.35), (0.35, -0.35), (-0.35, 0.35), (0.35, 0.35)] as [(Float, Float)] {
                let leg = SCNCylinder(radius: 0.02, height: h)
                leg.firstMaterial?.diffuse.contents = UIColor.systemGray3
                let legNode = SCNNode(geometry: leg)
                legNode.position = SCNVector3(x, Float(h) / 2, z)
                node.addChildNode(legNode)
            }

        case "lamp":
            let base = SCNCylinder(radius: 0.08, height: 0.02)
            base.firstMaterial?.diffuse.contents = UIColor.systemGray2
            let baseNode = SCNNode(geometry: base)
            baseNode.position = SCNVector3(0, 0.01, 0)
            node.addChildNode(baseNode)
            let pole = SCNCylinder(radius: 0.015, height: 1.2)
            pole.firstMaterial?.diffuse.contents = UIColor.systemGray
            pole.firstMaterial?.metalness.contents = NSNumber(value: 0.5)
            let poleNode = SCNNode(geometry: pole)
            poleNode.position = SCNVector3(0, 0.62, 0)
            node.addChildNode(poleNode)
            let shade = SCNCone(topRadius: 0.02, bottomRadius: 0.15, height: 0.18)
            shade.firstMaterial?.diffuse.contents = UIColor.systemYellow.withAlphaComponent(0.7)
            let shadeNode = SCNNode(geometry: shade)
            shadeNode.position = SCNVector3(0, 1.28, 0)
            node.addChildNode(shadeNode)

        case "plant":
            let pot = SCNCylinder(radius: 0.08, height: 0.18)
            pot.firstMaterial?.diffuse.contents = UIColor(red: 0.55, green: 0.35, blue: 0.25, alpha: 1)
            let potNode = SCNNode(geometry: pot)
            potNode.position = SCNVector3(0, 0.09, 0)
            node.addChildNode(potNode)
            let foliage = SCNSphere(radius: 0.15)
            foliage.firstMaterial?.diffuse.contents = UIColor.systemGreen
            let foliageNode = SCNNode(geometry: foliage)
            foliageNode.position = SCNVector3(0, 0.3, 0)
            node.addChildNode(foliageNode)

        case "shelf":
            let frame = SCNBox(width: 0.7, height: 1.0, length: 0.25, chamferRadius: 0.01)
            frame.firstMaterial?.diffuse.contents = UIColor.systemTeal
            let frameNode = SCNNode(geometry: frame)
            frameNode.position = SCNVector3(0, 0.5, 0)
            node.addChildNode(frameNode)
            for y: Float in [0.25, 0.5, 0.75] {
                let shelf = SCNBox(width: 0.66, height: 0.015, length: 0.23, chamferRadius: 0)
                shelf.firstMaterial?.diffuse.contents = UIColor.systemGray4
                let shelfNode = SCNNode(geometry: shelf)
                shelfNode.position = SCNVector3(0, y, 0)
                node.addChildNode(shelfNode)
            }

        case "cabinet":
            let body = SCNBox(width: 0.6, height: 0.7, length: 0.35, chamferRadius: 0.01)
            body.firstMaterial?.diffuse.contents = UIColor(red: 0.6, green: 0.5, blue: 0.38, alpha: 1)
            let bodyNode = SCNNode(geometry: body)
            bodyNode.position = SCNVector3(0, 0.35, 0)
            node.addChildNode(bodyNode)

        case "bed":
            let mattress = SCNBox(width: 1.6, height: 0.2, length: 1.0, chamferRadius: 0.03)
            mattress.firstMaterial?.diffuse.contents = UIColor(red: 0.92, green: 0.9, blue: 0.88, alpha: 1)
            let mattressNode = SCNNode(geometry: mattress)
            mattressNode.position = SCNVector3(0, 0.25, 0)
            node.addChildNode(mattressNode)
            let headboard = SCNBox(width: 1.6, height: 0.5, length: 0.05, chamferRadius: 0.01)
            headboard.firstMaterial?.diffuse.contents = UIColor.systemBrown.withAlphaComponent(0.8)
            let hbNode = SCNNode(geometry: headboard)
            hbNode.position = SCNVector3(0, 0.5, -0.5)
            node.addChildNode(hbNode)

        case "rug":
            let rug = SCNBox(width: 1.5, height: 0.01, length: 1.0, chamferRadius: 0)
            rug.firstMaterial?.diffuse.contents = UIColor(red: 0.65, green: 0.55, blue: 0.5, alpha: 1)
            let rugNode = SCNNode(geometry: rug)
            rugNode.position = SCNVector3(0, 0.005, 0)
            node.addChildNode(rugNode)

        default:
            let box = SCNBox(width: 0.35, height: 0.35, length: 0.35, chamferRadius: 0.02)
            box.firstMaterial?.diffuse.contents = UIColor.systemIndigo
            let boxNode = SCNNode(geometry: box)
            boxNode.position = SCNVector3(0, 0.175, 0)
            node.addChildNode(boxNode)
        }

        // Label
        let text = SCNText(string: name, extrusionDepth: 0.005)
        text.font = UIFont.systemFont(ofSize: 0.06, weight: .medium)
        text.firstMaterial?.diffuse.contents = UIColor.white
        text.flatness = 0.3
        let textNode = SCNNode(geometry: text)
        let (minBounds, maxBounds) = textNode.boundingBox
        let textWidth = maxBounds.x - minBounds.x
        textNode.position = SCNVector3(-textWidth / 2, 0.02, 0)
        
        // Billboard constraint so label faces camera
        let billboard = SCNBillboardConstraint()
        billboard.freeAxes = .Y
        let labelContainer = SCNNode()
        labelContainer.constraints = [billboard]
        labelContainer.addChildNode(textNode)
        labelContainer.position = SCNVector3(0, furnitureHeight(for: type) + 0.1, 0)
        node.addChildNode(labelContainer)

        return node
    }

    private func furnitureHeight(for type: String) -> Float {
        switch type {
        case "sofa": return 0.6
        case "chair": return 0.8
        case "table": return 0.8
        case "coffeetable": return 0.4
        case "lamp": return 1.3
        case "plant": return 0.45
        case "shelf": return 1.0
        case "cabinet": return 0.7
        case "bed": return 0.5
        case "rug": return 0.01
        default: return 0.4
        }
    }
}

// MARK: - UIColor hex init for recommendation colors
extension UIColor {
    convenience init?(hex: String) {
        var hexSanitized = hex.trimmingCharacters(in: .whitespacesAndNewlines)
        hexSanitized = hexSanitized.replacingOccurrences(of: "#", with: "")
        guard hexSanitized.count == 6,
              let rgb = UInt64(hexSanitized, radix: 16) else { return nil }
        self.init(
            red: CGFloat((rgb >> 16) & 0xFF) / 255.0,
            green: CGFloat((rgb >> 8) & 0xFF) / 255.0,
            blue: CGFloat(rgb & 0xFF) / 255.0,
            alpha: 1.0
        )
    }
}

// MARK: - VR Scene Container with Drag Support
struct VRSceneContainer: UIViewRepresentable {
    let scene: SCNScene
    @Binding var selectedNode: SCNNode?

    func makeCoordinator() -> Coordinator { Coordinator(parent: self) }

    func makeUIView(context: Context) -> SCNView {
        let scnView = SCNView()
        scnView.scene = scene
        scnView.allowsCameraControl = true
        scnView.autoenablesDefaultLighting = true
        scnView.backgroundColor = .clear

        let pan = UIPanGestureRecognizer(
            target: context.coordinator,
            action: #selector(Coordinator.handlePan(_:))
        )
        pan.minimumNumberOfTouches = 1
        pan.maximumNumberOfTouches = 1
        scnView.addGestureRecognizer(pan)

        // Two-finger rotation for furniture
        let rotation = UIRotationGestureRecognizer(
            target: context.coordinator,
            action: #selector(Coordinator.handleRotation(_:))
        )
        scnView.addGestureRecognizer(rotation)

        // Let single-finger pan take priority; camera control uses two fingers
        for gr in scnView.gestureRecognizers ?? [] {
            if gr !== pan && gr !== rotation {
                gr.require(toFail: pan)
            }
        }

        context.coordinator.scnView = scnView
        return scnView
    }

    func updateUIView(_ uiView: SCNView, context: Context) {
        uiView.scene = scene
    }

    @MainActor
    final class Coordinator: NSObject {
        let parent: VRSceneContainer
        weak var scnView: SCNView?
        private var draggedNode: SCNNode?
        private var dragFloorY: Float = 0
        private var rotatingNode: SCNNode?
        private var initialRotationY: Float = 0

        init(parent: VRSceneContainer) { self.parent = parent }

        @objc func handleRotation(_ recognizer: UIRotationGestureRecognizer) {
            guard let scnView else { return }

            switch recognizer.state {
            case .began:
                let center = recognizer.location(in: scnView)
                let hits = scnView.hitTest(center, options: [.searchMode: SCNHitTestSearchMode.all.rawValue])
                for hit in hits {
                    if let furnitureNode = findFurnitureNode(hit.node) {
                        rotatingNode = furnitureNode
                        initialRotationY = furnitureNode.eulerAngles.y
                        scnView.allowsCameraControl = false
                        parent.selectedNode = furnitureNode
                        return
                    }
                }
                rotatingNode = nil

            case .changed:
                guard let node = rotatingNode else { return }
                node.eulerAngles.y = initialRotationY - Float(recognizer.rotation)

            case .ended, .cancelled:
                rotatingNode = nil
                scnView.allowsCameraControl = true

            default:
                break
            }
        }

        @objc func handlePan(_ recognizer: UIPanGestureRecognizer) {
            guard let scnView else { return }
            let location = recognizer.location(in: scnView)

            switch recognizer.state {
            case .began:
                let hits = scnView.hitTest(location, options: [.searchMode: SCNHitTestSearchMode.all.rawValue])
                for hit in hits {
                    if let furnitureNode = findFurnitureNode(hit.node) {
                        draggedNode = furnitureNode
                        dragFloorY = furnitureNode.position.y
                        // Temporarily disable camera control while dragging furniture
                        scnView.allowsCameraControl = false
                        parent.selectedNode = furnitureNode
                        return
                    }
                }
                // No furniture hit — let camera control handle it
                draggedNode = nil

            case .changed:
                guard let node = draggedNode else { return }
                // Project screen point to floor plane (y = dragFloorY)
                let nearPoint = scnView.unprojectPoint(SCNVector3(Float(location.x), Float(location.y), 0))
                let farPoint = scnView.unprojectPoint(SCNVector3(Float(location.x), Float(location.y), 1))
                let direction = SCNVector3(
                    farPoint.x - nearPoint.x,
                    farPoint.y - nearPoint.y,
                    farPoint.z - nearPoint.z
                )
                guard abs(direction.y) > 0.001 else { return }
                let t = (dragFloorY - nearPoint.y) / direction.y
                let worldX = nearPoint.x + direction.x * t
                let worldZ = nearPoint.z + direction.z * t
                node.position = SCNVector3(worldX, dragFloorY, worldZ)

            case .ended, .cancelled:
                draggedNode = nil
                scnView.allowsCameraControl = true

            default:
                break
            }
        }

        /// Walk up the node tree to find a node whose name starts with "furniture_".
        private func findFurnitureNode(_ node: SCNNode) -> SCNNode? {
            var current: SCNNode? = node
            while let n = current {
                if let name = n.name, name.hasPrefix("furniture_") {
                    return n
                }
                current = n.parent
            }
            return nil
        }
    }
}

#Preview {
    NavigationStack {
        VRPreviewView(externalScene: nil)
    }
    .environmentObject(RoomFlowViewModel())
}
