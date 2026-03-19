import SwiftUI

// MARK: - App Phase
enum AppPhase: Equatable {
    case splash, welcome, main
}

// MARK: - Tab
enum AppTab: String, CaseIterable {
    case home, design, ar, profile

    var icon: String {
        switch self {
        case .home:    return "house.fill"
        case .design:  return "paintbrush.fill"
        case .ar:      return "arkit"
        case .profile: return "person.fill"
        }
    }

    var label: String {
        switch self {
        case .home:    return "HOME"
        case .design:  return "DESIGN"
        case .ar:      return "AR/VR"
        case .profile: return "PROFILE"
        }
    }
}

// MARK: - Navigation Route
enum AppRoute: Hashable {
    case upload
    case personalization
    case recommendations
    case arView
    case vrPreview
    case multiImageUpload
}

// MARK: - App State
@MainActor
final class AppState: ObservableObject {
    @Published var phase: AppPhase = .splash
    @Published var selectedTab: AppTab = .home
    @Published var designPath = NavigationPath()
    @Published var showChat: Bool = false
    @Published var userId: String?
}
