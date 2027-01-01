import Foundation
import Darwin

typealias JSONObject = [String: Any]

enum EngineError: Error {
    case unavailable, frameLimit, interrupted, malformed
}

final class Engine {
    private static let resources = Bundle.main.resourceURL!
    private static let python = resources.appendingPathComponent("python/bin/python3.12")
    private static let bridge = resources.appendingPathComponent("bridge.py")
    private let queue = DispatchQueue(label: "org.lindyassistant.commands", qos: .userInitiated)
    private var child: Process?
    private var input: FileHandle?
    private var output: FileHandle?

    static func serveMCP() -> Never {
        let args = [python.path, "-I", "-B", "-S", "-u", bridge.path, "--mcp"]
        let strings = args.map { strdup($0) } + [nil]
        strings.withUnsafeBufferPointer { buffer in
            _ = execv(python.path, UnsafeMutablePointer(mutating: buffer.baseAddress!))
        }
        fputs("Unable to start the bundled Lindy engine.\n", stderr)
        exit(1)
    }

    private static var environment: [String: String] {
        let env = ProcessInfo.processInfo.environment
        var clean = ["HOME": NSHomeDirectory(), "TMPDIR": NSTemporaryDirectory(),
                     "PATH": "/usr/bin:/bin", "LANG": "en_US.UTF-8"]
        if let override = env["LINDY_DESKTOP_HOME"], !override.isEmpty {
            clean["LINDY_DESKTOP_HOME"] = override
        }
        return clean
    }

    static func checkMCP(_ configuration: MCPConfiguration, scopes: [String]) -> Int? {
        let child = Process(), input = Pipe(), output = Pipe()
        child.executableURL = URL(fileURLWithPath: configuration.command)
        child.arguments = ["--mcp"]
        child.standardInput = input
        child.standardOutput = output
        child.standardError = FileHandle.nullDevice
        child.environment = environment.merging(["LINDY_DESKTOP_TOKEN": configuration.token]) { _, value in value }
        child.currentDirectoryURL = resources
        let version = "2026-07-28"
        let meta = #"{"io.modelcontextprotocol/protocolVersion":"\#(version)","io.modelcontextprotocol/clientCapabilities":{}}"#
        let request = """
        {"jsonrpc":"2.0","id":1,"method":"server/discover","params":{"_meta":\(meta)}}
        {"jsonrpc":"2.0","id":2,"method":"tools/list","params":{"_meta":\(meta)}}
        {"jsonrpc":"2.0","id":3,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"Lindy","version":"1"}}}
        {"jsonrpc":"2.0","method":"notifications/initialized"}
        {"jsonrpc":"2.0","id":4,"method":"tools/list","params":{}}

        """
        do {
            try child.run()
            defer { if child.isRunning { child.terminate() } }
            DispatchQueue.global().asyncAfter(deadline: .now() + 12) {
                if child.isRunning { child.terminate() }
            }
            try input.fileHandleForWriting.write(contentsOf: Data(request.utf8))
            try input.fileHandleForWriting.close()
            let frames = try output.fileHandleForReading.readToEnd()?.split(separator: 10)
            child.waitUntilExit()
            guard child.terminationStatus == 0, let frames, frames.count == 4 else { return nil }
            var replies = [Int: JSONObject]()
            for frame in frames {
                guard let response = try JSONSerialization.jsonObject(with: frame) as? JSONObject,
                      let id = response["id"] as? Int, let result = response["result"] as? JSONObject else { return nil }
                replies[id] = result
            }
            for id in [1, 2] {
                guard let result = replies[id], result["resultType"] as? String == "complete",
                      result["cacheScope"] as? String == "private", result["ttlMs"] as? Int == 0 else { return nil }
            }
            guard (replies[1]?["supportedVersions"] as? [String])?.contains(version) == true,
                  replies[3]?["protocolVersion"] as? String == "2025-11-25" else { return nil }
            var expected = Set(["memory_search", "memory_get", "memory_related"])
            if scopes.contains("propose") { expected.insert("memory_propose") }
            if scopes.contains("evidence") { expected.insert("memory_evidence") }
            if scopes.contains("tasks") { expected.formUnion(["task_resume", "task_checkpoint"]) }
            for id in [2, 4] {
                guard let tools = replies[id]?["tools"] as? [JSONObject],
                      Set(tools.compactMap { $0["name"] as? String }) == expected,
                      tools.count == expected.count else { return nil }
            }
            return expected.count
        } catch { return nil }
    }

    private func connect() throws {
        guard child?.isRunning != true else { return }
        let process = Process()
        process.executableURL = Self.python
        process.arguments = ["-I", "-B", "-S", "-u", Self.bridge.path, "--serve"]
        let read = Pipe(), write = Pipe()
        process.standardInput = write
        process.standardOutput = read
        process.standardError = FileHandle.nullDevice
        process.currentDirectoryURL = Self.resources
        process.environment = Self.environment
        try process.run()
        child = process
        input = write.fileHandleForWriting
        output = read.fileHandleForReading
    }

    private func exchange(_ packet: JSONObject) throws -> JSONObject {
        var data = try JSONSerialization.data(withJSONObject: packet)
        data.append(10)
        guard data.count <= 1_048_576 else { throw EngineError.frameLimit }
        try connect()
        guard let input, let output else { throw EngineError.unavailable }
        try input.write(contentsOf: data)
        var buffer = Data()
        while buffer.last != 10 {
            let next = output.availableData
            if next.isEmpty { throw EngineError.interrupted }
            buffer += next
            guard buffer.count < 48 * 1024 * 1024 else { throw EngineError.frameLimit }
        }
        guard let value = try JSONSerialization.jsonObject(with: buffer) as? JSONObject else {
            throw EngineError.malformed
        }
        return value
    }

    func run(_ packet: JSONObject, reply: @escaping (JSONObject) -> Void) {
        queue.async {
            let result: JSONObject
            do {
                result = try self.exchange(packet)
            } catch {
                self.disconnect()
                let code = (error as? EngineError) == .frameLimit ? "frame_limit" : "engine_interrupted"
                result = ["ok": false, "error": code]
            }
            DispatchQueue.main.async { reply(result) }
        }
    }

    private func disconnect() {
        try? input?.close()
        try? output?.close()
        input = nil
        output = nil
        child = nil
    }

    func stop() {
        queue.async { self.disconnect() }
    }
}
