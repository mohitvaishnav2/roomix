import SwiftUI

struct DesignRecommendationsView: View {
    @EnvironmentObject private var appState: AppState
    @EnvironmentObject private var flowVM: RoomFlowViewModel

    var body: some View {
        VStack(spacing: 0) {
            // MARK: Progress Indicator
            VStack(alignment: .leading, spacing: 12) {
                HStack {
                    Text("STEP 3 OF 3")
                        .font(.system(size: 10, weight: .medium))
                        .tracking(3)
                        .foregroundStyle(Color.rixOnSurfaceVariant.opacity(0.6))
                    Spacer()
                    Text("Recommendations")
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
                            .frame(width: geo.size.width, height: 4)
                    }
                }
                .frame(height: 4)
            }
            .padding(.horizontal, 24)
            .padding(.top, 8)
            .padding(.bottom, 24)

            if flowVM.isLoadingRecommendations {
                Spacer()
                VStack(spacing: 16) {
                    ProgressView()
                        .scaleEffect(1.4)
                    Text("Generating your recommendations…")
                        .font(.system(size: 15))
                        .foregroundStyle(Color.rixOnSurfaceVariant)
                    Button {
                        flowVM.cancelActiveRequest()
                    } label: {
                        Text("Cancel")
                            .font(.system(size: 13, weight: .medium))
                            .foregroundStyle(Color.rixOnSurfaceVariant.opacity(0.7))
                    }
                }
                Spacer()
            } else if let error = flowVM.recommendationsError {
                Spacer()
                VStack(spacing: 16) {
                    Image(systemName: "exclamationmark.triangle")
                        .font(.system(size: 40))
                        .foregroundStyle(Color.rixError)
                    Text(error)
                        .font(.system(size: 14))
                        .foregroundStyle(Color.rixOnSurfaceVariant)
                        .multilineTextAlignment(.center)
                    Button("Retry") {
                        Task { await flowVM.loadRecommendations() }
                    }
                    .font(.system(size: 14, weight: .bold))
                    .foregroundStyle(Color.rixSecondary)
                }
                .padding(.horizontal, 32)
                Spacer()
            } else if let recs = flowVM.recommendations {
                ScrollView(showsIndicators: false) {
                    VStack(alignment: .leading, spacing: 32) {

                        // MARK: Furniture
                        if !recs.furniture.isEmpty {
                            SectionHeader(title: "Furniture", icon: "sofa.fill")
                            ForEach(recs.furniture) { item in
                                RecCard(title: item.name, content: item.description, detail: item.reason)
                            }
                        }

                        // MARK: Colors
                        if !recs.colors.isEmpty {
                            SectionHeader(title: "Color Palette", icon: "paintpalette.fill")
                            ScrollView(.horizontal, showsIndicators: false) {
                                HStack(spacing: 14) {
                                    ForEach(recs.colors) { color in
                                        ColorChip(color: color)
                                    }
                                }
                            }
                        }

                        // MARK: Lighting
                        if !recs.lighting.isEmpty {
                            SectionHeader(title: "Lighting", icon: "lightbulb.fill")
                            ForEach(recs.lighting) { item in
                                RecCard(title: item.name, content: item.description, detail: nil)
                            }
                        }

                        // MARK: Layout
                        if !recs.layout.isEmpty {
                            SectionHeader(title: "Layout Tips", icon: "square.grid.2x2.fill")
                            ForEach(recs.layout) { tip in
                                RecCard(title: tip.title, content: tip.description, detail: nil)
                            }
                        }

                        // MARK: CTA — View in AR
                        Button {
                            appState.designPath.append(AppRoute.arView)
                        } label: {
                            HStack(spacing: 12) {
                                Image(systemName: "arkit")
                                    .font(.system(size: 18, weight: .bold))
                                Text("VIEW IN AR")
                                    .font(.system(size: 14, weight: .bold))
                                    .tracking(3)
                            }
                            .frame(maxWidth: .infinity)
                            .padding(.vertical, 22)
                            .background(Color.rixPrimary)
                            .foregroundStyle(Color.rixOnPrimary)
                            .clipShape(Capsule())
                            .shadow(color: Color.rixPrimary.opacity(0.3), radius: 20, y: 10)
                        }
                        .padding(.top, 8)

                        // MARK: CTA — View in VR (with scene generation)
                        Button {
                            Task {
                                await flowVM.generateSceneFromAnalysis()
                                appState.designPath.append(AppRoute.vrPreview)
                            }
                        } label: {
                            HStack(spacing: 12) {
                                if flowVM.isGeneratingScene {
                                    ProgressView()
                                        .tint(Color.rixPrimary)
                                }
                                Image(systemName: "cube.transparent")
                                    .font(.system(size: 18, weight: .bold))
                                Text("VIEW IN VR")
                                    .font(.system(size: 14, weight: .bold))
                                    .tracking(3)
                            }
                            .frame(maxWidth: .infinity)
                            .padding(.vertical, 22)
                            .background(Color.rixSurfaceContainerLowest)
                            .foregroundStyle(Color.rixPrimary)
                            .clipShape(Capsule())
                            .overlay(
                                Capsule().stroke(Color.rixPrimary, lineWidth: 1.5)
                            )
                        }
                        .disabled(flowVM.isGeneratingScene)
                    }
                    .padding(.horizontal, 24)
                    .padding(.bottom, 40)
                }
            } else {
                Spacer()
                Text("No recommendations yet.")
                    .font(.system(size: 15))
                    .foregroundStyle(Color.rixOnSurfaceVariant)
                Spacer()
            }
        }
        .background(Color.rixBackground)
        .navigationTitle("Recommendations")
        .navigationBarTitleDisplayMode(.inline)
        .task {
            if flowVM.recommendations == nil && !flowVM.isLoadingRecommendations {
                await flowVM.loadRecommendations()
            }
        }
    }
}

// MARK: - Section Header
private struct SectionHeader: View {
    let title: String
    let icon: String

    var body: some View {
        HStack(spacing: 8) {
            Image(systemName: icon)
                .font(.system(size: 14, weight: .bold))
                .foregroundStyle(Color.rixSecondary)
            Text(title.uppercased())
                .font(.system(size: 12, weight: .bold))
                .tracking(2)
                .foregroundStyle(Color.rixSecondary)
        }
    }
}

// MARK: - Recommendation Card
private struct RecCard: View {
    let title: String
    let content: String
    let detail: String?

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            Text(title)
                .font(.system(size: 18, weight: .bold, design: .serif))
                .foregroundStyle(Color.rixPrimary)

            Text(content)
                .font(.system(size: 14))
                .foregroundStyle(Color.rixOnSurfaceVariant)
                .lineSpacing(3)

            if let detail {
                Text(detail)
                    .font(.system(size: 13, weight: .medium))
                    .foregroundStyle(Color.rixSecondary)
                    .padding(.top, 2)
            }
        }
        .padding(20)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Color.rixSurfaceContainerLowest)
        .clipShape(RoundedRectangle(cornerRadius: 16))
        .shadow(color: .black.opacity(0.04), radius: 12, y: 4)
    }
}

// MARK: - Color Chip
private struct ColorChip: View {
    let color: ColorRecommendation

    var body: some View {
        VStack(spacing: 10) {
            RoundedRectangle(cornerRadius: 12)
                .fill(Color(hex: hexToUInt(color.hex)))
                .frame(width: 72, height: 72)
                .shadow(color: .black.opacity(0.08), radius: 8, y: 2)

            Text(color.name)
                .font(.system(size: 12, weight: .bold))
                .foregroundStyle(Color.rixPrimary)

            Text(color.usage)
                .font(.system(size: 10))
                .foregroundStyle(Color.rixOnSurfaceVariant)
                .multilineTextAlignment(.center)
                .frame(width: 80)
        }
    }

    private func hexToUInt(_ hex: String) -> UInt {
        var hexSanitized = hex.trimmingCharacters(in: .whitespacesAndNewlines)
        if hexSanitized.hasPrefix("#") { hexSanitized.removeFirst() }
        var value: UInt64 = 0
        Scanner(string: hexSanitized).scanHexInt64(&value)
        return UInt(value)
    }
}

#Preview {
    NavigationStack {
        DesignRecommendationsView()
    }
    .environmentObject(AppState())
    .environmentObject(RoomFlowViewModel())
}
