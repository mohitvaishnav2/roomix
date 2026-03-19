import SwiftUI

struct RoomUploadView: View {
    @EnvironmentObject private var appState: AppState
    @EnvironmentObject private var flowVM: RoomFlowViewModel
    @State private var showSourcePicker = false

    var body: some View {
        VStack(spacing: 0) {
            // MARK: Progress Indicator
            VStack(alignment: .leading, spacing: 12) {
                HStack {
                    Text("STEP 1 OF 3")
                        .font(.system(size: 10, weight: .medium))
                        .tracking(3)
                        .foregroundStyle(Color.rixOnSurfaceVariant.opacity(0.6))
                    Spacer()
                    Text("Room Upload")
                        .font(.system(size: 17, weight: .regular, design: .serif))
                        .foregroundStyle(Color.rixSecondary)
                }

                GeometryReader { geo in
                    ZStack(alignment: .leading) {
                        RoundedRectangle(cornerRadius: 4)
                            .fill(Color.rixSurfaceContainerHigh)
                            .frame(height: 4)
                        RoundedRectangle(cornerRadius: 4)
                            .fill(Color.rixSecondary)
                            .frame(width: geo.size.width * 0.33, height: 4)
                    }
                }
                .frame(height: 4)
            }
            .padding(.horizontal, 24)
            .padding(.top, 8)
            .padding(.bottom, 24)

            ScrollView(showsIndicators: false) {
                VStack(spacing: 28) {
                    // MARK: Upload Zone
                    Button {
                        showSourcePicker = true
                    } label: {
                        ZStack {
                            RoundedRectangle(cornerRadius: 22)
                                .fill(Color.rixSurfaceContainerLowest)
                                .frame(height: 260)
                                .overlay(
                                    RoundedRectangle(cornerRadius: 22)
                                        .strokeBorder(style: StrokeStyle(lineWidth: 1.5, dash: [8]))
                                        .foregroundStyle(Color.rixOutlineVariant.opacity(0.5))
                                )
                                .shadow(color: .black.opacity(0.04), radius: 20, y: 8)

                            if let image = flowVM.selectedImage {
                                Image(uiImage: image)
                                    .resizable()
                                    .scaledToFill()
                                    .frame(height: 260)
                                    .clipShape(RoundedRectangle(cornerRadius: 22))
                            } else {
                                VStack(spacing: 14) {
                                    Image(systemName: "camera.viewfinder")
                                        .font(.system(size: 60, weight: .light))
                                        .foregroundStyle(Color.rixPrimary.opacity(0.5))
                                    Text("Tap to upload your room photo")
                                        .font(.system(size: 15))
                                        .foregroundStyle(Color.rixOnSurfaceVariant)
                                }
                            }
                        }
                    }
                    .buttonStyle(.plain)
                    .padding(.horizontal, 24)

                    // MARK: Source Buttons
                    VStack(spacing: 12) {
                        PrimaryButton(title: "Choose from Photo Library", icon: "photo.on.rectangle") {
                            flowVM.presentImagePicker(source: .photoLibrary)
                        }
                        PrimaryButton(title: "Take a Photo", icon: "camera.fill", variant: .secondary) {
                            flowVM.presentImagePicker(source: .camera)
                        }
                    }
                    .padding(.horizontal, 24)

                    // MARK: Analysis Status
                    if flowVM.isAnalyzing {
                        VStack(spacing: 12) {
                            ProgressView()
                                .scaleEffect(1.2)
                            Text("Analyzing your room...")
                                .font(.system(size: 14))
                                .foregroundStyle(Color.rixOnSurfaceVariant)
                            Button {
                                flowVM.cancelActiveRequest()
                            } label: {
                                Text("Cancel")
                                    .font(.system(size: 13, weight: .medium))
                                    .foregroundStyle(Color.rixOnSurfaceVariant.opacity(0.7))
                            }
                        }
                        .padding(.top, 16)
                    }

                    if let error = flowVM.analysisError {
                        VStack(spacing: 10) {
                            Image(systemName: "exclamationmark.triangle")
                                .font(.system(size: 28))
                                .foregroundStyle(Color.rixError)
                            Text(error)
                                .font(.system(size: 14))
                                .foregroundStyle(Color.rixError)
                                .multilineTextAlignment(.center)
                            Button {
                                Task { await flowVM.analyzeRoom() }
                            } label: {
                                Text("Retry")
                                    .font(.system(size: 14, weight: .semibold))
                                    .foregroundStyle(Color.rixPrimary)
                            }
                        }
                        .padding(.horizontal, 24)
                    }

                    Spacer(minLength: 20)
                }
            }

            // MARK: Continue Button
            if flowVM.selectedImage != nil {
                Button {
                    appState.designPath.append(AppRoute.personalization)
                } label: {
                    HStack(spacing: 12) {
                        Text("CONTINUE")
                            .font(.system(size: 14, weight: .bold))
                            .tracking(3)
                        Image(systemName: "arrow.right")
                            .font(.system(size: 16, weight: .bold))
                    }
                    .frame(maxWidth: .infinity)
                    .padding(.vertical, 22)
                    .background(Color.rixPrimary)
                    .foregroundStyle(Color.rixOnPrimary)
                    .clipShape(Capsule())
                    .shadow(color: Color.rixPrimary.opacity(0.3), radius: 20, y: 10)
                }
                .disabled(!flowVM.canProceedToPersonalization)
                .opacity(flowVM.canProceedToPersonalization ? 1 : 0.5)
                .padding(.horizontal, 24)
                .padding(.bottom, 16)
                .transition(.move(edge: .bottom).combined(with: .opacity))
            }
        }
        .animation(.spring(response: 0.4), value: flowVM.selectedImage != nil)
        .background(Color.rixBackground)
        .navigationTitle("Upload Room")
        .navigationBarTitleDisplayMode(.inline)
        .confirmationDialog("Select Image Source", isPresented: $showSourcePicker) {
            Button("Photo Library") {
                flowVM.presentImagePicker(source: .photoLibrary)
            }
            Button("Camera") {
                flowVM.presentImagePicker(source: .camera)
            }
        }
        .sheet(isPresented: $flowVM.showImagePicker) {
            ImagePickerView(
                selectedImage: $flowVM.selectedImage,
                sourceType: flowVM.imageSourceType
            )
        }
        .alert(
            "Camera Unavailable",
            isPresented: Binding(
                get: { flowVM.imagePickerMessage != nil },
                set: { if !$0 { flowVM.imagePickerMessage = nil } }
            ),
            actions: {
                Button("OK", role: .cancel) {}
            },
            message: {
                Text(flowVM.imagePickerMessage ?? "")
            }
        )
        .onAppear {
            flowVM.presentQueuedPickerIfNeeded()
        }
        .onChange(of: flowVM.selectedImage) { _, newImage in
            if newImage != nil && !flowVM.isUsingDemo {
                Task { await flowVM.analyzeRoom() }
            }
        }
    }
}

#Preview {
    NavigationStack {
        RoomUploadView()
    }
    .environmentObject(AppState())
    .environmentObject(RoomFlowViewModel())
}
