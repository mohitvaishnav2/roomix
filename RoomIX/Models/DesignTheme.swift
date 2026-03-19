import Foundation

// MARK: - Design Culture
enum DesignCulture: String, CaseIterable, Identifiable, Codable {
    case indianTraditional, japanese, arabic, mediterranean, scandinavian, african, westernModern

    var id: String { rawValue }

    var displayName: String {
        switch self {
        case .indianTraditional: return "Indian Traditional"
        case .japanese:          return "Japanese"
        case .arabic:            return "Arabic"
        case .mediterranean:     return "Mediterranean"
        case .scandinavian:      return "Scandinavian"
        case .african:           return "African"
        case .westernModern:     return "Western Modern"
        }
    }

    var icon: String {
        switch self {
        case .indianTraditional: return "flame.fill"
        case .japanese:          return "leaf.fill"
        case .arabic:            return "star.fill"
        case .mediterranean:     return "sun.max.fill"
        case .scandinavian:      return "mountain.2.fill"
        case .african:           return "globe.africa.fill"
        case .westernModern:     return "building.fill"
        }
    }
}

// MARK: - Design Theme
enum DesignTheme: String, CaseIterable, Identifiable, Codable {
    case genZ, royal, classic, minimal

    var id: String { rawValue }

    var displayName: String {
        switch self {
        case .genZ:    return "Gen Z"
        case .royal:   return "Royal"
        case .classic: return "Classic"
        case .minimal: return "Minimal"
        }
    }

    var icon: String {
        switch self {
        case .genZ:    return "sparkles"
        case .royal:   return "crown.fill"
        case .classic: return "building.columns.fill"
        case .minimal: return "square.3.layers.3d"
        }
    }

    var subtitle: String {
        switch self {
        case .genZ:    return "Bold • Eclectic • Digital"
        case .royal:   return "Opulent • Rich • Heritage"
        case .classic: return "Timeless • Refined • Elegant"
        case .minimal: return "Clean • Purposeful • Airy"
        }
    }
}
