import UIKit

// MARK: - Image Service
final class ImageService {
    static let shared = ImageService()

    private let apiService = APIService.shared

    private init() {}

    /// Compresses and uploads a room image; returns the server-assigned image ID.
    func uploadRoomImage(_ image: UIImage, compressionQuality: CGFloat = 0.8) async throws -> String {
        guard let imageData = image.jpegData(compressionQuality: compressionQuality) else {
            throw APIError.encodingFailed
        }

        let boundary = "Boundary-\(UUID().uuidString)"
        var request = URLRequest(url: URL(string: "\(apiService.baseURL)/upload")!)
        request.httpMethod = "POST"
        request.setValue("multipart/form-data; boundary=\(boundary)", forHTTPHeaderField: "Content-Type")

        var body = Data()
        body.append("--\(boundary)\r\n".data(using: .utf8)!)
        body.append("Content-Disposition: form-data; name=\"file\"; filename=\"room.jpg\"\r\n".data(using: .utf8)!)
        body.append("Content-Type: image/jpeg\r\n\r\n".data(using: .utf8)!)
        body.append(imageData)
        body.append("\r\n--\(boundary)--\r\n".data(using: .utf8)!)
        request.httpBody = body

        let (data, response) = try await URLSession.shared.data(for: request)
        guard let http = response as? HTTPURLResponse, (200...299).contains(http.statusCode) else {
            let code = (response as? HTTPURLResponse)?.statusCode ?? 0
            throw APIError.serverError(statusCode: code, message: "Upload failed")
        }
        let result = try JSONDecoder().decode(UploadResponse.self, from: data)
        return result.imageId
    }
}

// MARK: - Upload Response DTO
private struct UploadResponse: Decodable {
    let imageId: String
}
