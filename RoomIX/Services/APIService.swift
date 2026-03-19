import Foundation
import UIKit

// MARK: - API Error
enum APIError: LocalizedError {
    case invalidURL
    case encodingFailed
    case decodingFailed(Error)
    case serverError(statusCode: Int, message: String?)
    case networkError(Error)

    var errorDescription: String? {
        switch self {
        case .invalidURL:
            return "Invalid request URL."
        case .encodingFailed:
            return "Failed to encode request."
        case .decodingFailed(let error):
            return "Failed to read server response: \(error.localizedDescription)"
        case .serverError(let code, let message):
            return "Server error (\(code)): \(message ?? "Unknown")"
        case .networkError(let error):
            let nsError = error as NSError
            switch nsError.code {
            case NSURLErrorNotConnectedToInternet, NSURLErrorNetworkConnectionLost:
                return "No internet connection. Make sure your iPhone is on the same Wi-Fi network as the backend server."
            case NSURLErrorCannotConnectToHost, NSURLErrorCannotFindHost:
                return "Cannot reach the backend server at \(APIService.shared.baseURL). Make sure the server is running and your iPhone is on the same Wi-Fi."
            case NSURLErrorTimedOut:
                return "Request timed out. The backend server may be busy or unreachable."
            case NSURLErrorAppTransportSecurityRequiresSecureConnection:
                return "Connection blocked by App Transport Security. The app needs an ATS exception for HTTP."
            default:
                return "Network error (\(nsError.code)): \(nsError.localizedDescription)"
            }
        }
    }
}

// MARK: - API Service
final class APIService {
    static let shared = APIService()

    let baseURL: String
    private let session: URLSession
    private let decoder: JSONDecoder

    private init() {
        if let configuredURL = Bundle.main.object(forInfoDictionaryKey: "ROOMIX_BACKEND_BASE_URL") as? String,
           !configuredURL.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
            baseURL = configuredURL
        } else {
            baseURL = "http://172.20.10.3:8000"
        }

        let config = URLSessionConfiguration.default
        config.timeoutIntervalForRequest = 15
        config.timeoutIntervalForResource = 30
        session = URLSession(configuration: config)

        decoder = JSONDecoder()
        #if DEBUG
        print("[APIService] ✅ Configured with baseURL: \(baseURL)")
        #endif
    }

    /// Quick connectivity check — hits /health with a short timeout.
    func checkHealth() async -> Bool {
        guard let url = URL(string: "\(baseURL)/health") else { return false }
        var request = URLRequest(url: url)
        request.timeoutInterval = 5
        do {
            let (_, response) = try await session.data(for: request)
            return (response as? HTTPURLResponse)?.statusCode == 200
        } catch {
            #if DEBUG
            print("[APIService] ❌ Health check failed: \(error.localizedDescription)")
            #endif
            return false
        }
    }

    // MARK: - Typed Endpoints

    /// Analyze a room image via the backend vision endpoint.
    func analyzeRoom(image: UIImage) async throws -> RoomAnalysis {
        guard let jpegData = image.jpegData(compressionQuality: 0.7) else {
            throw APIError.encodingFailed
        }
        let base64 = jpegData.base64EncodedString()
        let request = AnalyzeRoomRequest(image_base64: base64)
        let response: AnalyzeRoomResponse = try await post(endpoint: "api/analyze-room", body: request)
        return response.analysis
    }

    /// Get AI design recommendations based on analysis + personalization.
    func getRecommendations(analysis: RoomAnalysis, culture: String, theme: String) async throws -> AIRecommendations {
        let request = RecommendationsRequest(analysis: analysis, culture: culture, theme: theme)
        let response: RecommendationsResponse = try await post(endpoint: "api/recommendations", body: request)
        return response.recommendations
    }

    /// Send a chat message with conversation history and agent context.
    func sendChatMessage(
        message: String,
        history: [ChatMessage],
        sessionId: String? = nil,
        userId: String? = nil,
        culture: String? = nil,
        theme: String? = nil
    ) async throws -> ChatResponse {
        let historyDTOs = history.map { ChatMessageDTO(role: $0.role.rawValue, content: $0.content) }
        var request = ChatRequest(message: message, history: historyDTOs)
        request.session_id = sessionId
        request.user_id = userId
        request.current_culture = culture
        request.current_theme = theme
        let response: ChatResponse = try await post(endpoint: "api/chat", body: request)
        return response
    }

    // MARK: - Session Context Push

    /// Push room analysis / recommendations / culture / theme into the agent session.
    /// This lets the chat agent know about the user's current design flow context.
    func pushSessionContext(
        sessionId: String,
        roomAnalysis: RoomAnalysis? = nil,
        culture: String? = nil,
        theme: String? = nil
    ) async {
        struct SessionContextBody: Encodable {
            let session_id: String
            var room_analysis: [String: String]?
            var culture: String?
            var theme: String?
        }

        var body = SessionContextBody(session_id: sessionId)
        if let analysis = roomAnalysis {
            body.room_analysis = [
                "dimensions": analysis.dimensions,
                "currentStyle": analysis.currentStyle,
                "lighting": analysis.lighting,
                "composition": analysis.composition,
            ]
        }
        body.culture = culture
        body.theme = theme

        // Fire-and-forget — don't block the UI on this
        do {
            let _: [String: String] = try await post(endpoint: "api/session/context", body: body)
        } catch {
            #if DEBUG
            print("[APIService] ⚠️ Session context push failed: \(error.localizedDescription)")
            #endif
        }
    }

    // MARK: - Scene Generation

    /// Generate a RoomScene from a single room image analysis.
    func generateScene(
        analysis: RoomAnalysis,
        culture: String = "",
        theme: String = ""
    ) async throws -> RoomScene {
        let request = GenerateSceneRequest(analysis: analysis, culture: culture, theme: theme)
        return try await post(endpoint: "api/generate-room-scene", body: request)
    }

    /// Generate a RoomScene from multiple wall-by-wall analyses.
    func generateSceneMulti(
        analyses: [RoomAnalysis],
        wallLabels: [String],
        culture: String = "",
        theme: String = ""
    ) async throws -> RoomScene {
        let request = GenerateSceneMultiRequest(
            analyses: analyses,
            wall_labels: wallLabels,
            culture: culture,
            theme: theme
        )
        return try await post(endpoint: "api/generate-room-scene-multi", body: request)
    }

    /// Generate a RoomScene from a chat description.
    func generateSceneFromChat(
        description: String,
        culture: String = "",
        theme: String = ""
    ) async throws -> RoomScene {
        let request = GenerateSceneChatRequest(description: description, culture: culture, theme: theme)
        return try await post(endpoint: "api/generate-room-scene-chat", body: request)
    }

    // MARK: - Furniture 3D Generation

    /// Generate a 3D furniture model from a text prompt.
    func generateFurniture3D(
        prompt: String,
        furnitureName: String = "",
        furnitureType: String = "",
        style: String = "",
        material: String = "",
        color: String = "",
        dimensions: [String: Double]? = nil,
        referenceImageBase64: String? = nil
    ) async throws -> Furniture3DResponse {
        let request = Furniture3DGenerateRequest(
            prompt: prompt,
            furniture_name: furnitureName,
            furniture_type: furnitureType,
            style: style,
            material: material,
            color: color,
            dimensions: dimensions,
            reference_image_base64: referenceImageBase64,
            desired_output_format: "usdz",
            user_id: await FirebaseService.shared.userId
        )
        return try await post(endpoint: "api/furniture/generate-3d", body: request)
    }

    /// Download a generated 3D model file (USDZ) to a temporary location.
    func downloadFurnitureModel(requestId: String, format: String = "usdz") async throws -> URL {
        guard let url = URL(string: "\(baseURL)/api/furniture/model/\(requestId)?format=\(format)") else {
            throw APIError.invalidURL
        }
        let (tempURL, response) = try await session.download(from: url)
        if let http = response as? HTTPURLResponse, !(200...299).contains(http.statusCode) {
            throw APIError.serverError(statusCode: http.statusCode, message: "Model download failed")
        }
        // Move to a stable temp location
        let dest = FileManager.default.temporaryDirectory
            .appendingPathComponent("\(requestId).\(format)")
        try? FileManager.default.removeItem(at: dest)
        try FileManager.default.moveItem(at: tempURL, to: dest)
        return dest
    }

    // MARK: - Generic POST

    private func post<Body: Encodable, Response: Decodable>(
        endpoint: String,
        body: Body
    ) async throws -> Response {
        guard let url = URL(string: "\(baseURL)/\(endpoint)") else {
            throw APIError.invalidURL
        }

        var request = URLRequest(url: url)
        request.httpMethod = "POST"
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")

        do {
            request.httpBody = try JSONEncoder().encode(body)
        } catch {
            throw APIError.encodingFailed
        }

        let (data, response): (Data, URLResponse)
        do {
            (data, response) = try await session.data(for: request)
        } catch {
            #if DEBUG
            print("[APIService] ❌ \(endpoint) failed: \(error)")
            print("[APIService]    URL: \(url)")
            print("[APIService]    NSError code: \((error as NSError).code)")
            #endif
            throw APIError.networkError(error)
        }

        if let httpResponse = response as? HTTPURLResponse,
           !(200...299).contains(httpResponse.statusCode) {
            let body = String(data: data, encoding: .utf8)
            throw APIError.serverError(statusCode: httpResponse.statusCode, message: body)
        }

        do {
            return try decoder.decode(Response.self, from: data)
        } catch {
            throw APIError.decodingFailed(error)
        }
    }
}
