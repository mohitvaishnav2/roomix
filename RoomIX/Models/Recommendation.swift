import Foundation

// MARK: - Recommendation Category
enum RecommendationCategory: String, Codable, CaseIterable {
    case furniture, color, lighting, decor, layout

    var displayName: String { rawValue.capitalized }

    var icon: String {
        switch self {
        case .furniture: return "sofa.fill"
        case .color:     return "paintpalette.fill"
        case .lighting:  return "lightbulb.fill"
        case .decor:     return "photo.artframe"
        case .layout:    return "square.grid.2x2.fill"
        }
    }
}

// MARK: - Recommendation
struct Recommendation: Identifiable, Codable {
    let id: UUID
    let title: String
    let description: String
    let category: RecommendationCategory

    init(
        id: UUID = UUID(),
        title: String,
        description: String,
        category: RecommendationCategory
    ) {
        self.id = id
        self.title = title
        self.description = description
        self.category = category
    }
}
