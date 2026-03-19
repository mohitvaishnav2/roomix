import Foundation
import UIKit

struct Room: Identifiable, Equatable {
    let id: UUID
    var image: UIImage?
    var culture: DesignCulture?
    var theme: DesignTheme?

    init(id: UUID = UUID(), image: UIImage? = nil) {
        self.id = id
        self.image = image
    }
}
