import SwiftUI

struct ChatbotView: View {
    @StateObject private var viewModel = ChatViewModel()

    var body: some View {
        VStack(spacing: 0) {

            // MARK: Message List
            ScrollViewReader { proxy in
                ScrollView {
                    LazyVStack(spacing: 12) {
                        ForEach(viewModel.messages) { message in
                            MessageBubble(message: message)
                                .id(message.id)
                        }

                        if viewModel.isTyping {
                            TypingIndicator()
                                .id("typing")
                        }
                    }
                    .padding()
                }
                .onChange(of: viewModel.messages.count) { _, _ in
                    withAnimation { proxy.scrollTo(viewModel.messages.last?.id) }
                }
                .onChange(of: viewModel.isTyping) { _, typing in
                    if typing { withAnimation { proxy.scrollTo("typing") } }
                }
            }

            Divider()

            // MARK: Input Bar
            HStack(alignment: .bottom, spacing: 10) {
                TextField("Ask about interior design…", text: $viewModel.inputText, axis: .vertical)
                    .textFieldStyle(.roundedBorder)
                    .lineLimit(1...5)

                Button {
                    Task { await viewModel.sendMessage() }
                } label: {
                    Image(systemName: "paperplane.fill")
                        .foregroundStyle(.white)
                        .frame(width: 38, height: 38)
                        .background(viewModel.canSend ? Color.indigo : Color.secondary)
                        .clipShape(Circle())
                }
                .disabled(!viewModel.canSend)
                .animation(.easeInOut(duration: 0.15), value: viewModel.canSend)
            }
            .padding(.horizontal)
            .padding(.vertical, 10)
        }
        .navigationTitle("Design Assistant")
    }
}

// MARK: - Message Bubble
private struct MessageBubble: View {
    let message: ChatMessage

    private var isUser: Bool { message.role == .user }

    var body: some View {
        HStack {
            if isUser { Spacer(minLength: 56) }

            Text(message.content)
                .font(.subheadline)
                .padding(.horizontal, 14)
                .padding(.vertical, 10)
                .background(isUser ? AnyShapeStyle(Color.indigo.gradient) : AnyShapeStyle(Color(.systemGray5)))
                .foregroundStyle(isUser ? .white : .primary)
                .clipShape(RoundedRectangle(cornerRadius: 18))

            if !isUser { Spacer(minLength: 56) }
        }
    }
}

// MARK: - Typing Indicator
private struct TypingIndicator: View {
    @State private var animating = false

    var body: some View {
        HStack(spacing: 5) {
            ForEach(0..<3) { index in
                Circle()
                    .fill(Color.secondary)
                    .frame(width: 8, height: 8)
                    .scaleEffect(animating ? 1.0 : 0.5)
                    .animation(
                        .easeInOut(duration: 0.5)
                            .repeatForever()
                            .delay(Double(index) * 0.15),
                        value: animating
                    )
            }
        }
        .padding(.horizontal, 14)
        .padding(.vertical, 12)
        .background(Color(.systemGray5))
        .clipShape(RoundedRectangle(cornerRadius: 18))
        .frame(maxWidth: .infinity, alignment: .leading)
        .onAppear { animating = true }
    }
}

#Preview {
    NavigationStack {
        ChatbotView()
    }
}
