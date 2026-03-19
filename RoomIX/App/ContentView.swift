import SwiftUI

struct ContentView: View {
    @EnvironmentObject private var appState: AppState

    var body: some View {
        TabView(selection: $appState.selectedTab) {

            // MARK: Home Tab
            NavigationStack {
                HomeView()
            }
            .tabItem { Label("Home", systemImage: "house.fill") }
            .tag(AppTab.home)

            // MARK: Design Tab  (multi-step upload → theme → recommendations)
            NavigationStack(path: $appState.designPath) {
                RoomUploadView()
                    .navigationDestination(for: AppRoute.self) { route in
                        switch route {
                        case .upload:
                            RoomUploadView()
                        case .personalization:
                            CultureThemeView()
                        case .recommendations:
                            DesignRecommendationsView()
                        case .arView:
                            ARFurniturePlacementView()
                        case .vrPreview:
                            VRPreviewView(externalScene: nil)
                        case .multiImageUpload:
                            MultiImageUploadView()
                        }
                    }
            }
            .tabItem { Label("Design", systemImage: "photo.badge.plus") }
            .tag(AppTab.design)

            // MARK: AR Tab
            NavigationStack {
                ARFurniturePlacementView()
            }
            .tabItem { Label("AR", systemImage: "arkit") }
            .tag(AppTab.ar)

            // MARK: Chat Tab
            NavigationStack {
                ChatbotView()
            }
            .tabItem { Label("Chat", systemImage: "bubble.left.and.bubble.right.fill") }
            .tag(AppTab.profile)
        }
    }
}

#Preview {
    ContentView()
        .environmentObject(AppState())
}
