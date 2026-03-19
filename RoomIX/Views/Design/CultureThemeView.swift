import SwiftUI

struct CultureThemeView: View {
    @StateObject private var viewModel = DesignViewModel()
    @EnvironmentObject private var appState: AppState

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 28) {

                // MARK: Culture Selection
                SectionHeader(
                    title: "Cultural Aesthetic",
                    subtitle: "Choose an origin culture for your style"
                )

                ScrollView(.horizontal, showsIndicators: false) {
                    HStack(spacing: 10) {
                        ForEach(DesignCulture.allCases) { culture in
                            CultureChip(
                                culture: culture,
                                isSelected: viewModel.selectedCulture == culture
                            ) {
                                viewModel.selectedCulture = culture
                            }
                        }
                    }
                    .padding(.horizontal)
                    .padding(.vertical, 4)
                }

                // MARK: Theme Selection
                SectionHeader(
                    title: "Design Theme",
                    subtitle: "Pick a visual style for your room"
                )
                .padding(.horizontal)

                LazyVGrid(
                    columns: [GridItem(.flexible()), GridItem(.flexible())],
                    spacing: 12
                ) {
                    ForEach(DesignTheme.allCases) { theme in
                        ThemeCard(
                            theme: theme,
                            isSelected: viewModel.selectedTheme == theme
                        ) {
                            viewModel.selectedTheme = theme
                        }
                    }
                }
                .padding(.horizontal)

                Spacer(minLength: 100)
            }
            .padding(.top)
        }
        .navigationTitle("Style & Theme")
        .safeAreaInset(edge: .bottom) {
            PrimaryButton(
                title: "Get AI Recommendations",
                icon: "sparkles",
                isDisabled: viewModel.selectedCulture == nil || viewModel.selectedTheme == nil
            ) {
                appState.designPath.append(AppRoute.recommendations)
            }
            .padding()
            .background(.ultraThinMaterial)
        }
    }
}

// MARK: - Section Header
private struct SectionHeader: View {
    let title: String
    let subtitle: String

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(title).font(.headline)
            Text(subtitle).font(.subheadline).foregroundStyle(.secondary)
        }
        .padding(.horizontal)
    }
}

// MARK: - Culture Chip
private struct CultureChip: View {
    let culture: DesignCulture
    let isSelected: Bool
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            Text(culture.displayName)
                .font(.subheadline.weight(.medium))
                .padding(.horizontal, 18)
                .padding(.vertical, 10)
                .background(isSelected ? Color.indigo : Color(.systemGray5))
                .foregroundStyle(isSelected ? .white : .primary)
                .clipShape(Capsule())
                .animation(.easeInOut(duration: 0.2), value: isSelected)
        }
        .buttonStyle(.plain)
    }
}

// MARK: - Theme Card
private struct ThemeCard: View {
    let theme: DesignTheme
    let isSelected: Bool
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            VStack(spacing: 10) {
                Image(systemName: theme.icon)
                    .font(.title)
                    .foregroundStyle(isSelected ? .white : .indigo)
                Text(theme.displayName)
                    .font(.subheadline.weight(.medium))
                    .foregroundStyle(isSelected ? .white : .primary)
            }
            .frame(maxWidth: .infinity)
            .padding(.vertical, 22)
            .background(isSelected ? AnyShapeStyle(Color.indigo.gradient) : AnyShapeStyle(Color(.systemGray6)))
            .clipShape(RoundedRectangle(cornerRadius: 18))
            .animation(.easeInOut(duration: 0.2), value: isSelected)
        }
        .buttonStyle(.plain)
    }
}

#Preview {
    NavigationStack {
        CultureThemeView()
    }
    .environmentObject(AppState())
}
