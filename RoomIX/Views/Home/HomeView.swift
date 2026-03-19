import SwiftUI

struct HomeView: View {
    @EnvironmentObject private var appState: AppState
    @EnvironmentObject private var flowVM: RoomFlowViewModel

    var body: some View {
        ScrollView(showsIndicators: false) {
            VStack(alignment: .leading, spacing: 0) {

                // MARK: Welcome Section
                VStack(alignment: .leading, spacing: 8) {
                    Text("WORKSPACE")
                        .font(.system(size: 10, weight: .bold))
                        .tracking(3)
                        .foregroundStyle(Color.rixSecondary)

                    Text("Good Morning,\nDesigner")
                        .font(.system(size: 38, weight: .bold, design: .serif))
                        .foregroundStyle(Color.rixPrimary)

                    Text("Ready to transform a space? Start by capturing your canvas.")
                        .font(.system(size: 17))
                        .foregroundStyle(Color.rixOnSurfaceVariant)
                        .lineSpacing(4)
                        .padding(.top, 4)
                }
                .padding(.horizontal, 24)
                .padding(.top, 8)
                .padding(.bottom, 32)

                // MARK: Upload Card
                VStack(spacing: 0) {
                    ZStack {
                        RoundedRectangle(cornerRadius: 20)
                            .fill(Color.rixSurfaceContainerLowest)
                            .shadow(color: .black.opacity(0.06), radius: 40, y: 10)

                        RoundedRectangle(cornerRadius: 20)
                            .strokeBorder(style: StrokeStyle(lineWidth: 1, dash: [8]))
                            .foregroundStyle(Color.rixOutlineVariant.opacity(0.5))

                        LinearGradient(
                            colors: [Color.rixBackground.opacity(0.4), .clear],
                            startPoint: .topLeading,
                            endPoint: .bottomTrailing
                        )
                        .clipShape(RoundedRectangle(cornerRadius: 20))

                        VStack(spacing: 16) {
                            ZStack {
                                Circle()
                                    .fill(Color.rixSurfaceContainerLow)
                                    .frame(width: 96, height: 96)

                                Image(systemName: "camera")
                                    .font(.system(size: 40, weight: .light))
                                    .foregroundStyle(Color.rixPrimary.opacity(0.8))
                            }

                            Text("Upload Room Scene")
                                .font(.system(size: 22, weight: .bold, design: .serif))
                                .foregroundStyle(Color.rixPrimary)

                            Text("Scan your room to begin the\nAI-driven architectural redesign.")
                                .font(.system(size: 15))
                                .foregroundStyle(Color.rixOnSurfaceVariant)
                                .multilineTextAlignment(.center)
                                .lineSpacing(3)

                            HStack(spacing: 12) {
                                Button {
                                    openUpload(using: .camera)
                                } label: {
                                    HStack(spacing: 8) {
                                        Image(systemName: "camera.fill")
                                            .font(.system(size: 16))
                                        Text("Take Photo")
                                            .font(.system(size: 15, weight: .medium))
                                    }
                                    .frame(maxWidth: .infinity)
                                    .padding(.vertical, 16)
                                    .background(Color.rixPrimary)
                                    .foregroundStyle(Color.rixOnPrimary)
                                    .clipShape(Capsule())
                                }

                                Button {
                                    openUpload(using: .photoLibrary)
                                } label: {
                                    HStack(spacing: 8) {
                                        Image(systemName: "photo.on.rectangle")
                                            .font(.system(size: 16))
                                        Text("Gallery")
                                            .font(.system(size: 15, weight: .medium))
                                    }
                                    .frame(maxWidth: .infinity)
                                    .padding(.vertical, 16)
                                    .background(Color.rixTertiaryFixed)
                                    .foregroundStyle(Color.rixTertiary)
                                    .clipShape(Capsule())
                                }
                            }

                            // Multi-image wall-by-wall mode
                            Button {
                                flowVM.reset()
                                appState.designPath = NavigationPath()
                                appState.designPath.append(AppRoute.multiImageUpload)
                                appState.selectedTab = .design
                            } label: {
                                HStack(spacing: 8) {
                                    Image(systemName: "rectangle.3.group")
                                        .font(.system(size: 14))
                                    Text("Multi-Image (Wall by Wall)")
                                        .font(.system(size: 13, weight: .medium))
                                }
                                .frame(maxWidth: .infinity)
                                .padding(.vertical, 12)
                                .background(Color.rixSurfaceContainerHigh)
                                .foregroundStyle(Color.rixOnSurfaceVariant)
                                .clipShape(Capsule())
                                .overlay(
                                    Capsule().stroke(Color.rixOutlineVariant.opacity(0.3), lineWidth: 1)
                                )
                            }

                            .padding(.top, 8)
                        }
                        .padding(32)
                    }
                }
                .padding(.horizontal, 24)
                .padding(.bottom, 40)

                // MARK: Sample Rooms
                VStack(alignment: .leading, spacing: 20) {
                    HStack {
                        VStack(alignment: .leading, spacing: 4) {
                            Text("Sample Rooms")
                                .font(.system(size: 22, weight: .bold, design: .serif))
                                .foregroundStyle(Color.rixPrimary)

                            Text("Don't have a photo? Try one of ours.")
                                .font(.system(size: 14))
                                .foregroundStyle(Color.rixOnSurfaceVariant)
                        }

                        Spacer()
                    }
                    .padding(.horizontal, 24)

                    ScrollView(.horizontal, showsIndicators: false) {
                        HStack(spacing: 20) {
                            ForEach(Array(RoomFlowViewModel.demoImages.enumerated()), id: \.offset) { index, demo in
                                SampleRoomCard(
                                    name: demo.name,
                                    style: demo.style,
                                    icon: demo.icon,
                                    offset: index == 1 ? 32 : 0
                                ) {
                                    flowVM.startDemo(index: index)
                                    appState.designPath = NavigationPath()
                                    appState.designPath.append(AppRoute.personalization)
                                    appState.selectedTab = .design
                                }
                            }
                        }
                        .padding(.horizontal, 24)
                        .padding(.bottom, 16)
                    }
                }
                .padding(.bottom, 40)
            }
        }
        .background(Color.rixBackground)
    }

    private func openUpload(using source: UIImagePickerController.SourceType) {
        flowVM.reset()
        appState.designPath = NavigationPath()
        flowVM.queueImagePicker(source: source)
        appState.selectedTab = .design
    }
}

// MARK: - Sample Room Card
private struct SampleRoomCard: View {
    let name: String
    let style: String
    let icon: String
    let offset: CGFloat
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            VStack(spacing: 0) {
                ZStack(alignment: .bottom) {
                    RoundedRectangle(cornerRadius: 16)
                        .fill(Color.rixSurfaceContainerHigh)
                        .frame(width: 240, height: 320)
                        .overlay {
                            Image(systemName: icon)
                                .font(.system(size: 60))
                                .foregroundStyle(Color.rixPrimary.opacity(0.1))
                        }

                    VStack(alignment: .leading, spacing: 4) {
                        Text(style.uppercased())
                            .font(.system(size: 10, weight: .bold))
                            .tracking(2)
                            .padding(.horizontal, 10)
                            .padding(.vertical, 4)
                            .background(Color.rixSecondaryFixed.opacity(0.9))
                            .foregroundStyle(Color(hex: 0x241A00))
                            .clipShape(Capsule())

                        Text(name)
                            .font(.system(size: 20, weight: .bold, design: .serif))
                            .foregroundStyle(.white)
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(20)
                    .background(
                        LinearGradient(
                            colors: [Color.rixPrimary.opacity(0.6), .clear],
                            startPoint: .bottom,
                            endPoint: .top
                        )
                    )
                }
                .clipShape(RoundedRectangle(cornerRadius: 16))
            }
            .offset(y: offset)
        }
        .buttonStyle(.plain)
    }
}

#Preview {
    NavigationStack {
        HomeView()
    }
    .environmentObject(AppState())
    .environmentObject(RoomFlowViewModel())
}
