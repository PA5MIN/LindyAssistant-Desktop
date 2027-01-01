import AppKit
import WebKit
import UniformTypeIdentifiers

typealias NativeReply = (Any?, String?) -> Void

final class Bridge: NSObject, WKScriptMessageHandlerWithReply {
    private weak var window: NSWindow?
    private let engine = Engine()
    private let preferences = UserDefaults.standard
    #if TESTING
    private let clipboard = NSPasteboard.withUniqueName()
    #else
    private let clipboard = NSPasteboard.general
    #endif
    private var copiedChange: Int?
    private var presenting = false
    private(set) var hasDraft = false
    var hidesOnDeactivate: Bool { preferences.bool(forKey: "privacy") }
    static let index = Bundle.main.resourceURL!.appendingPathComponent("ui/index.html")
    private static let actions: Set<String> = [
        "start", "refresh", "switch", "browse", "reconnect", "libraries", "newLibrary", "rename", "connect",
        "search", "get", "create", "edit", "correct", "approve", "reject", "retract",
        "signal", "waiting", "compare", "renew", "sources", "permissions", "scan", "readPage", "evidence", "export", "verify",
        "restore", "agents", "issue", "revoke", "tasks"
    ]

    init(window: NSWindow) {
        self.window = window
        #if TESTING
        preferences.set("dark", forKey: "theme")
        preferences.set(false, forKey: "privacy")
        preferences.set(false, forKey: "reduceMotion")
        #endif
    }

    func appearance() {
        switch preferences.string(forKey: "theme") {
        case "light": window?.appearance = NSAppearance(named: .aqua)
        case "system": window?.appearance = nil
        default: window?.appearance = NSAppearance(named: .darkAqua)
        }
    }

    private var settings: JSONObject {
        ["theme": preferences.string(forKey: "theme") ?? "dark",
         "reduceMotion": preferences.bool(forKey: "reduceMotion"),
         "privacy": preferences.bool(forKey: "privacy")]
    }

    private func savePreferences(_ args: JSONObject) {
        if let theme = args["theme"] as? String, ["system", "dark", "light"].contains(theme) {
            preferences.set(theme, forKey: "theme")
        }
        for option in ["reduceMotion", "privacy"] {
            if let enabled = args[option] as? Bool { preferences.set(enabled, forKey: option) }
        }
        appearance()
    }

    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage,
                               replyHandler: @escaping NativeReply) {
        guard message.frameInfo.isMainFrame, let url = message.webView?.url,
              url.isFileURL, url.standardizedFileURL.path == Self.index.standardizedFileURL.path,
              let request = message.body as? JSONObject, let action = request["action"] as? String else {
            replyHandler(nil, "untrusted_frame")
            return
        }
        let args = request["args"] as? JSONObject ?? [:]
        if action == "draft" {
            hasDraft = args["dirty"] as? Bool == true
            replyHandler(["ok": true, "value": hasDraft], nil)
            return
        }
        if action == "preferences" {
            savePreferences(args)
            replyHandler(["ok": true, "value": settings], nil)
            return
        }
        guard Self.actions.contains(action) else {
            replyHandler(["ok": false, "error": "unknown_action"], nil)
            return
        }
        if ["connect", "reconnect", "export", "verify", "restore"].contains(action) {
            guard !presenting else {
                replyHandler(["ok": false, "error": "busy"], nil)
                return
            }
            presenting = true
            pick(action, args: args) { [weak self] file, graph in
                self?.presenting = false
                guard let self, let file else {
                    replyHandler(["ok": false, "error": "cancelled"], nil)
                    return
                }
                var packet: JSONObject = ["request": request, "selected": file.path]
                if let graph { packet["graph"] = graph.path }
                self.engine.run(packet) { replyHandler($0, nil) }
            }
            return
        }
        let format = (args["format"] as? String) ?? "json"
        guard action != "issue" || ["json", "toml"].contains(format) else {
            replyHandler(["ok": false, "error": "invalid_request"], nil)
            return
        }
        engine.run(["request": request]) { [self] result in
            guard action == "issue", result["ok"] as? Bool == true else {
                replyHandler(result, nil)
                return
            }
            guard var grant = result["value"] as? JSONObject,
                  let token = grant.removeValue(forKey: "token") as? String,
                  let id = grant["id"] as? String, let scopes = grant["scopes"] as? [String],
                  let path = Bundle.main.executablePath, let workspace = request["workspace"] as? String else {
                replyHandler(["ok": false, "error": "invalid_grant"], nil)
                return
            }
            let config = MCPConfiguration(command: path, name: "lindy-" + id.prefix(8), token: token)
            let fields = grant
            DispatchQueue.global(qos: .userInitiated).async {
                let count = Engine.checkMCP(config, scopes: scopes)
                DispatchQueue.main.async {
                    guard let count, let text = config.formatted(as: format), self.copyConfiguration(text) else {
                        let revoke: JSONObject = ["action": "revoke", "workspace": workspace, "args": ["id": id]]
                        self.engine.run(["request": revoke]) { result in
                            let revoked = result["ok"] as? Bool == true
                            let error = revoked ? (count == nil ? "mcp_check_failed" : "clipboard_failed") : "revoke_required"
                            replyHandler(["ok": false, "error": error], nil)
                        }
                        return
                    }
                    var output = fields
                    output["toolCount"] = count
                    replyHandler(["ok": true, "value": output], nil)
                }
            }
        }
    }

    private func pick(_ action: String, args: JSONObject, completion: @escaping (URL?, URL?) -> Void) {
        guard let window else { completion(nil, nil); return }
        if action == "export" {
            let save = NSSavePanel()
            save.allowedContentTypes = [.zip]
            save.nameFieldStringValue = "Lindy-\(Date.now.formatted(.iso8601.year().month().day())).zip"
            save.canCreateDirectories = true
            save.message = "备份包含记忆、任务和权限信息，请存放在安全的私人目录。"
            save.beginSheetModal(for: window) { completion($0 == .OK ? save.url : nil, nil) }
            return
        }
        if action == "connect" || action == "reconnect" {
            pickGraph(window, restoring: action == "reconnect") { completion($0, nil) }
            return
        }
        let panel = NSOpenPanel()
        panel.allowedContentTypes = [.zip]
        panel.canChooseDirectories = false
        panel.allowsMultipleSelection = false
        panel.message = action == "verify" ? "选择 Lindy 备份以检查完整性" : "只选择自己创建或信任的 Lindy 备份"
        panel.beginSheetModal(for: window) { result in
            guard result == .OK, let url = panel.url else { completion(nil, nil); return }
            if action == "restore", args["external"] as? Bool == true {
                self.pickGraph(window, restoring: true) { completion($0 == nil ? nil : url, $0) }
            } else {
                completion(url, nil)
            }
        }
    }

    private func pickGraph(_ window: NSWindow, restoring: Bool, completion: @escaping (URL?) -> Void) {
        let panel = NSOpenPanel()
        panel.canChooseFiles = false
        panel.canChooseDirectories = true
        panel.allowsMultipleSelection = false
        panel.canCreateDirectories = false
        panel.message = restoring ? "选择原笔记库。将按保存的权限读取对应页面以核对身份。" :
            "选择含有 pages 或 journals 的笔记库。首次连接只建立目录。"
        panel.prompt = restoring ? "核对并恢复" : "连接笔记库"
        panel.beginSheetModal(for: window) { completion($0 == .OK ? panel.url : nil) }
    }

    private func copyConfiguration(_ text: String) -> Bool {
        let item = NSPasteboardItem()
        guard item.setString(text, forType: .string) else { return false }
        item.setData(Data(), forType: .init("org.nspasteboard.ConcealedType"))
        item.setData(Data(), forType: .init("org.nspasteboard.TransientType"))
        let board = clipboard
        board.clearContents()
        guard board.writeObjects([item]) else { return false }
        let change = board.changeCount
        copiedChange = change
        DispatchQueue.main.asyncAfter(deadline: .now() + 60) { [weak self] in
            guard self?.copiedChange == change else { return }
            self?.clearClipboard()
        }
        return true
    }

    private func clearClipboard() {
        guard let change = copiedChange else { return }
        copiedChange = nil
        if clipboard.changeCount == change { clipboard.clearContents() }
    }

    func stop() {
        clearClipboard()
        engine.stop()
    }
}
