import SwiftUI

struct AIChatView: View {
    @StateObject private var viewModel = ChatViewModel()
    @EnvironmentObject private var appState: AppState
    @EnvironmentObject private var flowVM: RoomFlowViewModel

    var body: some View {
        VStack(spacing: 0) {
            // MARK: Messages
            ScrollViewReader { proxy in
                ScrollView(showsIndicators: false) {
                    VStack(spacing: 24) {
                        // Date stamp
                        Text("TODAY, \(dateString)")
                            .font(.system(size: 10, weight: .medium))
                            .tracking(3)
                            .foregroundStyle(Color.rixOnSurfaceVariant.opacity(0.5))
                            .padding(.top, 16)

                        // Initial AI greeting (always shown)
                        if viewModel.messages.isEmpty {
                            AIChatBubble(
                                text: "Hello! I'm your RoomIX Designer. I noticed you're exploring the **Minimalist Loft** series. Would you like to see how the oak flooring would look with your current furniture using AR?",
                                time: "10:24 AM"
                            )
                        }

                        ForEach(viewModel.messages) { message in
                            if message.role == .user {
                                UserChatBubble(text: message.content, time: timeString(message.timestamp))
                                    .id(message.id)
                            } else {
                                AIChatBubble(text: message.content, time: timeString(message.timestamp))
                                    .id(message.id)
                            }
                        }

                        if viewModel.isTyping {
                            AIChatTypingIndicator()
                                .id("typing")
                        }
                    }
                    .padding(.horizontal, 24)
                    .padding(.bottom, 16)
                }
                .onChange(of: viewModel.messages.count) { _, _ in
                    withAnimation { proxy.scrollTo(viewModel.messages.last?.id) }
                }
                .onChange(of: viewModel.isTyping) { _, typing in
                    if typing { withAnimation { proxy.scrollTo("typing") } }
                }
            }

            // MARK: Scene Generated Banner
            if viewModel.hasNewScene {
                Button {
                    // Transfer scene to flow VM and navigate
                    if let scene = viewModel.generatedScene {
                        flowVM.roomScene = scene
                    }
                    appState.showChat = false
                    appState.selectedTab = .design
                    appState.designPath.append(AppRoute.vrPreview)
                } label: {
                    HStack(spacing: 10) {
                        Image(systemName: "cube.transparent.fill")
                            .font(.system(size: 16, weight: .bold))
                        Text("OPEN IN VR")
                            .font(.system(size: 13, weight: .bold))
                            .tracking(2)
                        Image(systemName: "arrow.right")
                            .font(.system(size: 13, weight: .bold))
                    }
                    .frame(maxWidth: .infinity)
                    .padding(.vertical, 14)
                    .background(Color.rixSecondary)
                    .foregroundStyle(.white)
                    .clipShape(Capsule())
                    .shadow(color: Color.rixSecondary.opacity(0.4), radius: 12, y: 6)
                }
                .padding(.horizontal, 24)
                .padding(.vertical, 8)
                .transition(.move(edge: .bottom).combined(with: .opacity))
            }

            // MARK: Bottom Controls
            VStack(spacing: 0) {
                // Suggestion Chips
                ScrollView(.horizontal, showsIndicators: false) {
                    HStack(spacing: 10) {
                        SuggestionChip(text: "Cognac Leather Sofa") {
                            viewModel.inputText = "Show me a Cognac Leather Sofa"
                            Task { await viewModel.sendMessage() }
                        }
                        SuggestionChip(text: "Black Italian Grain") {
                            viewModel.inputText = "Show me Black Italian Grain options"
                            Task { await viewModel.sendMessage() }
                        }
                        SuggestionChip(text: "Save to Board") {
                        }
                    }
                    .padding(.horizontal, 24)
                    .padding(.vertical, 16)
                }

                // Input Bar
                HStack(alignment: .center, spacing: 12) {
                    HStack(spacing: 8) {
                        Button {
                        } label: {
                            Image(systemName: "mic.fill")
                                .font(.system(size: 18))
                                .foregroundStyle(Color.rixSecondary)
                                .frame(width: 44, height: 44)
                        }

                        TextField("Describe your vision...", text: $viewModel.inputText)
                            .font(.system(size: 15))
                            .foregroundStyle(Color.rixOnSurface)
                            .frame(height: 44)

                        Button {
                            Task { await viewModel.sendMessage() }
                        } label: {
                            Image(systemName: "arrow.up")
                                .font(.system(size: 16, weight: .bold))
                                .foregroundStyle(Color.rixSecondaryContainer)
                                .frame(width: 44, height: 44)
                                .background(Color.rixPrimary)
                                .clipShape(Circle())
                        }
                        .disabled(!viewModel.canSend)
                        .opacity(viewModel.canSend ? 1 : 0.5)
                    }
                    .padding(.leading, 8)
                    .padding(.trailing, 4)
                    .background(Color.rixSurfaceContainerHigh)
                    .clipShape(Capsule())
                    .shadow(color: .black.opacity(0.06), radius: 20, y: 4)
                }
                .padding(.horizontal, 16)
                .padding(.bottom, 8)
            }
            .background(
                LinearGradient(
                    colors: [Color.rixBackground, Color.rixBackground, .clear],
                    startPoint: .bottom,
                    endPoint: .top
                )
            )
        }
        .background(Color.rixBackground)
    }

    private var dateString: String {
        let formatter = DateFormatter()
        formatter.dateFormat = "MMM dd"
        return formatter.string(from: Date()).uppercased()
    }

    private func timeString(_ date: Date) -> String {
        let formatter = DateFormatter()
        formatter.dateFormat = "h:mm a"
        return formatter.string(from: date)
    }
}

// MARK: - AI Chat Bubble
private struct AIChatBubble: View {
    let text: String
    let time: String

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(text)
                .font(.system(size: 15))
                .foregroundStyle(Color.rixOnSurfaceVariant)
                .lineSpacing(4)
                .padding(20)
                .background(Color.rixSurfaceContainerLow)
                .clipShape(UnevenRoundedRectangle(
                    topLeadingRadius: 20,
                    bottomLeadingRadius: 4,
                    bottomTrailingRadius: 20,
                    topTrailingRadius: 20
                ))

            Text(time)
                .font(.system(size: 10))
                .foregroundStyle(Color.rixOnSurfaceVariant.opacity(0.4))
                .padding(.leading, 4)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}

// MARK: - User Chat Bubble
private struct UserChatBubble: View {
    let text: String
    let time: String

    var body: some View {
        VStack(alignment: .trailing, spacing: 6) {
            Text(text)
                .font(.system(size: 15))
                .foregroundStyle(Color.rixOnPrimary)
                .lineSpacing(4)
                .padding(20)
                .background(Color.rixPrimary)
                .clipShape(UnevenRoundedRectangle(
                    topLeadingRadius: 20,
                    bottomLeadingRadius: 20,
                    bottomTrailingRadius: 4,
                    topTrailingRadius: 20
                ))

            Text(time)
                .font(.system(size: 10))
                .foregroundStyle(Color.rixOnSurfaceVariant.opacity(0.4))
                .padding(.trailing, 4)
        }
        .frame(maxWidth: .infinity, alignment: .trailing)
    }
}

// MARK: - Typing Indicator
private struct AIChatTypingIndicator: View {
    @State private var animating = false

    var body: some View {
        HStack(spacing: 5) {
            ForEach(0..<3, id: \.self) { i in
                Circle()
                    .fill(Color.rixOnSurfaceVariant.opacity(0.4))
                    .frame(width: 8, height: 8)
                    .scaleEffect(animating ? 1 : 0.5)
                    .animation(
                        .easeInOut(duration: 0.5)
                            .repeatForever()
                            .delay(Double(i) * 0.15),
                        value: animating
                    )
            }
        }
        .padding(16)
        .background(Color.rixSurfaceContainerLow)
        .clipShape(UnevenRoundedRectangle(
            topLeadingRadius: 20,
            bottomLeadingRadius: 4,
            bottomTrailingRadius: 20,
            topTrailingRadius: 20
        ))
        .frame(maxWidth: .infinity, alignment: .leading)
        .onAppear { animating = true }
    }
}

// MARK: - Suggestion Chip
private struct SuggestionChip: View {
    let text: String
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            Text(text)
                .font(.system(size: 13, weight: .semibold))
                .foregroundStyle(Color.rixPrimary)
                .padding(.horizontal, 20)
                .padding(.vertical, 12)
                .background(Color.rixSurfaceContainerHigh)
                .clipShape(Capsule())
                .overlay(
                    Capsule()
                        .stroke(Color.rixOutlineVariant.opacity(0.1), lineWidth: 1)
                )
        }
        .buttonStyle(.plain)
    }
}

#Preview {
    AIChatView()
}
