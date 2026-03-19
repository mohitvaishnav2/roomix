import SwiftUI

struct MainTabView: View {
    @EnvironmentObject private var appState: AppState
    @EnvironmentObject private var flowVM: RoomFlowViewModel

    var body: some View {
        ZStack(alignment: .bottom) {
            // Content
            Group {
                switch appState.selectedTab {
                case .home:
                    NavigationStack {
                        HomeView()
                            .toolbar { mainToolbar }
                    }
                case .design:
                    NavigationStack(path: $appState.designPath) {
                        RoomUploadView()
                            .toolbar { mainToolbar }
                            .navigationDestination(for: AppRoute.self) { route in
                                switch route {
                                case .upload:
                                    RoomUploadView()
                                case .personalization:
                                    SelectStyleView()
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
                case .ar:
                    NavigationStack {
                        ARFurniturePlacementView()
                            .toolbar { mainToolbar }
                    }
                case .profile:
                    NavigationStack {
                        ProfileView()
                            .toolbar { mainToolbar }
                    }
                }
            }
            .padding(.bottom, 80)

            // Bottom Nav Bar
            FloatingBottomBar(selectedTab: $appState.selectedTab)
        }
        .ignoresSafeArea(.keyboard, edges: .bottom)
        .sheet(isPresented: $appState.showChat) {
            NavigationStack {
                AIChatView()
                    .navigationTitle("AI Chat")
                    .navigationBarTitleDisplayMode(.inline)
                    .toolbar {
                        ToolbarItem(placement: .navigationBarTrailing) {
                            Button("Done") { appState.showChat = false }
                        }
                    }
            }
        }
    }

    @ToolbarContentBuilder
    private var mainToolbar: some ToolbarContent {
        ToolbarItem(placement: .navigationBarLeading) {
            Text("RoomIX")
                .font(.system(size: 22, weight: .bold, design: .serif))
                .foregroundStyle(Color.rixPrimary)
        }
        ToolbarItem(placement: .navigationBarTrailing) {
            HStack(spacing: 12) {
                Button {
                    appState.showChat = true
                } label: {
                    Image(systemName: "bubble.left.and.bubble.right.fill")
                        .font(.system(size: 16))
                        .foregroundStyle(Color.rixSecondary)
                }
                Circle()
                    .fill(Color.rixSurfaceContainerHigh)
                    .frame(width: 36, height: 36)
                    .overlay {
                        Image(systemName: "person.fill")
                            .font(.system(size: 14))
                            .foregroundStyle(Color.rixOnSurfaceVariant)
                    }
            }
        }
    }
}

// MARK: - Floating Bottom Bar
private struct FloatingBottomBar: View {
    @Binding var selectedTab: AppTab

    var body: some View {
        HStack(spacing: 0) {
            ForEach(AppTab.allCases, id: \.self) { tab in
                Button {
                    withAnimation(.easeInOut(duration: 0.2)) {
                        selectedTab = tab
                    }
                } label: {
                    VStack(spacing: 4) {
                        Image(systemName: tab.icon)
                            .font(.system(size: 20))
                            .symbolVariant(selectedTab == tab ? .fill : .none)

                        Text(tab.label)
                            .font(.system(size: 9, weight: .medium))
                            .tracking(2)
                    }
                    .foregroundStyle(
                        selectedTab == tab
                            ? Color.rixPrimary
                            : Color.rixPrimary.opacity(0.35)
                    )
                    .padding(.vertical, 10)
                    .padding(.horizontal, 16)
                    .background(
                        selectedTab == tab
                            ? Color.rixSurfaceContainerLow.opacity(0.5)
                            : Color.clear
                    )
                    .clipShape(Capsule())
                }
                .buttonStyle(.plain)

                if tab != AppTab.allCases.last {
                    Spacer()
                }
            }
        }
        .padding(.horizontal, 16)
        .padding(.vertical, 10)
        .frame(maxWidth: .infinity)
        .background(
            Color.rixBackground.opacity(0.7)
                .background(.ultraThinMaterial)
        )
        .clipShape(Capsule())
        .shadow(color: .black.opacity(0.06), radius: 20, y: 4)
        .padding(.horizontal, 24)
        .padding(.bottom, 20)
    }
}

#Preview {
    MainTabView()
        .environmentObject(AppState())
        .environmentObject(RoomFlowViewModel())
}
