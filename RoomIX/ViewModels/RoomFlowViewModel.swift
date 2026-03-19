import SwiftUI
import UIKit

/// Central view model for the room design flow.
/// Shared across Home → Upload → Personalization → Recommendations → AR/VR.
@MainActor
final class RoomFlowViewModel: ObservableObject {
    // MARK: - Room Image
    @Published var selectedImage: UIImage?
    @Published var isUsingDemo: Bool = false

    // MARK: - Analysis
    @Published var roomAnalysis: RoomAnalysis?
    @Published var isAnalyzing: Bool = false
    @Published var analysisError: String?

    // MARK: - Personalization
    @Published var selectedCulture: DesignCulture?
    @Published var selectedTheme: DesignTheme?

    // MARK: - Recommendations
    @Published var recommendations: AIRecommendations?
    @Published var isLoadingRecommendations: Bool = false
    @Published var recommendationsError: String?

    // MARK: - Scene
    @Published var roomScene: RoomScene?
    @Published var isGeneratingScene: Bool = false
    @Published var sceneError: String?

    // MARK: - Multi-Image Upload
    @Published var wallImages: [String: UIImage] = [:]  // "front", "left", "right", "back"
    @Published var wallAnalyses: [String: RoomAnalysis] = [:]
    @Published var isAnalyzingWalls: Bool = false
    @Published var wallAnalysisError: String?

    // MARK: - Image Picker
    @Published var showImagePicker: Bool = false
    @Published var imageSourceType: UIImagePickerController.SourceType = .photoLibrary
    @Published var imagePickerMessage: String?
    @Published private(set) var pendingPickerSource: UIImagePickerController.SourceType?

    // MARK: - Firebase
    private var uploadedImageURL: String?
    private var analysisDocId: String?
    private var activeTask: Task<Void, Never>?

    /// Stable session identifier for pushing context to the backend.
    let sessionId = "flow_\(UUID().uuidString.prefix(8))"

    var canProceedToPersonalization: Bool {
        selectedImage != nil && roomAnalysis != nil && !isAnalyzing
    }

    var canProceedToRecommendations: Bool {
        selectedCulture != nil && selectedTheme != nil
    }

    // MARK: - Actions

    func queueImagePicker(source: UIImagePickerController.SourceType) {
        pendingPickerSource = normalizedSourceType(for: source)
    }

    func presentQueuedPickerIfNeeded() {
        guard let source = pendingPickerSource else { return }
        pendingPickerSource = nil
        presentImagePicker(source: source)
    }

    func presentImagePicker(source: UIImagePickerController.SourceType) {
        imageSourceType = normalizedSourceType(for: source)
        showImagePicker = true
    }

    func analyzeRoom() async {
        guard let image = selectedImage else { return }
        roomAnalysis = nil
        analysisError = nil
        recommendations = nil
        recommendationsError = nil
        isAnalyzing = true

        let task = Task {
            defer { isAnalyzing = false }

            // Quick connectivity check first (5s timeout) so we fail fast
            let reachable = await APIService.shared.checkHealth()
            guard reachable else {
                analysisError = "Cannot reach backend at \(APIService.shared.baseURL). Make sure the server is running and your iPhone is on the same Wi-Fi as your Mac."
                return
            }

            do {
                // Upload image to Firebase Storage in background
                Task {
                    if let url = try? await FirebaseService.shared.uploadRoomImage(image) {
                        uploadedImageURL = url
                    }
                }

                let analysis = try await APIService.shared.analyzeRoom(image: image)
                roomAnalysis = analysis

                // Push analysis context to the agent session so chat is aware
                Task {
                    await APIService.shared.pushSessionContext(
                        sessionId: self.sessionId,
                        roomAnalysis: analysis
                    )
                }

                // Save analysis to Firestore
                Task {
                    let data: [String: Any] = [
                        "dimensions": analysis.dimensions,
                        "currentStyle": analysis.currentStyle,
                        "furniture": analysis.furniture,
                        "lighting": analysis.lighting,
                        "composition": analysis.composition
                    ]
                    analysisDocId = try? await FirebaseService.shared.saveRoomAnalysis(data, imageURL: uploadedImageURL)
                }
            } catch is CancellationError {
                analysisError = "Analysis was cancelled."
            } catch {
                analysisError = error.localizedDescription
            }
        }
        activeTask = task
        await task.value
    }

    func loadRecommendations() async {
        guard let analysis = roomAnalysis,
              let culture = selectedCulture,
              let theme = selectedTheme else { return }

        isLoadingRecommendations = true
        recommendationsError = nil

        let task = Task {
            defer { isLoadingRecommendations = false }

            // Quick connectivity check first
            let reachable = await APIService.shared.checkHealth()
            guard reachable else {
                recommendationsError = "Cannot reach backend at \(APIService.shared.baseURL). Make sure the server is running and your iPhone is on the same Wi-Fi as your Mac."
                return
            }

            // Save culture/theme to Firestore
            Task {
                try? await FirebaseService.shared.saveUserProfile(
                    culture: culture.displayName,
                    theme: theme.displayName
                )
            }

            do {
                let recs = try await APIService.shared.getRecommendations(
                    analysis: analysis,
                    culture: culture.displayName,
                    theme: theme.displayName
                )
                recommendations = recs

                // Push culture/theme/recs context to agent session
                Task {
                    await APIService.shared.pushSessionContext(
                        sessionId: self.sessionId,
                        culture: culture.displayName,
                        theme: theme.displayName
                    )
                }

                // Save recommendations to Firestore
                if let docId = analysisDocId {
                    Task {
                        let data: [String: Any] = [
                            "culture": culture.displayName,
                            "theme": theme.displayName,
                            "furnitureCount": recs.furniture.count,
                            "colorCount": recs.colors.count
                        ]
                        try? await FirebaseService.shared.saveRecommendations(data, analysisId: docId)
                    }
                }
            } catch is CancellationError {
                recommendationsError = "Request was cancelled."
            } catch {
                #if DEBUG
                print("[FlowVM] ❌ Recommendations error: \(error.localizedDescription)")
                #endif
                recommendationsError = error.localizedDescription
            }
        }
        activeTask = task
        await task.value
    }

    // MARK: - Scene Generation (single-image flow)

    /// After recommendations load, generate a RoomScene for VR preview.
    func generateSceneFromAnalysis() async {
        guard let analysis = roomAnalysis else { return }
        isGeneratingScene = true
        sceneError = nil

        do {
            let scene = try await APIService.shared.generateScene(
                analysis: analysis,
                culture: selectedCulture?.displayName ?? "modern",
                theme: selectedTheme?.displayName ?? "contemporary"
            )
            roomScene = scene
        } catch {
            sceneError = error.localizedDescription
        }
        isGeneratingScene = false
    }

    // MARK: - Multi-Image Wall-by-Wall

    func setWallImage(_ image: UIImage, for wall: String) {
        wallImages[wall] = image
    }

    func removeWallImage(for wall: String) {
        wallImages.removeValue(forKey: wall)
        wallAnalyses.removeValue(forKey: wall)
    }

    var wallLabels: [String] { ["front", "left", "right", "back"] }
    var uploadedWallCount: Int { wallImages.count }

    /// Analyze all wall images and generate a merged scene.
    func analyzeWallsAndGenerateScene() async {
        guard uploadedWallCount >= 2 else { return }
        isAnalyzingWalls = true
        wallAnalysisError = nil
        sceneError = nil
        roomScene = nil

        do {
            // Analyze each wall image
            for (label, image) in wallImages {
                if wallAnalyses[label] == nil {
                    let analysis = try await APIService.shared.analyzeRoom(image: image)
                    wallAnalyses[label] = analysis
                }
            }

            // Build ordered labels and analyses for the multi endpoint
            let orderedLabels = wallLabels.filter { wallAnalyses[$0] != nil }
            let orderedAnalyses = orderedLabels.compactMap { wallAnalyses[$0] }

            let scene = try await APIService.shared.generateSceneMulti(
                analyses: orderedAnalyses,
                wallLabels: orderedLabels,
                culture: selectedCulture?.displayName ?? "modern",
                theme: selectedTheme?.displayName ?? "contemporary"
            )
            roomScene = scene
        } catch {
            wallAnalysisError = error.localizedDescription
        }
        isAnalyzingWalls = false
    }

    /// Cancel any pending analysis or recommendation request.
    func cancelActiveRequest() {
        activeTask?.cancel()
        activeTask = nil
        isAnalyzing = false
        isLoadingRecommendations = false
    }

    // MARK: - Demo Mode

    static let demoImages: [(name: String, style: String, icon: String)] = [
        ("Copenhagen Suite", "Minimalist", "sofa.fill"),
        ("The Gatsby Hall", "Art Deco", "theatermasks.fill"),
        ("Aspen Retreat", "Rustic", "leaf.fill"),
    ]

    func startDemo(index: Int) {
        isUsingDemo = true
        let demoAnalyses: [RoomAnalysis] = [
            RoomAnalysis(dimensions: "4.2m × 3.8m", currentStyle: "Scandinavian", furniture: ["Sofa", "Coffee table", "Floor lamp", "Bookshelf"], lighting: "Two large windows, warm overhead", composition: "Open plan living with reading nook"),
            RoomAnalysis(dimensions: "5.5m × 6.0m", currentStyle: "Art Deco", furniture: ["Velvet sofa", "Grand table", "Chandelier", "Display cabinet"], lighting: "Chandelier, accent wall lights", composition: "Formal reception with centered seating"),
            RoomAnalysis(dimensions: "4.0m × 4.5m", currentStyle: "Rustic", furniture: ["Wooden bench", "Dining table", "Pendant light", "Plant shelf"], lighting: "Skylight, natural wood tones", composition: "Cozy cabin layout with dining focus"),
        ]
        let topColors: [UIColor] = [
            UIColor(red: 0.88, green: 0.90, blue: 0.92, alpha: 1),
            UIColor(red: 0.20, green: 0.18, blue: 0.22, alpha: 1),
            UIColor(red: 0.72, green: 0.66, blue: 0.58, alpha: 1),
        ]
        let bottomColors: [UIColor] = [
            UIColor(red: 0.78, green: 0.82, blue: 0.85, alpha: 1),
            UIColor(red: 0.12, green: 0.10, blue: 0.14, alpha: 1),
            UIColor(red: 0.56, green: 0.50, blue: 0.42, alpha: 1),
        ]
        let idx = index % demoAnalyses.count
        selectedImage = UIImage.gradientImage(
            topColor: topColors[idx],
            bottomColor: bottomColors[idx],
            size: CGSize(width: 800, height: 600)
        )
        roomAnalysis = demoAnalyses[idx]
    }

    func reset() {
        selectedImage = nil
        isUsingDemo = false
        roomAnalysis = nil
        isAnalyzing = false
        analysisError = nil
        selectedCulture = nil
        selectedTheme = nil
        recommendations = nil
        isLoadingRecommendations = false
        recommendationsError = nil
        roomScene = nil
        isGeneratingScene = false
        sceneError = nil
        wallImages = [:]
        wallAnalyses = [:]
        isAnalyzingWalls = false
        wallAnalysisError = nil
        showImagePicker = false
        imageSourceType = .photoLibrary
        imagePickerMessage = nil
        pendingPickerSource = nil
        uploadedImageURL = nil
        analysisDocId = nil
        activeTask?.cancel()
        activeTask = nil
    }

    private func normalizedSourceType(for requestedSource: UIImagePickerController.SourceType) -> UIImagePickerController.SourceType {
        guard requestedSource == .camera,
              !UIImagePickerController.isSourceTypeAvailable(.camera) else {
            return requestedSource
        }

        imagePickerMessage = "Camera isn’t available on this device, so RoomIX opened your photo library instead."
        return .photoLibrary
    }
}

// MARK: - UIImage helpers for demo
extension UIImage {
    static func solidColor(_ color: UIColor, size: CGSize) -> UIImage {
        let renderer = UIGraphicsImageRenderer(size: size)
        return renderer.image { ctx in
            color.setFill()
            ctx.fill(CGRect(origin: .zero, size: size))
        }
    }

    static func gradientImage(topColor: UIColor, bottomColor: UIColor, size: CGSize) -> UIImage {
        let renderer = UIGraphicsImageRenderer(size: size)
        return renderer.image { ctx in
            let colors = [topColor.cgColor, bottomColor.cgColor] as CFArray
            let colorSpace = CGColorSpaceCreateDeviceRGB()
            guard let gradient = CGGradient(colorsSpace: colorSpace, colors: colors, locations: [0, 1]) else {
                topColor.setFill()
                ctx.fill(CGRect(origin: .zero, size: size))
                return
            }
            ctx.cgContext.drawLinearGradient(
                gradient,
                start: .zero,
                end: CGPoint(x: 0, y: size.height),
                options: []
            )
        }
    }
}
