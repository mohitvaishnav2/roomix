import Foundation
import FirebaseAuth
import FirebaseFirestore
import FirebaseStorage
import UIKit

/// Unified Firebase service for Auth, Firestore, and Storage.
@MainActor
final class FirebaseService: ObservableObject {
    static let shared = FirebaseService()

    // Firebase services are resolved lazily so app launch does not touch them
    // before FirebaseApp.configure() has run.
    private var db: Firestore { Firestore.firestore() }
    private var storage: Storage { Storage.storage() }

    @Published var userId: String?
    @Published var isAuthenticated = false

    private init() {}

    // MARK: - Auth (Anonymous)

    func signInAnonymously() async throws {
        let result = try await Auth.auth().signInAnonymously()
        userId = result.user.uid
        isAuthenticated = true
    }

    func currentUserId() -> String? {
        Auth.auth().currentUser?.uid
    }

    // MARK: - Firestore: User Profile

    func saveUserProfile(culture: String, theme: String) async throws {
        guard let uid = userId else { return }
        try await db.collection("users").document(uid).setData([
            "selectedCulture": culture,
            "selectedTheme": theme,
            "updatedAt": FieldValue.serverTimestamp()
        ], merge: true)
    }

    // MARK: - Firestore: Room Analysis

    func saveRoomAnalysis(_ analysis: [String: Any], imageURL: String?) async throws -> String {
        guard let uid = userId else { throw FirebaseError.notAuthenticated }
        var data = analysis
        data["userId"] = uid
        data["createdAt"] = FieldValue.serverTimestamp()
        if let url = imageURL { data["imageURL"] = url }
        let docRef = try await db.collection("roomAnalyses").addDocument(data: data)
        return docRef.documentID
    }

    // MARK: - Firestore: Recommendations

    func saveRecommendations(_ recommendations: [String: Any], analysisId: String) async throws {
        guard let uid = userId else { return }
        var data = recommendations
        data["userId"] = uid
        data["analysisId"] = analysisId
        data["createdAt"] = FieldValue.serverTimestamp()
        try await db.collection("recommendations").addDocument(data: data)
    }

    // MARK: - Firestore: Chat History

    func saveChatMessage(role: String, content: String, sessionId: String) async throws {
        guard let uid = userId else { return }
        try await db.collection("chatHistory").addDocument(data: [
            "userId": uid,
            "sessionId": sessionId,
            "role": role,
            "content": content,
            "createdAt": FieldValue.serverTimestamp()
        ])
    }

    func loadChatHistory(sessionId: String) async throws -> [[String: Any]] {
        guard let uid = userId else { return [] }
        let snapshot = try await db.collection("chatHistory")
            .whereField("userId", isEqualTo: uid)
            .whereField("sessionId", isEqualTo: sessionId)
            .order(by: "createdAt")
            .limit(to: 50)
            .getDocuments()
        return snapshot.documents.map { $0.data() }
    }

    // MARK: - Firestore: Design History

    func loadDesignHistory() async throws -> [[String: Any]] {
        guard let uid = userId else { return [] }
        let snapshot = try await db.collection("roomAnalyses")
            .whereField("userId", isEqualTo: uid)
            .order(by: "createdAt", descending: true)
            .limit(to: 20)
            .getDocuments()
        return snapshot.documents.map { $0.data() }
    }

    // MARK: - Storage: Upload Image

    func uploadRoomImage(_ image: UIImage) async throws -> String {
        guard let uid = userId else { throw FirebaseError.notAuthenticated }
        guard let data = image.jpegData(compressionQuality: 0.7) else {
            throw FirebaseError.encodingFailed
        }
        let path = "rooms/\(uid)/\(UUID().uuidString).jpg"
        let ref = storage.reference().child(path)
        _ = try await ref.putDataAsync(data)
        let url = try await ref.downloadURL()
        return url.absoluteString
    }
}

enum FirebaseError: LocalizedError {
    case notAuthenticated
    case encodingFailed

    var errorDescription: String? {
        switch self {
        case .notAuthenticated: return "Not signed in."
        case .encodingFailed: return "Failed to encode image."
        }
    }
}
