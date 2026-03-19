import SwiftUI
import UIKit

@MainActor
final class RoomUploadViewModel: ObservableObject {
    @Published var selectedImage: UIImage?
    @Published var sourceType: UIImagePickerController.SourceType = .photoLibrary
    @Published var showImagePicker: Bool = false
    @Published var showSourcePicker: Bool = false
    @Published var isUploading: Bool = false
    @Published var uploadError: String?
    @Published var uploadedImageId: String?

    private(set) var room = Room()

    func handleImageSelection(_ image: UIImage) {
        selectedImage = image
        room = Room(image: image)
        uploadError = nil
        uploadedImageId = nil
    }

    func uploadRoom() async {
        guard let image = selectedImage else {
            uploadError = "No image selected."
            return
        }

        isUploading = true
        uploadError = nil
        defer { isUploading = false }

        do {
            // Upload image to Firebase Storage
            let url = try await FirebaseService.shared.uploadRoomImage(image)
            uploadedImageId = url
            #if DEBUG
            print("[UploadVM] ✅ Image uploaded: \(url)")
            #endif
        } catch {
            uploadError = error.localizedDescription
            #if DEBUG
            print("[UploadVM] ❌ Upload error: \(error.localizedDescription)")
            #endif
        }
    }

    func reset() {
        selectedImage = nil
        room = Room()
        uploadError = nil
        uploadedImageId = nil
    }
}
