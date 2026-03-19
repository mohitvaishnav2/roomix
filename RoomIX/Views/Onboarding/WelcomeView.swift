import SwiftUI

struct WelcomeView: View {
    var onGetStarted: () -> Void
    @State private var currentPage = 2 // 0-indexed, starts at 3rd dot active

    private let pages: [(title: String, subtitle: String, icon: String)] = [
        ("Smart Room Scanning", "Upload a photo and let AI understand your space instantly.", "camera.viewfinder"),
        ("AI Design Assistant", "Get personalized design recommendations powered by intelligence.", "sparkles"),
        ("Visualize in AR and VR", "Experience your future space before the first brick is laid.", "arkit"),
    ]

    var body: some View {
        ZStack {
            Color.rixBackground.ignoresSafeArea()

            // Background glows
            Circle()
                .fill(Color.rixSecondaryContainer.opacity(0.2))
                .frame(width: 250, height: 250)
                .blur(radius: 80)
                .offset(x: 100, y: -200)

            Circle()
                .fill(Color.rixPrimaryContainer.opacity(0.05))
                .frame(width: 350, height: 350)
                .blur(radius: 80)
                .offset(x: -100, y: 300)

            VStack(spacing: 0) {
                // Hero area
                TabView(selection: $currentPage) {
                    ForEach(0..<pages.count, id: \.self) { index in
                        VStack(spacing: 0) {
                            Spacer()

                            // AR Icon Card
                            ZStack {
                                RoundedRectangle(cornerRadius: 20)
                                    .fill(Color.rixSurfaceContainerLowest)
                                    .shadow(color: .black.opacity(0.05), radius: 40, y: 10)
                                    .frame(width: 280, height: 340)

                                VStack(spacing: 20) {
                                    // Dashed border with icon
                                    ZStack {
                                        RoundedRectangle(cornerRadius: 12)
                                            .strokeBorder(style: StrokeStyle(lineWidth: 2, dash: [8]))
                                            .foregroundStyle(.white.opacity(0.4))
                                            .frame(width: 200, height: 140)

                                        Image(systemName: pages[index].icon)
                                            .font(.system(size: 48))
                                            .foregroundStyle(Color.rixPrimary.opacity(0.6))
                                    }
                                }
                            }
                            // Floating accent badge
                            .overlay(alignment: .bottomTrailing) {
                                ZStack {
                                    RoundedRectangle(cornerRadius: 12)
                                        .fill(Color.rixTertiaryFixed)
                                        .frame(width: 72, height: 72)
                                        .rotationEffect(.degrees(12))
                                        .shadow(color: .black.opacity(0.08), radius: 10, y: 4)

                                    Image(systemName: "chair.lounge.fill")
                                        .font(.title)
                                        .foregroundStyle(Color.rixTertiary)
                                }
                                .offset(x: 16, y: 16)
                            }

                            Spacer()
                        }
                        .tag(index)
                    }
                }
                .tabViewStyle(.page(indexDisplayMode: .never))
                .frame(height: UIScreen.main.bounds.height * 0.5)

                // Text section
                VStack(spacing: 16) {
                    Text(pages[currentPage].title)
                        .font(.system(size: 34, weight: .bold, design: .serif))
                        .foregroundStyle(Color.rixPrimary)
                        .tracking(-0.5)
                        .multilineTextAlignment(.center)

                    Text(pages[currentPage].subtitle)
                        .font(.system(size: 17, weight: .regular))
                        .foregroundStyle(Color.rixOnSurfaceVariant.opacity(0.8))
                        .multilineTextAlignment(.center)
                        .frame(maxWidth: 280)
                        .lineSpacing(4)
                }
                .padding(.horizontal, 32)
                .animation(.easeInOut(duration: 0.3), value: currentPage)

                Spacer()

                // Pagination & CTA
                VStack(spacing: 40) {
                    // Dots
                    HStack(spacing: 12) {
                        ForEach(0..<pages.count, id: \.self) { i in
                            RoundedRectangle(cornerRadius: 4)
                                .fill(i == currentPage ? Color.rixPrimary : Color.rixOutlineVariant)
                                .frame(width: i == currentPage ? 32 : 8, height: 8)
                                .animation(.easeInOut(duration: 0.3), value: currentPage)
                        }
                    }

                    // Get Started button
                    Button(action: onGetStarted) {
                        Text("Get Started")
                            .font(.system(size: 18, weight: .bold))
                            .frame(maxWidth: .infinity)
                            .padding(.vertical, 22)
                            .background(Color.rixPrimary)
                            .foregroundStyle(Color.rixOnPrimary)
                            .clipShape(Capsule())
                            .shadow(color: Color.rixPrimary.opacity(0.3), radius: 20, y: 10)
                    }
                    .padding(.horizontal, 32)

                    // Log In
                    Button {
                        onGetStarted()
                    } label: {
                        Text("LOG IN")
                            .font(.system(size: 13, weight: .semibold))
                            .tracking(2)
                            .foregroundStyle(Color.rixOnSurfaceVariant.opacity(0.6))
                    }
                }

                Spacer().frame(height: 40)
            }
        }
    }
}

#Preview {
    WelcomeView { }
}
