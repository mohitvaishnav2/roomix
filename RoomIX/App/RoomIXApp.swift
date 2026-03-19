import SwiftUI
import FirebaseCore

class AppDelegate: NSObject, UIApplicationDelegate {
    func application(
        _ application: UIApplication,
        didFinishLaunchingWithOptions launchOptions: [UIApplication.LaunchOptionsKey: Any]? = nil
    ) -> Bool {
        FirebaseApp.configure()
        return true
    }
}

@main
struct RoomIXApp: App {
    @UIApplicationDelegateAdaptor(AppDelegate.self) var delegate
    @StateObject private var appState = AppState()
    @StateObject private var flowVM = RoomFlowViewModel()
    @StateObject private var firebaseService = FirebaseService.shared

    var body: some Scene {
        WindowGroup {
            ZStack {
                switch appState.phase {
                case .splash:
                    SplashView {
                        withAnimation(.easeInOut(duration: 0.5)) {
                            appState.phase = .welcome
                        }
                    }
                    .transition(.opacity)

                case .welcome:
                    WelcomeView {
                        withAnimation(.easeInOut(duration: 0.5)) {
                            appState.phase = .main
                        }
                    }
                    .transition(.opacity)

                case .main:
                    MainTabView()
                        .environmentObject(appState)
                        .environmentObject(flowVM)
                        .environmentObject(firebaseService)
                        .transition(.opacity)
                }
            }
            .animation(.easeInOut(duration: 0.5), value: appState.phase)
            .task {
                do {
                    try await firebaseService.signInAnonymously()
                    appState.userId = firebaseService.userId
                } catch {
                    print("Firebase auth error: \(error.localizedDescription)")
                }
            }
        }
    }
}
