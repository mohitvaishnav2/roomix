import SwiftUI
import ARKit
import RealityKit

struct ARFurniturePlacementView: View {
    @StateObject private var viewModel = ARViewModel()
    @EnvironmentObject private var flowVM: RoomFlowViewModel

    /// Furniture items to show — from recommendations if available, else static catalog.
    private var furnitureItems: [FurnitureItem] {
        if let recs = flowVM.recommendations {
            return recs.furniture.prefix(8).enumerated().map { idx, rec in
                let modelName = ARService.shared.bestModelName(for: rec.name)
                return FurnitureItem(
                    id: UUID(),
                    name: rec.name,
                    icon: FurnitureItem.iconForName(rec.name),
                    modelName: modelName
                )
            }
        }
        return FurnitureItem.catalog
    }

    var body: some View {
        ZStack(alignment: .bottom) {
            // MARK: AR Viewport
            ARViewContainer(viewModel: viewModel)
                .ignoresSafeArea()

            VStack(spacing: 0) {
                // MARK: Selection Toolbar
                if viewModel.selectedEntity != nil {
                    HStack(spacing: 16) {
                        Button {
                            viewModel.deleteSelected()
                        } label: {
                            Label("Delete", systemImage: "trash")
                                .font(.subheadline.weight(.medium))
                                .foregroundStyle(.white)
                                .padding(.horizontal, 16)
                                .padding(.vertical, 10)
                                .background(Color.red.gradient)
                                .clipShape(Capsule())
                        }
                        Button {
                            viewModel.selectEntity(nil)
                        } label: {
                            Label("Deselect", systemImage: "xmark")
                                .font(.subheadline.weight(.medium))
                                .foregroundStyle(.white)
                                .padding(.horizontal, 16)
                                .padding(.vertical, 10)
                                .background(Color.gray.gradient)
                                .clipShape(Capsule())
                        }
                    }
                    .padding(.bottom, 8)
                    .transition(.move(edge: .top).combined(with: .opacity))
                }

                // MARK: Status Bar
                HStack(spacing: 6) {
                    if !viewModel.planesDetected {
                        ProgressView()
                            .scaleEffect(0.7)
                            .tint(.white)
                    }
                    Text(viewModel.statusMessage)
                        .font(.caption)
                        .foregroundStyle(.white.opacity(0.9))
                }
                .padding(.horizontal, 16)
                .padding(.vertical, 8)
                .background(.ultraThinMaterial)
                .clipShape(Capsule())
                .padding(.bottom, 4)

                // Items placed counter
                if viewModel.placedCount > 0 {
                    Text("\(viewModel.placedCount) item\(viewModel.placedCount == 1 ? "" : "s") placed")
                        .font(.system(size: 11, weight: .medium))
                        .foregroundStyle(.white.opacity(0.6))
                        .padding(.bottom, 4)
                }

                // MARK: Furniture Picker Panel
                FurniturePickerPanel(
                    items: furnitureItems,
                    selectedItem: $viewModel.selectedFurniture
                )
            }
        }
        .animation(.spring(response: 0.3), value: viewModel.selectedEntity != nil)
        .navigationTitle("AR Placement")
        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
            ToolbarItem(placement: .navigationBarTrailing) {
                Button("Reset") { viewModel.resetScene() }
            }
        }
        .onChange(of: viewModel.selectedFurniture) { _, newVal in
            if newVal != nil && viewModel.planesDetected {
                viewModel.statusMessage = "Tap a surface to place furniture"
            }
        }
    }
}

// MARK: - AR View Container
struct ARViewContainer: UIViewRepresentable {
    @ObservedObject var viewModel: ARViewModel

    func makeCoordinator() -> Coordinator { Coordinator(viewModel: viewModel) }

    func makeUIView(context: Context) -> ARView {
        let arView = ARView(frame: .zero)

        // Start AR session
        let config = ARService.shared.defaultConfiguration()
        arView.session.run(config)
        arView.session.delegate = context.coordinator

        // Coaching overlay
        let coaching = ARCoachingOverlayView()
        coaching.session = arView.session
        coaching.goal = .horizontalPlane
        coaching.autoresizingMask = [.flexibleWidth, .flexibleHeight]
        arView.addSubview(coaching)

        // Tap: select existing object OR place new furniture
        let tap = UITapGestureRecognizer(
            target: context.coordinator,
            action: #selector(Coordinator.handleTap(_:))
        )
        arView.addGestureRecognizer(tap)

        // Pan: drag placed objects across the floor plane
        let pan = UIPanGestureRecognizer(
            target: context.coordinator,
            action: #selector(Coordinator.handlePan(_:))
        )
        arView.addGestureRecognizer(pan)

        // Rotation: two-finger rotate selected object
        let rotate = UIRotationGestureRecognizer(
            target: context.coordinator,
            action: #selector(Coordinator.handleRotation(_:))
        )
        arView.addGestureRecognizer(rotate)

        // Pinch: scale selected object
        let pinch = UIPinchGestureRecognizer(
            target: context.coordinator,
            action: #selector(Coordinator.handlePinch(_:))
        )
        arView.addGestureRecognizer(pinch)

        // Allow simultaneous gesture recognition
        context.coordinator.setupSimultaneousGestures(for: arView)

        viewModel.arView = arView
        return arView
    }

    func updateUIView(_ uiView: ARView, context: Context) {}

    // MARK: Coordinator
    @MainActor
    final class Coordinator: NSObject, ARSessionDelegate, UIGestureRecognizerDelegate {
        let viewModel: ARViewModel
        private var initialRotation: Float = 0
        private var initialScale: Float = 1.0

        init(viewModel: ARViewModel) { self.viewModel = viewModel }

        // MARK: ARSessionDelegate — plane detection
        nonisolated func session(_ session: ARSession, didAdd anchors: [ARAnchor]) {
            let hasPlane = anchors.contains { $0 is ARPlaneAnchor }
            if hasPlane {
                Task { @MainActor in
                    viewModel.onPlanesDetected()
                }
            }
        }

        @objc func handleTap(_ recognizer: UITapGestureRecognizer) {
            guard let arView = viewModel.arView else { return }
            let location = recognizer.location(in: arView)

            // First try selecting an existing placed entity
            if viewModel.trySelectEntity(at: location) {
                return
            }

            // Otherwise place new furniture if one is selected in the picker
            guard let item = viewModel.selectedFurniture else {
                viewModel.statusMessage = "Select furniture below first"
                return
            }

            guard viewModel.planesDetected else {
                viewModel.statusMessage = "Still scanning — move device slowly"
                return
            }

            let results = arView.raycast(
                from: location,
                allowing: .estimatedPlane,
                alignment: .horizontal
            )
            guard let hit = results.first else {
                viewModel.statusMessage = "No surface detected here — try another spot"
                return
            }
            viewModel.placeFurniture(item, at: hit)
        }

        @objc func handlePan(_ recognizer: UIPanGestureRecognizer) {
            guard let arView = viewModel.arView else { return }
            let location = recognizer.location(in: arView)

            switch recognizer.state {
            case .began:
                viewModel.beginDrag(at: location)
            case .changed:
                viewModel.continueDrag(to: location)
            case .ended, .cancelled:
                viewModel.endDrag()
            default:
                break
            }
        }

        @objc func handleRotation(_ recognizer: UIRotationGestureRecognizer) {
            switch recognizer.state {
            case .began:
                initialRotation = viewModel.selectedEntity?.transform.rotation.angle ?? 0
                viewModel.beginRotation(initialAngle: initialRotation)
            case .changed:
                viewModel.updateRotation(angle: initialRotation - Float(recognizer.rotation))
            default:
                break
            }
        }

        @objc func handlePinch(_ recognizer: UIPinchGestureRecognizer) {
            switch recognizer.state {
            case .began:
                initialScale = viewModel.selectedEntity?.scale.x ?? 1.0
            case .changed:
                viewModel.applyScale(factor: initialScale * Float(recognizer.scale))
            default:
                break
            }
        }

        // Allow rotation and pinch to work simultaneously
        func setupSimultaneousGestures(for view: ARView) {
            for gr in view.gestureRecognizers ?? [] {
                gr.delegate = self
            }
        }

        nonisolated func gestureRecognizer(
            _ gestureRecognizer: UIGestureRecognizer,
            shouldRecognizeSimultaneouslyWith otherGestureRecognizer: UIGestureRecognizer
        ) -> Bool {
            // Allow rotation + pinch simultaneously
            let isRotateOrPinch = gestureRecognizer is UIRotationGestureRecognizer || gestureRecognizer is UIPinchGestureRecognizer
            let otherIsRotateOrPinch = otherGestureRecognizer is UIRotationGestureRecognizer || otherGestureRecognizer is UIPinchGestureRecognizer
            return isRotateOrPinch && otherIsRotateOrPinch
        }
    }
}

// MARK: - Furniture Picker Panel
private struct FurniturePickerPanel: View {
    let items: [FurnitureItem]
    @Binding var selectedItem: FurnitureItem?

    var body: some View {
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: 12) {
                ForEach(items) { item in
                    FurnitureChip(
                        item: item,
                        isSelected: selectedItem?.id == item.id
                    ) {
                        selectedItem = item
                    }
                }
            }
            .padding(.horizontal)
            .padding(.vertical, 12)
        }
        .background(.ultraThinMaterial)
    }
}

// MARK: - Furniture Chip
private struct FurnitureChip: View {
    let item: FurnitureItem
    let isSelected: Bool
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            VStack(spacing: 6) {
                Image(systemName: item.icon)
                    .font(.title2)
                    .foregroundStyle(isSelected ? .white : .indigo)
                Text(item.name)
                    .font(.caption.weight(.medium))
                    .foregroundStyle(isSelected ? .white : .primary)
            }
            .frame(width: 76, height: 76)
            .background(isSelected ? AnyShapeStyle(Color.indigo.gradient) : AnyShapeStyle(Color(.systemBackground)))
            .clipShape(RoundedRectangle(cornerRadius: 16))
            .shadow(color: .black.opacity(0.08), radius: 6, y: 2)
        }
        .buttonStyle(.plain)
        .animation(.easeInOut(duration: 0.2), value: isSelected)
    }
}

#Preview {
    ARFurniturePlacementView()
}
