import Foundation

struct FurnitureItem: Identifiable, Hashable {
    let id: UUID
    let name: String
    let icon: String
    let modelName: String       // USDZ filename (no extension) for built-in procedural
    var generatedModelURL: URL? // URL to a generated USDZ from backend
    var requestId: String?      // backend request_id for generated models
    var category: String?       // parsed category from backend spec
    var materialDesc: String?   // e.g., "cognac leather"

    var isGenerated: Bool { generatedModelURL != nil }

    static let catalog: [FurnitureItem] = [
        FurnitureItem(id: UUID(), name: "Sofa",   icon: "sofa.fill",           modelName: "sofa"),
        FurnitureItem(id: UUID(), name: "Chair",  icon: "chair.lounge.fill",   modelName: "chair"),
        FurnitureItem(id: UUID(), name: "Table",  icon: "rectangle.on.rectangle", modelName: "table"),
        FurnitureItem(id: UUID(), name: "Lamp",   icon: "lightbulb.fill",      modelName: "lamp"),
        FurnitureItem(id: UUID(), name: "Plant",  icon: "leaf.fill",           modelName: "plant"),
        FurnitureItem(id: UUID(), name: "Shelf",  icon: "books.vertical.fill", modelName: "shelf"),
    ]

    /// Create a FurnitureItem from a backend 3D generation result.
    static func fromGenerated(
        name: String,
        modelURL: URL,
        requestId: String,
        category: String?,
        material: String?
    ) -> FurnitureItem {
        let icon = iconForCategory(category ?? "unknown")
        return FurnitureItem(
            id: UUID(),
            name: name,
            icon: icon,
            modelName: "generated",
            generatedModelURL: modelURL,
            requestId: requestId,
            category: category,
            materialDesc: material
        )
    }

    private static func iconForCategory(_ cat: String) -> String {
        iconForName(cat)
    }

    /// Map a furniture name (from recommendations or categories) to an SF Symbol icon.
    static func iconForName(_ name: String) -> String {
        let lower = name.lowercased()
        if lower.contains("sofa") || lower.contains("couch") { return "sofa.fill" }
        if lower.contains("chair") || lower.contains("seat") { return "chair.lounge.fill" }
        if lower.contains("table") || lower.contains("desk") { return "rectangle.on.rectangle" }
        if lower.contains("bed") { return "bed.double.fill" }
        if lower.contains("wardrobe") || lower.contains("cabinet") || lower.contains("cupboard") { return "door.left.hand.closed" }
        if lower.contains("shelf") || lower.contains("bookcase") || lower.contains("bookshelf") { return "books.vertical.fill" }
        if lower.contains("lamp") || lower.contains("light") || lower.contains("chandelier") { return "lightbulb.fill" }
        if lower.contains("plant") || lower.contains("vase") { return "leaf.fill" }
        if lower.contains("rug") || lower.contains("carpet") { return "square.fill" }
        if lower.contains("mirror") { return "mirror" }
        if lower.contains("curtain") || lower.contains("drape") { return "curtains.fill" }
        return "cube.fill"
    }

    // Hashable conformance ignoring generated URL
    func hash(into hasher: inout Hasher) { hasher.combine(id) }
    static func == (lhs: FurnitureItem, rhs: FurnitureItem) -> Bool { lhs.id == rhs.id }
}
