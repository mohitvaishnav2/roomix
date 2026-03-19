import SwiftUI

@MainActor
final class ChatViewModel: ObservableObject {
    @Published var messages: [ChatMessage] = [
        ChatMessage(
            role: .assistant,
            content: "Hi! I'm your AI interior design assistant. Describe your space or ask me anything about interior design."
        )
    ]
    @Published var inputText: String = ""
    @Published var isSending: Bool = false
    @Published var isTyping: Bool = false
    @Published var errorMessage: String?

    /// Scene generated from chat description (set when AI detects scene-generation intent)
    @Published var generatedScene: RoomScene?
    @Published var hasNewScene: Bool = false

    let sessionId = UUID().uuidString

    /// Injected context from the design flow — set by parent views when available.
    var currentCulture: String?
    var currentTheme: String?

    var canSend: Bool {
        !inputText.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty && !isSending
    }

    func sendMessage() async {
        let text = inputText.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !text.isEmpty else { return }

        inputText = ""
        isSending = true
        errorMessage = nil

        let userMessage = ChatMessage(role: .user, content: text)
        messages.append(userMessage)
        isTyping = true

        // Save user message to Firestore
        Task { try? await FirebaseService.shared.saveChatMessage(role: "user", content: text, sessionId: sessionId) }

        do {
            let chatResponse = try await APIService.shared.sendChatMessage(
                message: text,
                history: messages,
                sessionId: sessionId,
                userId: FirebaseService.shared.userId,
                culture: currentCulture,
                theme: currentTheme
            )
            isTyping = false
            let assistantMessage = ChatMessage(role: .assistant, content: chatResponse.response)
            messages.append(assistantMessage)

            // Check if the backend generated a scene from the chat description
            if let scene = chatResponse.generated_scene {
                generatedScene = scene
                hasNewScene = true
            }

            // Save AI response to Firestore
            Task { try? await FirebaseService.shared.saveChatMessage(role: "assistant", content: chatResponse.response, sessionId: sessionId) }
        } catch {
            isTyping = false
            let detail = error.localizedDescription
            errorMessage = detail
            #if DEBUG
            print("[ChatVM] ❌ Chat error: \(detail)")
            #endif
            let fallback = ChatMessage(
                role: .assistant,
                content: "⚠️ \(detail)\n\nTip: Make sure your iPhone and Mac are on the same Wi-Fi network and the backend server is running."
            )
            messages.append(fallback)
        }

        isSending = false
    }
}
