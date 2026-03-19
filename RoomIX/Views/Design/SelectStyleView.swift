import SwiftUI

struct SelectStyleView: View {
    @EnvironmentObject private var appState: AppState
    @EnvironmentObject private var flowVM: RoomFlowViewModel

    private let cultures = DesignCulture.allCases

    private let themes = DesignTheme.allCases

    var body: some View {
        ScrollView(showsIndicators: false) {
            VStack(alignment: .leading, spacing: 0) {

                // MARK: Progress Indicator
                VStack(alignment: .leading, spacing: 12) {
                    HStack {
                        Text("STEP 2 OF 3")
                            .font(.system(size: 10, weight: .medium))
                            .tracking(3)
                            .foregroundStyle(Color.rixOnSurfaceVariant.opacity(0.6))
                        Spacer()
                        Text("Culture & Theme")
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
                                .frame(width: geo.size.width * 0.66, height: 4)
                        }
                    }
                    .frame(height: 4)
                }
                .padding(.horizontal, 24)
                .padding(.top, 8)
                .padding(.bottom, 40)

                // MARK: Culture Selection
                VStack(alignment: .leading, spacing: 20) {
                    VStack(alignment: .leading, spacing: 6) {
                        Text("Vibe Curator")
                            .font(.system(size: 30, weight: .bold, design: .serif))
                            .foregroundStyle(Color.rixOnSurface)

                        Text("Select the cultural influence for your space.")
                            .font(.system(size: 14))
                            .foregroundStyle(Color.rixOnSurfaceVariant.opacity(0.7))
                    }
                    .padding(.horizontal, 24)

                    LazyVGrid(columns: [GridItem(.flexible()), GridItem(.flexible())], spacing: 14) {
                        ForEach(cultures) { culture in
                            let isSelected = flowVM.selectedCulture == culture
                            Button {
                                flowVM.selectedCulture = culture
                            } label: {
                                VStack(spacing: 14) {
                                    Image(systemName: culture.icon)
                                        .font(.system(size: 28, weight: .light))
                                        .foregroundStyle(isSelected ? Color.rixSecondary : Color.rixOnSurfaceVariant)

                                    Text(culture.displayName.uppercased())
                                        .font(.system(size: 11, weight: isSelected ? .bold : .medium))
                                        .tracking(1)
                                        .foregroundStyle(isSelected ? Color.rixOnSurface : Color.rixOnSurfaceVariant)
                                }
                                .frame(maxWidth: .infinity)
                                .padding(.vertical, 28)
                                .background(isSelected ? Color.rixSurfaceContainerLowest : Color.rixSurfaceContainerLow)
                                .clipShape(RoundedRectangle(cornerRadius: 20))
                                .overlay(
                                    RoundedRectangle(cornerRadius: 20)
                                        .stroke(isSelected ? Color.rixSecondary : .clear, lineWidth: 2)
                                )
                                .shadow(color: .black.opacity(isSelected ? 0.04 : 0), radius: 20, y: 8)
                            }
                            .buttonStyle(.plain)
                            .animation(.easeInOut(duration: 0.2), value: isSelected)
                        }
                    }
                    .padding(.horizontal, 24)
                }
                .padding(.bottom, 48)

                // MARK: Theme Selection
                VStack(alignment: .leading, spacing: 20) {
                    VStack(alignment: .leading, spacing: 6) {
                        Text("Visual Essence")
                            .font(.system(size: 30, weight: .bold, design: .serif))
                            .foregroundStyle(Color.rixOnSurface)

                        Text("Choose the aesthetic framework.")
                            .font(.system(size: 14))
                            .foregroundStyle(Color.rixOnSurfaceVariant.opacity(0.7))
                    }
                    .padding(.horizontal, 24)

                    ScrollView(.horizontal, showsIndicators: false) {
                        HStack(spacing: 18) {
                            ForEach(themes) { theme in
                                let isSelected = flowVM.selectedTheme == theme

                                Button {
                                    flowVM.selectedTheme = theme
                                } label: {
                                    ZStack(alignment: .bottom) {
                                        RoundedRectangle(cornerRadius: 20)
                                            .fill(Color.rixSurfaceContainerHigh)
                                            .frame(width: 260, height: 380)
                                            .overlay {
                                                Image(systemName: theme.icon)
                                                    .font(.system(size: 80))
                                                    .foregroundStyle(Color.rixPrimary.opacity(0.08))
                                            }

                                        // Bottom gradient
                                        VStack(alignment: .leading, spacing: 4) {
                                            Text(theme.displayName)
                                                .font(.system(size: 24, weight: .bold, design: .serif))
                                                .foregroundStyle(.white)
                                            Text(theme.subtitle.uppercased())
                                                .font(.system(size: 10, weight: .medium))
                                                .tracking(2)
                                                .foregroundStyle(.white.opacity(0.6))
                                        }
                                        .frame(maxWidth: .infinity, alignment: .leading)
                                        .padding(24)
                                        .background(
                                            LinearGradient(
                                                colors: [Color.rixPrimary.opacity(0.8), .clear],
                                                startPoint: .bottom,
                                                endPoint: .top
                                            )
                                        )
                                    }
                                    .clipShape(RoundedRectangle(cornerRadius: 20))
                                    .overlay(
                                        RoundedRectangle(cornerRadius: 20)
                                            .stroke(isSelected ? Color.rixPrimary : .clear, lineWidth: 4)
                                    )
                                    .overlay(alignment: .topTrailing) {
                                        if isSelected {
                                            Circle()
                                                .fill(Color.rixPrimary)
                                                .frame(width: 32, height: 32)
                                                .overlay {
                                                    Image(systemName: "checkmark")
                                                        .font(.system(size: 12, weight: .bold))
                                                        .foregroundStyle(.white)
                                                }
                                                .padding(12)
                                        }
                                    }
                                    .shadow(color: .black.opacity(isSelected ? 0.12 : 0.06), radius: 20, y: 8)
                                }
                                .buttonStyle(.plain)
                                .animation(.easeInOut(duration: 0.25), value: isSelected)
                            }
                        }
                        .padding(.horizontal, 24)
                        .padding(.vertical, 4)
                    }
                }
                .padding(.bottom, 48)

                // MARK: Continue Button
                Button {
                    Task { await flowVM.loadRecommendations() }
                    appState.designPath.append(AppRoute.recommendations)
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
                .disabled(flowVM.selectedCulture == nil || flowVM.selectedTheme == nil)
                .opacity(flowVM.selectedCulture != nil && flowVM.selectedTheme != nil ? 1 : 0.5)
                .padding(.horizontal, 24)
                .padding(.bottom, 40)
            }
        }
        .background(Color.rixBackground)
        .navigationBarTitleDisplayMode(.inline)
    }
}

#Preview {
    NavigationStack {
        SelectStyleView()
    }
    .environmentObject(AppState())
    .environmentObject(RoomFlowViewModel())
}
