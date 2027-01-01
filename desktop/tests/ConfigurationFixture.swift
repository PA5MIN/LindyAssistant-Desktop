import Foundation

@main
struct Fixture {
    static func main() throws {
        let token = CommandLine.arguments.contains("--stdin-token") ? readLine() : "isolated_configuration_test"
        guard let token else { throw CocoaError(.fileReadUnknown) }
        let config = MCPConfiguration(command: CommandLine.arguments[1], name: "lindy-test", token: token)
        let formats = ["json", "toml"]
        let outputs = formats.compactMap { config.formatted(as: $0) }
        precondition(outputs.count == formats.count && config.formatted(as: "invalid") == nil)
        FileHandle.standardOutput.write(try JSONEncoder().encode(outputs))
    }
}
