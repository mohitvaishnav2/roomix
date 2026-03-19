import SwiftUI

@MainActor
final class DesignViewModel: ObservableObject {
    @Published var selectedCulture: DesignCulture?
    @Published var selectedTheme: DesignTheme?
    @Published var recommendations: [Recommendation] = []
    @Published var isLoading: Bool = false
    @Published var errorMessage: String?

    /// Load recommendations using the provided room analysis, or fall back to a placeholder.
    func loadRecommendations(analysis: RoomAnalysis? = nil) async {
        guard let culture = selectedCulture,
              let theme = selectedTheme else {
            errorMessage = "Please select both a culture and a theme."
            return
        }

        isLoading = true
        errorMessage = nil
        defer { isLoading = false }

        let roomAnalysis = analysis ?? RoomAnalysis.placeholder

        do {
            let aiRecs = try await APIService.shared.getRecommendations(
                analysis: roomAnalysis,
                culture: culture.displayName,
                theme: theme.displayName
            )
            // Map AIRecommendations to the local Recommendation model
            var mapped: [Recommendation] = []
            for f in aiRecs.furniture {
                mapped.append(Recommendation(title: f.name, description: f.description, category: .furniture))
            }
            for c in aiRecs.colors {
                mapped.append(Recommendation(title: c.name, description: "\(c.hex) — \(c.usage)", category: .color))
            }
            for l in aiRecs.lighting {
                mapped.append(Recommendation(title: l.name, description: l.description, category: .lighting))
            }
            for t in aiRecs.layout {
                mapped.append(Recommendation(title: t.title, description: t.description, category: .layout))
            }
            recommendations = mapped
        } catch {
            errorMessage = error.localizedDescription
            #if DEBUG
            print("[DesignVM] ❌ Recommendation error: \(error.localizedDescription)")
            #endif
        }
    }
}
