import Foundation

struct MCPConfiguration {
    let command: String
    let name: String
    let token: String

    func formatted(as format: String) -> String? {
        if format == "toml" {
            let encoder = JSONEncoder()
            encoder.outputFormatting = [.withoutEscapingSlashes]
            guard let path = try? encoder.encode(command), let value = try? encoder.encode(token) else { return nil }
            return """
            [mcp_servers.\(name)]
            command = \(String(decoding: path, as: UTF8.self).replacingOccurrences(of: "\u{7F}", with: "\\u007f"))
            args = ["--mcp"]

            [mcp_servers.\(name).env]
            LINDY_DESKTOP_TOKEN = \(String(decoding: value, as: UTF8.self))

            """
        }
        guard format == "json" else { return nil }
        let server: [String: Any] = ["command": command, "args": ["--mcp"], "env": ["LINDY_DESKTOP_TOKEN": token]]
        guard let data = try? JSONSerialization.data(withJSONObject: ["mcpServers": [name: server]],
                options: [.prettyPrinted, .sortedKeys, .withoutEscapingSlashes]) else { return nil }
        return String(data: data, encoding: .utf8)
    }
}
