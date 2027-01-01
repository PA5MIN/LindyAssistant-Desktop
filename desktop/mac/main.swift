import AppKit
import WebKit

if CommandLine.arguments.dropFirst().first == "--mcp" {
    Engine.serveMCP()
}

final class AppWindow: NSWindow {
    override func sendEvent(_ event: NSEvent) {
        if event.type == .leftMouseDown, !styleMask.contains(.fullScreen) {
            let point = event.locationInWindow
            let offset = frame.height - point.y
            if offset < 32 && point.x > 91 && point.x < 186 {
                if event.clickCount == 2 { performZoom(nil) } else { performDrag(with: event) }
                return
            }
        }
        super.sendEvent(event)
    }
}

final class AppDelegate: NSObject, NSApplicationDelegate, NSWindowDelegate, WKNavigationDelegate {
    private var window: AppWindow!
    private var web: WKWebView!
    private var bridge: Bridge!
    private var loaded = false
    private var activationID = 0
    private var cover: NSView?
    private var crashed = false
    #if TESTING
    private var testHarness: UITestHarness?
    #endif

    func applicationDidFinishLaunching(_ notification: Notification) {
        let visible = NSScreen.main?.visibleFrame ?? NSRect(x: 0, y: 0, width: 1440, height: 900)
        let size = NSSize(width: min(1440, visible.width - 40), height: min(904, visible.height - 36))
        window = AppWindow(contentRect: NSRect(origin: .zero, size: size),
                           styleMask: [.titled, .closable, .miniaturizable, .resizable, .fullSizeContentView],
                           backing: .buffered, defer: false)
        window.title = "Lindy"
        window.titleVisibility = .hidden
        window.titlebarAppearsTransparent = true
        window.isReleasedWhenClosed = false
        window.isMovableByWindowBackground = true
        window.backgroundColor = NSColor(calibratedWhite: 0.065, alpha: 1)
        window.minSize = NSSize(width: 980, height: 640)
        window.delegate = self
        NSWindow.allowsAutomaticWindowTabbing = false
        window.center()
        #if !TESTING
        window.setFrameAutosaveName("LindyMain")
        #endif
        let configuration = WKWebViewConfiguration()
        configuration.websiteDataStore = .nonPersistent()
        configuration.preferences.javaScriptCanOpenWindowsAutomatically = false
        configuration.preferences.isFraudulentWebsiteWarningEnabled = false
        configuration.websiteDataStore.httpCookieStore.setCookiePolicy(.disallow)
        configuration.allowsAirPlayForMediaPlayback = false
        bridge = Bridge(window: window)
        bridge.appearance()
        configuration.userContentController.addScriptMessageHandler(bridge, contentWorld: .page, name: "lindy")
        #if TESTING
        testHarness = UITestHarness(window: window, configuration: configuration)
        #endif
        web = WKWebView(frame: .zero, configuration: configuration)
        web.underPageBackgroundColor = window.backgroundColor
        web.navigationDelegate = self
        web.allowsMagnification = false
        web.allowsBackForwardNavigationGestures = false
        web.allowsLinkPreview = false
        web.autoresizingMask = [.width, .height]
        web.setAccessibilityLabel("Lindy 记忆工作区")
        window.contentView = web
        setupMenus()
        window.makeKeyAndOrderFront(nil)
        window.makeFirstResponder(web)
        #if !TESTING
        NSApp.activate(ignoringOtherApps: true)
        #endif
        load()
    }

    private func load() {
        loaded = false
        web.loadFileURL(Bridge.index, allowingReadAccessTo: Bridge.index.deletingLastPathComponent())
    }

    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction,
                 decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        guard action.targetFrame?.isMainFrame == true, let url = action.request.url,
              url.isFileURL, url.standardizedFileURL.path == Bridge.index.standardizedFileURL.path else {
            decisionHandler(.cancel)
            return
        }
        decisionHandler(.allow)
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        loaded = true
        #if !TESTING
        if !NSApp.isActive { coverIfNeeded() }
        #endif
        #if TESTING
        testHarness?.start(in: webView)
        #endif
    }

    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) {
        if crashed {
            let alert = NSAlert()
            alert.messageText = "无法恢复记忆界面"
            alert.informativeText = "请重新打开 Lindy。已保存的记忆仍在本机。"
            alert.beginSheetModal(for: window) { _ in NSApp.terminate(nil) }
        } else {
            crashed = true
            load()
        }
    }

    private func allowClosing() -> Bool {
        guard bridge?.hasDraft == true else { return true }
        let alert = NSAlert()
        alert.messageText = "放弃未保存的修改？"
        alert.informativeText = "退出后，本次未保存的内容将丢失。"
        alert.addButton(withTitle: "继续编辑")
        alert.addButton(withTitle: "放弃并退出")
        return alert.runModal() == .alertSecondButtonReturn
    }

    func windowShouldClose(_ sender: NSWindow) -> Bool {
        if !allowClosing() { return false }
        window.delegate = nil
        return true
    }

    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {
        if window?.delegate == nil { return .terminateNow }
        return allowClosing() ? .terminateNow : .terminateCancel
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }

    func applicationWillTerminate(_ notification: Notification) {
        bridge?.stop()
    }

    private func coverIfNeeded() {
        guard bridge?.hidesOnDeactivate == true, let content = window?.contentView, cover == nil else { return }
        let mask = NSView(frame: content.bounds)
        mask.autoresizingMask = [.width, .height]
        mask.wantsLayer = true
        mask.layer?.backgroundColor = NSColor(srgbRed: 0.07, green: 0.08, blue: 0.11, alpha: 1).cgColor
        let message = NSTextField(labelWithString: "Lindy  ·  内容已隐藏")
        message.translatesAutoresizingMaskIntoConstraints = false
        message.font = NSFont.systemFont(ofSize: 17, weight: .medium)
        message.textColor = .white
        mask.addSubview(message)
        NSLayoutConstraint.activate([message.centerXAnchor.constraint(equalTo: mask.centerXAnchor),
                                     message.centerYAnchor.constraint(equalTo: mask.centerYAnchor)])
        content.addSubview(mask, positioned: .above, relativeTo: nil)
        cover = mask
        mask.displayIfNeeded()
    }

    func applicationDidBecomeActive(_ notification: Notification) {
        activationID += 1
        let current = activationID
        guard loaded else {
            cover?.removeFromSuperview()
            cover = nil
            return
        }
        web.callAsyncJavaScript("await window.Lindy?.command('activate')", arguments: [:],
                                in: nil, in: .page) { [weak self] _ in
            guard let self, NSApp.isActive, self.activationID == current else { return }
            self.cover?.removeFromSuperview()
            self.cover = nil
        }
    }

    func applicationDidResignActive(_ notification: Notification) {
        activationID += 1
        coverIfNeeded()
        send("deactivate")
    }
    func windowDidEnterFullScreen(_ notification: Notification) { send("fullscreen") }
    func windowDidExitFullScreen(_ notification: Notification) { send("windowed") }

    private func send(_ command: String) {
        if !loaded { return }
        web.callAsyncJavaScript("window.Lindy?.command(name)", arguments: ["name": command],
                                in: nil, in: .page, completionHandler: nil)
    }

    @objc private func invoke(_ sender: NSMenuItem) {
        if let name = sender.representedObject as? String { send(name) }
    }

    private func setupMenus() {
        let bar = NSMenu()
        NSApp.mainMenu = bar
        func addMenu(_ title: String) -> NSMenu {
            let holder = NSMenuItem(title: title, action: nil, keyEquivalent: "")
            let menu = NSMenu(title: title)
            holder.submenu = menu
            bar.addItem(holder)
            return menu
        }
        func command(_ menu: NSMenu, _ label: String, _ name: String, _ key: String = "",
                     _ modifiers: NSEvent.ModifierFlags = [.command]) {
            let entry = menu.addItem(withTitle: label, action: #selector(invoke(_:)), keyEquivalent: key)
            entry.representedObject = name
            entry.target = self
            entry.keyEquivalentModifierMask = modifiers
        }
        let app = addMenu("Lindy")
        command(app, "关于 Lindy", "about")
        app.addItem(.separator())
        command(app, "设置…", "settings", ",")
        app.addItem(.separator())
        app.addItem(withTitle: "隐藏 Lindy", action: #selector(NSApplication.hide(_:)), keyEquivalent: "h")
        app.addItem(withTitle: "隐藏其他应用", action: #selector(NSApplication.hideOtherApplications(_:)), keyEquivalent: "h")
            .keyEquivalentModifierMask = [.option, .command]
        app.addItem(withTitle: "全部显示", action: #selector(NSApplication.unhideAllApplications(_:)), keyEquivalent: "")
        app.addItem(.separator())
        app.addItem(withTitle: "退出 Lindy", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        let file = addMenu("文件")
        command(file, "新建记忆…", "new", "n")
        command(file, "切换记忆库…", "workspaces", "o")
        command(file, "连接笔记库…", "connect", "o", [.shift, .command])
        command(file, "导出备份…", "backup", "s", [.shift, .command])
        file.addItem(.separator())
        file.addItem(withTitle: "关闭窗口", action: #selector(NSWindow.performClose(_:)), keyEquivalent: "w")
        let edit = addMenu("编辑")
        for (name, action, key) in [("撤销", "undo:", "z"), ("重做", "redo:", "Z"),
                                     ("剪切", "cut:", "x"), ("拷贝", "copy:", "c"),
                                     ("粘贴", "paste:", "v"), ("全选", "selectAll:", "a")] {
            edit.addItem(withTitle: name, action: Selector(action), keyEquivalent: key)
        }
        edit.addItem(.separator())
        command(edit, "搜索记忆", "search", "k")
        command(edit, "查找", "search", "f")
        let view = addMenu("显示")
        for (i, item) in [("记忆星图", "atlas"), ("全部记忆", "library"), ("待确认", "inbox"),
                          ("时间线", "timeline"), ("笔记来源", "sources"), ("Agent 连接", "agents")].enumerated() {
            command(view, item.0, item.1, "\(i + 1)")
        }
        view.addItem(.separator())
        command(view, "切换侧边栏", "sidebar", "s", [.command, .control])
        command(view, "切换详情", "inspector", "i", [.command, .option])
        command(view, "刷新", "refresh", "r")
        command(view, "居中星图", "fit", "0")
        let windows = addMenu("窗口")
        windows.addItem(withTitle: "最小化", action: #selector(NSWindow.performMiniaturize(_:)), keyEquivalent: "m")
        windows.addItem(withTitle: "缩放", action: #selector(NSWindow.performZoom(_:)), keyEquivalent: "")
        NSApp.windowsMenu = windows
        let help = addMenu("帮助")
        command(help, "Lindy 使用指南", "help", "/")
    }
}

signal(SIGPIPE, SIG_IGN)
let application = NSApplication.shared
let delegate = AppDelegate()
application.setActivationPolicy(.regular)
application.delegate = delegate
application.run()
