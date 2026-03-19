import SwiftUI

// MARK: - RoomIX Material 3 Color Palette
extension Color {
    // Primary
    static let rixPrimary = Color(hex: 0x162839)
    static let rixOnPrimary = Color(hex: 0xFFFFFF)
    static let rixPrimaryContainer = Color(hex: 0x2C3E50)
    static let rixOnPrimaryContainer = Color(hex: 0x96A9BE)

    // Secondary
    static let rixSecondary = Color(hex: 0x735C00)
    static let rixOnSecondary = Color(hex: 0xFFFFFF)
    static let rixSecondaryContainer = Color(hex: 0xFED65B)
    static let rixOnSecondaryContainer = Color(hex: 0x745C00)
    static let rixSecondaryFixed = Color(hex: 0xFFE088)

    // Tertiary
    static let rixTertiary = Color(hex: 0x2F2510)
    static let rixTertiaryFixed = Color(hex: 0xF3E0C0)
    static let rixTertiaryFixedDim = Color(hex: 0xD6C4A5)
    static let rixTertiaryContainer = Color(hex: 0x463B24)
    static let rixOnTertiaryContainer = Color(hex: 0xB5A587)

    // Surface
    static let rixBackground = Color(hex: 0xFBF9F4)
    static let rixSurface = Color(hex: 0xFBF9F4)
    static let rixSurfaceContainer = Color(hex: 0xF0EEE9)
    static let rixSurfaceContainerLow = Color(hex: 0xF5F3EE)
    static let rixSurfaceContainerHigh = Color(hex: 0xEAE8E3)
    static let rixSurfaceContainerHighest = Color(hex: 0xE4E2DD)
    static let rixSurfaceContainerLowest = Color(hex: 0xFFFFFF)

    // On Surface
    static let rixOnSurface = Color(hex: 0x1B1C19)
    static let rixOnSurfaceVariant = Color(hex: 0x43474C)

    // Outline
    static let rixOutline = Color(hex: 0x74777D)
    static let rixOutlineVariant = Color(hex: 0xC4C6CD)

    // Error
    static let rixError = Color(hex: 0xBA1A1A)

    // Inverse
    static let rixInverseSurface = Color(hex: 0x30312E)
    static let rixInverseOnSurface = Color(hex: 0xF2F1EC)
    static let rixInversePrimary = Color(hex: 0xB5C8DF)
}

// MARK: - Hex Initializer
extension Color {
    init(hex: UInt, alpha: Double = 1.0) {
        self.init(
            .sRGB,
            red: Double((hex >> 16) & 0xFF) / 255,
            green: Double((hex >> 8) & 0xFF) / 255,
            blue: Double(hex & 0xFF) / 255,
            opacity: alpha
        )
    }
}
