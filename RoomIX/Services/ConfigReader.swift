import Foundation

// MARK: - Config Keys
enum ConfigKey: String {
    case backendBaseURL = "BACKEND_BASE_URL"
}

// MARK: - Config Reader
/// Reads values from Config.plist (excluded from source control).
/// Copy Config.plist.example → Config.plist and fill in real values before building.
enum ConfigReader {
    static func value(for key: ConfigKey) -> String? {
        guard
            let path = Bundle.main.path(forResource: "Config", ofType: "plist"),
            let dict = NSDictionary(contentsOfFile: path),
            let value = dict[key.rawValue] as? String,
            !value.isEmpty
        else {
            return nil
        }
        return value
    }
}
