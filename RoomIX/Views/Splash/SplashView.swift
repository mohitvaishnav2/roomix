import SwiftUI

struct SplashView: View {
    @State private var isAnimating = false
    @State private var showNext = false
    var onFinished: () -> Void

    var body: some View {
        ZStack {
            // Background
            Color.rixBackground.ignoresSafeArea()

            // Ambient glows
            Circle()
                .fill(Color.rixTertiaryFixed.opacity(0.2))
                .frame(width: 300, height: 300)
                .blur(radius: 120)
                .offset(x: -100, y: -200)

            Circle()
                .fill(Color.rixPrimaryContainer.opacity(0.05))
                .frame(width: 400, height: 400)
                .blur(radius: 100)
                .offset(x: 120, y: 300)

            // Decorative circles
            Circle()
                .stroke(Color.rixOutlineVariant.opacity(0.2), lineWidth: 0.5)
                .frame(width: 96, height: 96)
                .offset(x: 120, y: -300)

            Circle()
                .stroke(Color.rixOutlineVariant.opacity(0.1), lineWidth: 0.5)
                .frame(width: 160, height: 160)
                .offset(x: -140, y: 200)

            VStack(spacing: 0) {
                Spacer()

                // Brand
                VStack(spacing: 16) {
                    Text("RoomIX")
                        .font(.system(size: 48, weight: .bold, design: .serif))
                        .foregroundStyle(Color.rixPrimary)
                        .tracking(-1)

                    Text("DESIGN YOUR SPACE INTELLIGENTLY")
                        .font(.system(size: 12, weight: .medium))
                        .tracking(3)
                        .foregroundStyle(Color.rixOnSurfaceVariant)
                }
                .opacity(isAnimating ? 1 : 0)
                .offset(y: isAnimating ? 0 : 20)

                Spacer()

                // Thin gradient line
                RoundedRectangle(cornerRadius: 1)
                    .fill(
                        LinearGradient(
                            colors: [.rixSecondary, .clear],
                            startPoint: .top,
                            endPoint: .bottom
                        )
                    )
                    .frame(width: 1, height: 48)
                    .opacity(isAnimating ? 0.4 : 0)

                Spacer()

                // Loading bar
                VStack(spacing: 24) {
                    ZStack(alignment: .leading) {
                        RoundedRectangle(cornerRadius: 1)
                            .fill(Color.rixOutlineVariant.opacity(0.3))
                            .frame(width: 192, height: 1)

                        RoundedRectangle(cornerRadius: 1)
                            .fill(Color.rixSecondary.opacity(0.6))
                            .frame(width: isAnimating ? 192 : 0, height: 1)
                            .animation(.easeInOut(duration: 2.5), value: isAnimating)
                    }

                    Text("CURATING YOUR EXPERIENCE")
                        .font(.system(size: 10, weight: .medium))
                        .tracking(4)
                        .foregroundStyle(Color.rixOnSurfaceVariant.opacity(0.6))
                }
                .opacity(isAnimating ? 1 : 0)

                Spacer().frame(height: 80)
            }
        }
        .onAppear {
            withAnimation(.easeOut(duration: 1.0)) {
                isAnimating = true
            }
            DispatchQueue.main.asyncAfter(deadline: .now() + 3.0) {
                onFinished()
            }
        }
    }
}

#Preview {
    SplashView { }
}
