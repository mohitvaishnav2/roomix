import SwiftUI

// MARK: - Button Variant
enum ButtonVariant {
    case primary, secondary
}

// MARK: - Primary Button
struct PrimaryButton: View {
    let title: String
    var icon: String? = nil
    var variant: ButtonVariant = .primary
    var isDisabled: Bool = false
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            HStack(spacing: 8) {
                if let icon {
                    Image(systemName: icon)
                        .font(.subheadline.bold())
                }
                Text(title)
                    .font(.headline)
            }
            .frame(maxWidth: .infinity)
            .padding(.vertical, 15)
            .background(background)
            .foregroundStyle(foregroundColor)
            .clipShape(RoundedRectangle(cornerRadius: 14))
            .opacity(isDisabled ? 0.5 : 1)
        }
        .disabled(isDisabled)
    }

    private var background: AnyShapeStyle {
        switch variant {
        case .primary:
            return AnyShapeStyle(Color.indigo.gradient)
        case .secondary:
            return AnyShapeStyle(Color(.systemGray5))
        }
    }

    private var foregroundColor: Color {
        variant == .primary ? .white : .primary
    }
}

#Preview {
    VStack(spacing: 12) {
        PrimaryButton(title: "Continue", icon: "arrow.right") {}
        PrimaryButton(title: "Choose from Library", icon: "photo.on.rectangle", variant: .secondary) {}
        PrimaryButton(title: "Disabled", isDisabled: true) {}
    }
    .padding()
}
