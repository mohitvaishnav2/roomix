import Foundation

// MARK: - Chat Role
enum ChatRole: String, Codable {
    case user, assistant, system
}

// MARK: - Chat Message
struct ChatMessage: Identifiable, Codable, Equatable {
    let id: UUID
    let role: ChatRole
    let content: String
    let timestamp: Date

    init(
        id: UUID = UUID(),
        role: ChatRole,
        content: String,
        timestamp: Date = .now
    ) {
        self.id = id
        self.role = role
        self.content = content
        self.timestamp = timestamp
    }
}
