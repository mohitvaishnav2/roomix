import SwiftUI

/// Wall-by-wall image upload for multi-image scene generation.
struct MultiImageUploadView: View {
    @EnvironmentObject private var appState: AppState
    @EnvironmentObject private var flowVM: RoomFlowViewModel
    @State private var activeWall: String?
    @State private var showPicker = false

    var body: some View {
        VStack(spacing: 0) {
            // Header
            VStack(alignment: .leading, spacing: 12) {
                HStack {
                    Text("MULTI-IMAGE MODE")
                        .font(.system(size: 10, weight: .medium))
                        .tracking(3)
                        .foregroundStyle(Color.rixOnSurfaceVariant.opacity(0.6))
                    Spacer()
                    Text("\(flowVM.uploadedWallCount) / 4 walls")
                        .font(.system(size: 14, weight: .medium))
                        .foregroundStyle(Color.rixSecondary)
                }

                GeometryReader { geo in
                    ZStack(alignment: .leading) {
                        RoundedRectangle(cornerRadius: 4)
                            .fill(Color.rixSurfaceContainerHigh)
                            .frame(height: 4)
                        RoundedRectangle(cornerRadius: 4)
                            .fill(Color.rixSecondary)
                            .frame(width: geo.size.width * CGFloat(flowVM.uploadedWallCount) / 4.0, height: 4)
                    }
                }
                .frame(height: 4)
            }
            .padding(.horizontal, 24)
            .padding(.top, 8)
            .padding(.bottom, 24)

            ScrollView(showsIndicators: false) {
                VStack(spacing: 16) {
                    Text("Upload photos of each wall to create an accurate 3D room.")
                        .font(.system(size: 14))
                        .foregroundStyle(Color.rixOnSurfaceVariant)
                        .multilineTextAlignment(.center)
                        .padding(.horizontal, 24)

                    // Wall slots
                    LazyVGrid(columns: [GridItem(.flexible()), GridItem(.flexible())], spacing: 16) {
                        ForEach(flowVM.wallLabels, id: \.self) { wall in
                            wallCard(for: wall)
                        }
                    }
                    .padding(.horizontal, 24)

                    // Status
                    if flowVM.isAnalyzingWalls {
                        VStack(spacing: 12) {
                            ProgressView()
                                .scaleEffect(1.2)
                            Text("Analyzing walls and generating scene...")
                                .font(.system(size: 14))
                                .foregroundStyle(Color.rixOnSurfaceVariant)
                        }
                        .padding(.top, 16)
                    }

                    if let error = flowVM.wallAnalysisError ?? flowVM.sceneError {
                        VStack(spacing: 10) {
                            Image(systemName: "exclamationmark.triangle")
                                .font(.system(size: 28))
                                .foregroundStyle(Color.rixError)
                            Text(error)
                                .font(.system(size: 14))
                                .foregroundStyle(Color.rixError)
                                .multilineTextAlignment(.center)
                        }
                        .padding(.horizontal, 24)
                    }

                    Spacer(minLength: 40)
                }
            }

            // Generate button
            if flowVM.uploadedWallCount >= 2 {
                Button {
                    Task {
                        await flowVM.analyzeWallsAndGenerateScene()
                        if flowVM.roomScene != nil {
                            appState.designPath.append(AppRoute.vrPreview)
                        }
                    }
                } label: {
                    HStack(spacing: 12) {
                        if flowVM.isAnalyzingWalls {
                            ProgressView()
                                .tint(Color.rixOnPrimary)
                        }
                        Text("GENERATE 3D ROOM")
                            .font(.system(size: 14, weight: .bold))
                            .tracking(3)
                        Image(systemName: "cube.transparent")
                            .font(.system(size: 16, weight: .bold))
                    }
                    .frame(maxWidth: .infinity)
                    .padding(.vertical, 22)
                    .background(Color.rixPrimary)
                    .foregroundStyle(Color.rixOnPrimary)
                    .clipShape(Capsule())
                    .shadow(color: Color.rixPrimary.opacity(0.3), radius: 20, y: 10)
                }
                .disabled(flowVM.isAnalyzingWalls)
                .opacity(flowVM.isAnalyzingWalls ? 0.7 : 1)
                .padding(.horizontal, 24)
                .padding(.bottom, 16)
                .transition(.move(edge: .bottom).combined(with: .opacity))
            }
        }
        .animation(.spring(response: 0.4), value: flowVM.uploadedWallCount)
        .background(Color.rixBackground)
        .navigationTitle("Multi-Image Upload")
        .navigationBarTitleDisplayMode(.inline)
        .sheet(isPresented: $showPicker) {
            ImagePickerView(
                selectedImage: Binding(
                    get: { nil },
                    set: { img in
                        if let img, let wall = activeWall {
                            flowVM.setWallImage(img, for: wall)
                        }
                    }
                ),
                sourceType: .photoLibrary
            )
        }
    }

    @ViewBuilder
    private func wallCard(for wall: String) -> some View {
        let hasImage = flowVM.wallImages[wall] != nil
        let hasAnalysis = flowVM.wallAnalyses[wall] != nil

        Button {
            activeWall = wall
            showPicker = true
        } label: {
            VStack(spacing: 8) {
                ZStack {
                    RoundedRectangle(cornerRadius: 16)
                        .fill(Color.rixSurfaceContainerLowest)
                        .frame(height: 120)
                        .overlay(
                            RoundedRectangle(cornerRadius: 16)
                                .strokeBorder(
                                    hasImage ? Color.rixSecondary : Color.rixOutlineVariant.opacity(0.4),
                                    style: hasImage ? StrokeStyle(lineWidth: 2) : StrokeStyle(lineWidth: 1.5, dash: [6])
                                )
                        )

                    if let image = flowVM.wallImages[wall] {
                        Image(uiImage: image)
                            .resizable()
                            .scaledToFill()
                            .frame(height: 120)
                            .clipShape(RoundedRectangle(cornerRadius: 16))

                        // Analysis badge
                        if hasAnalysis {
                            VStack {
                                HStack {
                                    Spacer()
                                    Image(systemName: "checkmark.circle.fill")
                                        .font(.system(size: 20))
                                        .foregroundStyle(.green)
                                        .background(Circle().fill(.white).padding(-2))
                                }
                                Spacer()
                            }
                            .padding(8)
                        }
                    } else {
                        VStack(spacing: 6) {
                            Image(systemName: wallIcon(for: wall))
                                .font(.system(size: 28, weight: .light))
                                .foregroundStyle(Color.rixPrimary.opacity(0.5))
                            Text("Tap to add")
                                .font(.system(size: 11))
                                .foregroundStyle(Color.rixOnSurfaceVariant.opacity(0.6))
                        }
                    }
                }

                Text(wall.capitalized + " Wall")
                    .font(.system(size: 13, weight: .medium))
                    .foregroundStyle(hasImage ? Color.rixOnSurface : Color.rixOnSurfaceVariant)
            }
        }
        .buttonStyle(.plain)
        .contextMenu {
            if hasImage {
                Button(role: .destructive) {
                    flowVM.removeWallImage(for: wall)
                } label: {
                    Label("Remove", systemImage: "trash")
                }
            }
        }
    }

    private func wallIcon(for wall: String) -> String {
        switch wall {
        case "front": return "rectangle.portrait"
        case "left": return "rectangle.portrait.rotate"
        case "right": return "rectangle.portrait.rotate"
        case "back": return "rectangle.portrait.bottomhalf.filled"
        default: return "rectangle"
        }
    }
}

#Preview {
    NavigationStack {
        MultiImageUploadView()
    }
    .environmentObject(AppState())
    .environmentObject(RoomFlowViewModel())
}
