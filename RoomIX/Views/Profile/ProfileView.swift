import SwiftUI

struct ProfileView: View {
    var body: some View {
        ScrollView(showsIndicators: false) {
            VStack(spacing: 0) {

                // MARK: Hero Profile
                VStack(spacing: 16) {
                    ZStack(alignment: .bottomTrailing) {
                        Circle()
                            .fill(Color.rixSurfaceContainerLowest)
                            .frame(width: 128, height: 128)
                            .shadow(color: .black.opacity(0.1), radius: 20, y: 4)
                            .overlay {
                                Image(systemName: "person.crop.circle.fill")
                                    .font(.system(size: 100))
                                    .foregroundStyle(Color.rixSurfaceContainerHighest)
                            }

                        Circle()
                            .fill(Color.rixSecondary)
                            .frame(width: 32, height: 32)
                            .overlay {
                                Image(systemName: "pencil")
                                    .font(.system(size: 12, weight: .bold))
                                    .foregroundStyle(.white)
                            }
                            .overlay(
                                Circle()
                                    .stroke(Color.rixSurfaceContainerLowest, lineWidth: 2)
                            )
                    }

                    VStack(spacing: 6) {
                        Text("Julian Thorne")
                            .font(.system(size: 34, weight: .bold, design: .serif))
                            .foregroundStyle(Color.rixPrimary)

                        Text("Interior Architect & Digital Collector")
                            .font(.system(size: 14, weight: .regular))
                            .tracking(0.5)
                            .foregroundStyle(Color.rixOnSurfaceVariant)
                    }
                }
                .padding(.top, 16)
                .padding(.bottom, 40)

                // MARK: Bento Stats
                HStack(spacing: 12) {
                    StatCard(icon: "chair.lounge.fill", label: "Rooms", value: "12", style: .light)
                    StatCard(icon: "square.3.layers.3d", label: "Designs", value: "48", style: .dark)
                    StatCard(icon: "heart.fill", label: "Saves", value: "234", style: .light, badge: "PRO")
                }
                .padding(.horizontal, 24)
                .padding(.bottom, 40)

                // MARK: History Section
                VStack(alignment: .leading, spacing: 20) {
                    HStack {
                        Text("History")
                            .font(.system(size: 22, weight: .bold, design: .serif))
                            .foregroundStyle(Color.rixPrimary)
                        Spacer()
                        Button {
                        } label: {
                            Text("VIEW ALL")
                                .font(.system(size: 12, weight: .bold))
                                .tracking(2)
                                .foregroundStyle(Color.rixSecondary)
                        }
                    }

                    VStack(spacing: 8) {
                        HistoryRow(name: "Nordic Solace Lounge", tags: ["Scandi", "Minimalist"], time: "Last edited 2 hours ago")
                        HistoryRow(name: "The Curator's Study", tags: ["Baroque", "Heritage"], time: "Yesterday, 4:15 PM")
                        HistoryRow(name: "Zen Morning Suite", tags: ["Japandi"], time: "Mar 12, 2024")
                    }
                }
                .padding(.horizontal, 24)
                .padding(.bottom, 40)

                // MARK: Preferences
                VStack(alignment: .leading, spacing: 20) {
                    Text("Preferences")
                        .font(.system(size: 22, weight: .bold, design: .serif))
                        .foregroundStyle(Color.rixPrimary)

                    VStack(spacing: 24) {
                        // Toggle: Real-time Raytracing
                        ToggleRow(
                            title: "Real-time Raytracing",
                            subtitle: "Improves visual fidelity",
                            isOn: true
                        )

                        // Toggle: Spatial Audio
                        ToggleRow(
                            title: "Spatial Audio",
                            subtitle: "Immersive AR experience",
                            isOn: false
                        )

                        // Render Quality
                        VStack(alignment: .leading, spacing: 12) {
                            Text("Render Quality")
                                .font(.system(size: 14, weight: .bold))
                                .foregroundStyle(Color.rixPrimary)

                            HStack(spacing: 8) {
                                QualityButton(label: "Draft", isActive: false)
                                QualityButton(label: "High-Res", isActive: true)
                                QualityButton(label: "Ultra", isActive: false)
                            }
                        }

                        // Logout
                        Button {
                        } label: {
                            Text("LOGOUT SESSION")
                                .font(.system(size: 12, weight: .bold))
                                .tracking(2)
                                .frame(maxWidth: .infinity)
                                .padding(.vertical, 16)
                                .overlay(
                                    Capsule()
                                        .stroke(Color.rixSecondary, lineWidth: 1)
                                )
                                .foregroundStyle(Color.rixSecondary)
                        }
                    }
                    .padding(24)
                    .background(Color.rixSurfaceContainerLowest)
                    .clipShape(RoundedRectangle(cornerRadius: 20))
                    .shadow(color: .black.opacity(0.04), radius: 20, y: 8)
                }
                .padding(.horizontal, 24)
                .padding(.bottom, 40)
            }
        }
        .background(Color.rixBackground)
    }
}

// MARK: - Stat Card
private struct StatCard: View {
    let icon: String
    let label: String
    let value: String
    let style: StatStyle
    var badge: String? = nil

    enum StatStyle { case light, dark }

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                Image(systemName: icon)
                    .font(.system(size: 16))
                    .foregroundStyle(style == .dark ? Color.rixTertiaryFixed : Color.rixSecondary)
                Spacer()
                if let badge {
                    Text(badge)
                        .font(.system(size: 9, weight: .bold))
                        .tracking(1)
                        .padding(.horizontal, 8)
                        .padding(.vertical, 3)
                        .background(Color.rixTertiaryFixed)
                        .foregroundStyle(Color(hex: 0x51452D))
                        .clipShape(Capsule())
                }
            }

            Text(label.uppercased())
                .font(.system(size: 10, weight: .medium))
                .tracking(2)
                .foregroundStyle(style == .dark ? .white.opacity(0.6) : Color.rixOnSurfaceVariant.opacity(0.6))

            Text(value)
                .font(.system(size: 36, weight: .bold, design: .serif))
                .foregroundStyle(style == .dark ? .white : Color.rixPrimary)
        }
        .padding(20)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(style == .dark ? Color.rixPrimary : Color.rixSurfaceContainerLow)
        .clipShape(RoundedRectangle(cornerRadius: 20))
        .shadow(color: .black.opacity(style == .dark ? 0.15 : 0.04), radius: 20, y: 8)
    }
}

// MARK: - History Row
private struct HistoryRow: View {
    let name: String
    let tags: [String]
    let time: String

    var body: some View {
        HStack(spacing: 16) {
            RoundedRectangle(cornerRadius: 12)
                .fill(Color.rixSurfaceContainerHigh)
                .frame(width: 72, height: 72)
                .overlay {
                    Image(systemName: "photo.artframe")
                        .font(.title2)
                        .foregroundStyle(Color.rixPrimary.opacity(0.2))
                }

            VStack(alignment: .leading, spacing: 6) {
                HStack(spacing: 6) {
                    ForEach(tags, id: \.self) { tag in
                        Text(tag.uppercased())
                            .font(.system(size: 9, weight: .bold))
                            .tracking(0.5)
                            .padding(.horizontal, 8)
                            .padding(.vertical, 3)
                            .background(Color.rixSurfaceContainerHigh)
                            .clipShape(RoundedRectangle(cornerRadius: 4))
                    }
                }

                Text(name)
                    .font(.system(size: 16, weight: .bold, design: .serif))
                    .foregroundStyle(Color.rixPrimary)

                Text(time)
                    .font(.system(size: 13))
                    .foregroundStyle(Color.rixOnSurfaceVariant)
            }

            Spacer()

            Image(systemName: "chevron.right")
                .font(.caption)
                .foregroundStyle(Color.rixOutline)
        }
        .padding(12)
        .background(Color.clear)
        .clipShape(RoundedRectangle(cornerRadius: 12))
    }
}

// MARK: - Toggle Row
private struct ToggleRow: View {
    let title: String
    let subtitle: String
    @State var isOn: Bool

    var body: some View {
        HStack {
            VStack(alignment: .leading, spacing: 2) {
                Text(title)
                    .font(.system(size: 14, weight: .bold))
                    .foregroundStyle(Color.rixPrimary)
                Text(subtitle)
                    .font(.system(size: 12))
                    .foregroundStyle(Color.rixOnSurfaceVariant)
            }
            Spacer()
            Toggle("", isOn: $isOn)
                .tint(Color.rixSecondary)
                .labelsHidden()
        }
    }
}

// MARK: - Quality Button
private struct QualityButton: View {
    let label: String
    let isActive: Bool

    var body: some View {
        Text(label.uppercased())
            .font(.system(size: 10, weight: .bold))
            .tracking(2)
            .frame(maxWidth: .infinity)
            .padding(.vertical, 10)
            .background(isActive ? Color.rixPrimary : Color.rixSurfaceContainerLow)
            .foregroundStyle(isActive ? .white : Color.rixOnSurfaceVariant)
            .clipShape(RoundedRectangle(cornerRadius: 10))
    }
}

#Preview {
    ProfileView()
}
