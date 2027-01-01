#if TESTING
import AppKit
import WebKit

final class UITestHarness: NSObject, WKScriptMessageHandlerWithReply {
    private let window: NSWindow
    private let script: String
    private let captures: URL
    private var started = false

    init(window: NSWindow, configuration: WKWebViewConfiguration) {
        let env = ProcessInfo.processInfo.environment
        guard let code = env["LINDY_UI_TEST_SCRIPT"], let target = env["LINDY_UI_CAPTURE"],
              let home = env["LINDY_DESKTOP_HOME"], home.hasSuffix("/synthetic-lindy"),
              let script = try? String(contentsOfFile: code, encoding: .utf8) else {
            fputs("Run scripts/test_macos_ui.py with synthetic fixtures.\n", stderr)
            exit(2)
        }
        self.window = window
        self.script = script
        self.captures = URL(fileURLWithPath: target, isDirectory: true)
        super.init()
        window.setContentSize(NSSize(width: 1440, height: 900))
        configuration.userContentController.addScriptMessageHandler(self, contentWorld: .page, name: "snapshot")
        DispatchQueue.main.asyncAfter(deadline: .now() + 100) {
            fputs("App UI test deadline exceeded.\n", stderr)
            exit(3)
        }
    }

    func start(in webView: WKWebView) {
        guard !started else { return }
        started = true
        webView.callAsyncJavaScript(script, arguments: [:], in: nil, in: .page) { result in
            switch result {
            case .success(let value):
                print(value)
                exit(0)
            case .failure(let error):
                print(error as NSError)
                print((error as NSError).userInfo)
                exit(1)
            }
        }
    }

    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage,
                               replyHandler: @escaping NativeReply) {
        guard let web = message.webView, let params = message.body as? JSONObject else {
            replyHandler(nil, "invalid_request")
            return
        }
        if let width = params["width"] as? Int, let height = params["height"] as? Int {
            window.setContentSize(NSSize(width: width, height: height))
        }
        guard let name = params["name"] as? String, name.allSatisfy({ $0.isLetter || $0.isNumber || $0 == "-" }) else {
            replyHandler([web.bounds.width, web.bounds.height], nil)
            return
        }
        let target = captures.appendingPathComponent(name + ".png")
        DispatchQueue.main.asyncAfter(deadline: .now() + .milliseconds(320)) {
            let config = WKSnapshotConfiguration()
            config.afterScreenUpdates = true
            web.takeSnapshot(with: config) { image, error in
                guard error == nil, let tiff = image?.tiffRepresentation,
                      let png = NSBitmapImageRep(data: tiff)?.representation(using: .png, properties: [:]) else {
                    replyHandler(nil, "snapshot_failed")
                    return
                }
                do {
                    try png.write(to: target)
                    replyHandler([web.bounds.width, web.bounds.height], nil)
                } catch {
                    replyHandler(nil, "snapshot_write_failed")
                }
            }
        }
    }
}
#endif
