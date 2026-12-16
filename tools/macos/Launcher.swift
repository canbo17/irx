// Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
//
// irExploitTool for macOS: the application around the engine.
//
// Starts the compiled engine (Contents/Resources/engine/irexploittool) on a free local port, shows a
// small "Starting" window until it answers, then shows the interface in the app's own window
// (WebKit, the engine Safari uses). Inside the window:
//   - downloads (results, figures) ask where to save with the usual Save dialog;
//   - links to other sites open in the default browser; the user guide opens in its own window;
//   - confirm prompts, file pickers and printing use the native dialogs.
// Closing the window or Quit stops the engine (after asking when processing is running). The
// engine also stops by itself when this program is gone (IRX_PARENT_PID), so it never
// keeps running in the background after a force quit.
//
// Build: tools/make_macos_app.py (swiftc, no Xcode project needed).

import AppKit
import Foundation
import WebKit

let appName = "irExploitTool"
let preferredPorts = Array(8800...8819)  // fixed range: the page keeps its settings per port
let startTimeout: TimeInterval = 240
// sites that must open inside the app window (sign-in pages that return to the app)
let inAppHosts = ["urs.earthdata.nasa.gov"]

final class AppDelegate: NSObject, NSApplicationDelegate, NSWindowDelegate, WKNavigationDelegate,
    WKUIDelegate, WKDownloadDelegate, WKScriptMessageHandler {
    private var engine: Process?
    private var port = 0
    private var ready = false
    private var quitting = false
    private var quitConfirmed = false
    private let started = Date()
    private var timer: Timer?
    private var startWindow: NSWindow?
    private var statusLabel: NSTextField?
    private var mainWindow: NSWindow?
    private var webView: WKWebView?
    private var extraWindows: [NSWindow] = []
    private var downloadTargets: [ObjectIdentifier: URL] = [:]
    private let logURL: URL

    override init() {
        let fm = FileManager.default
        let logs = fm.urls(for: .libraryDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("Logs/\(appName)")
        try? fm.createDirectory(at: logs, withIntermediateDirectories: true)
        logURL = logs.appendingPathComponent("engine.log")
        let previous = logs.appendingPathComponent("engine.previous.log")
        try? fm.removeItem(at: previous)
        try? fm.moveItem(at: logURL, to: previous)
        fm.createFile(atPath: logURL.path, contents: nil)
        super.init()
    }

    private var baseURL: URL { URL(string: "http://127.0.0.1:\(port)/")! }

    private func isLocal(_ url: URL?) -> Bool {
        guard let url else { return false }
        if ["blob", "data", "about"].contains(url.scheme ?? "") { return true }
        return (url.host == "127.0.0.1" || url.host == "localhost") && url.port == port
    }

    // MARK: start

    func applicationDidFinishLaunching(_ notification: Notification) {
        buildMenu()
        showStartWindow()
        guard let p = freePort() else {
            fail("No free local port between \(preferredPorts.first!) and \(preferredPorts.last!).")
            return
        }
        port = p
        startEngine()
        timer = Timer.scheduledTimer(withTimeInterval: 0.5, repeats: true) { [weak self] _ in
            self?.poll()
        }
    }

    private func freePort() -> Int? {
        for p in preferredPorts where portIsFree(p) { return p }
        return nil
    }

    private func portIsFree(_ p: Int) -> Bool {
        let fd = socket(AF_INET, SOCK_STREAM, 0)
        guard fd >= 0 else { return false }
        defer { close(fd) }
        var addr = sockaddr_in()
        addr.sin_len = UInt8(MemoryLayout<sockaddr_in>.size)
        addr.sin_family = sa_family_t(AF_INET)
        addr.sin_port = in_port_t(UInt16(p).bigEndian)
        addr.sin_addr.s_addr = inet_addr("127.0.0.1")
        let rc = withUnsafePointer(to: &addr) {
            $0.withMemoryRebound(to: sockaddr.self, capacity: 1) {
                Darwin.bind(fd, $0, socklen_t(MemoryLayout<sockaddr_in>.size))
            }
        }
        return rc == 0
    }

    private func startEngine() {
        guard let res = Bundle.main.resourceURL else { fail("The application is incomplete."); return }
        let p = Process()
        p.executableURL = res.appendingPathComponent("engine/irexploittool")
        p.arguments = ["serve", "--port", String(port)]
        var env = ProcessInfo.processInfo.environment
        env["IRX_PARENT_PID"] = String(getpid())
        env["PYTHONUNBUFFERED"] = "1"
        p.environment = env
        if let h = try? FileHandle(forWritingTo: logURL) {
            p.standardOutput = h
            p.standardError = h
        }
        p.terminationHandler = { [weak self] proc in
            DispatchQueue.main.async { self?.engineStopped(proc.terminationStatus) }
        }
        do {
            try p.run()
            engine = p
        } catch {
            fail("The engine could not be started: \(error.localizedDescription)")
        }
    }

    private func poll() {
        let waited = Date().timeIntervalSince(started)
        if waited > startTimeout {
            timer?.invalidate()
            fail("\(appName) did not start within \(Int(startTimeout)) seconds.")
            return
        }
        statusLabel?.stringValue = waited < 8
            ? "Starting…"
            : "Starting… \(Int(waited)) s. The first start after installing can take a minute."
        var req = URLRequest(url: baseURL.appendingPathComponent("api/health"))
        req.timeoutInterval = 1
        URLSession.shared.dataTask(with: req) { [weak self] _, resp, _ in
            guard (resp as? HTTPURLResponse)?.statusCode == 200 else { return }
            DispatchQueue.main.async { self?.engineReady() }
        }.resume()
    }

    private func engineReady() {
        guard !ready else { return }
        ready = true
        timer?.invalidate()
        showMainWindow()
        startWindow?.orderOut(nil)
    }

    // MARK: main window

    private func makeConfiguration() -> WKWebViewConfiguration {
        let c = WKWebViewConfiguration()
        c.websiteDataStore = .default()  // keeps the page's settings between starts
        c.preferences.javaScriptCanOpenWindowsAutomatically = true
        c.applicationNameForUserAgent = "irExploitTool/0.1"
        // window.print() is not handled by an embedded web view: route it to the native print panel
        let js = "window.print = function () { window.webkit.messageHandlers.print.postMessage(null); };"
        c.userContentController.addUserScript(
            WKUserScript(source: js, injectionTime: .atDocumentStart, forMainFrameOnly: true))
        c.userContentController.add(self, name: "print")
        return c
    }

    private func makeWebView(_ config: WKWebViewConfiguration) -> WKWebView {
        let w = WKWebView(frame: .zero, configuration: config)
        w.navigationDelegate = self
        w.uiDelegate = self
        w.allowsBackForwardNavigationGestures = false
        w.allowsMagnification = true
        if #available(macOS 13.3, *) {
            w.isInspectable = ProcessInfo.processInfo.environment["IRX_DEVTOOLS"] == "1"
        }
        return w
    }

    private func showMainWindow() {
        let w = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1440, height: 900),
                         styleMask: [.titled, .closable, .miniaturizable, .resizable],
                         backing: .buffered, defer: false)
        w.title = appName
        w.minSize = NSSize(width: 1024, height: 640)
        w.tabbingMode = .disallowed
        w.isReleasedWhenClosed = false
        w.delegate = self
        if let screen = NSScreen.main?.visibleFrame {  // first start: nearly the whole screen
            w.setFrame(screen.insetBy(dx: screen.width * 0.04, dy: screen.height * 0.04), display: false)
        }
        w.setFrameAutosaveName("MainWindow")  // later starts: where the user left it
        let web = makeWebView(makeConfiguration())
        w.contentView = web
        // IRX_START_PAGE (testing): open a given page, e.g. "results"
        let page = ProcessInfo.processInfo.environment["IRX_START_PAGE"] ?? ""
        web.load(URLRequest(url: page.isEmpty ? baseURL : URL(string: "#\(page)", relativeTo: baseURL)!))
        mainWindow = w
        webView = web
        w.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
    }

    @objc func showWindow() {
        if ready { mainWindow?.makeKeyAndOrderFront(nil) } else { startWindow?.makeKeyAndOrderFront(nil) }
    }

    @objc func openInBrowser() {
        if ready { NSWorkspace.shared.open(webView?.url.flatMap { isLocal($0) ? $0 : nil } ?? baseURL) }
    }

    @objc func reloadPage() { webView?.reload() }
    @objc func zoomIn() { webView.map { $0.pageZoom = min($0.pageZoom + 0.1, 2.0) } }
    @objc func zoomOut() { webView.map { $0.pageZoom = max($0.pageZoom - 0.1, 0.5) } }
    @objc func zoomReset() { webView?.pageZoom = 1.0 }

    @objc func showLog() {
        NSWorkspace.shared.activateFileViewerSelecting([logURL])
    }

    func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows flag: Bool) -> Bool {
        showWindow()
        return true
    }

    func applicationDockMenu(_ sender: NSApplication) -> NSMenu? {
        let m = NSMenu()
        m.addItem(withTitle: "Open in Browser", action: #selector(openInBrowser), keyEquivalent: "")
        return m
    }

    // MARK: navigation: local pages in the app, other sites in the default browser

    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction,
                 preferences: WKWebpagePreferences,
                 decisionHandler: @escaping (WKNavigationActionPolicy, WKWebpagePreferences) -> Void) {
        if action.shouldPerformDownload { decisionHandler(.download, preferences); return }
        let url = action.request.url
        let mainFrame = action.targetFrame?.isMainFrame ?? true
        if !mainFrame || isLocal(url) || inAppHosts.contains(url?.host ?? "") {
            decisionHandler(.allow, preferences)
            return
        }
        if let url, ["http", "https", "mailto"].contains(url.scheme ?? "") {
            NSWorkspace.shared.open(url)
        }
        decisionHandler(.cancel, preferences)
    }

    func webView(_ webView: WKWebView, decidePolicyFor response: WKNavigationResponse,
                 decisionHandler: @escaping (WKNavigationResponsePolicy) -> Void) {
        let disposition = (response.response as? HTTPURLResponse)?
            .value(forHTTPHeaderField: "Content-Disposition") ?? ""
        let attachment = disposition.lowercased().hasPrefix("attachment")
        decisionHandler(attachment || !response.canShowMIMEType ? .download : .allow)
    }

    func webView(_ webView: WKWebView, navigationAction: WKNavigationAction, didBecome download: WKDownload) {
        download.delegate = self
    }

    func webView(_ webView: WKWebView, navigationResponse: WKNavigationResponse, didBecome download: WKDownload) {
        download.delegate = self
    }

    // IRX_SNAPSHOT=<file.png> (testing): save a picture of the page once loaded, then quit
    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        guard webView === self.webView,
              let path = ProcessInfo.processInfo.environment["IRX_SNAPSHOT"] else { return }
        DispatchQueue.main.asyncAfter(deadline: .now() + 10) {
            webView.takeSnapshot(with: nil) { image, _ in
                if let tiff = image?.tiffRepresentation, let rep = NSBitmapImageRep(data: tiff),
                   let png = rep.representation(using: .png, properties: [:]) {
                    try? png.write(to: URL(fileURLWithPath: path))
                }
                self.quitConfirmed = true
                NSApp.terminate(nil)
            }
        }
    }

    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) {
        webView.reload()  // the page's process crashed: start it again
    }

    // target="_blank": the user guide and other local pages in a window of their own
    func webView(_ webView: WKWebView, createWebViewWith configuration: WKWebViewConfiguration,
                 for action: WKNavigationAction, windowFeatures: WKWindowFeatures) -> WKWebView? {
        guard let url = action.request.url else { return nil }
        if !isLocal(url) || url.scheme == "blob" {
            if ["http", "https", "mailto"].contains(url.scheme ?? "") { NSWorkspace.shared.open(url) }
            return nil
        }
        let w = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1000, height: 800),
                         styleMask: [.titled, .closable, .miniaturizable, .resizable],
                         backing: .buffered, defer: false)
        w.title = url.lastPathComponent == "manual.pdf" ? "\(appName) User Guide" : appName
        w.isReleasedWhenClosed = false
        w.delegate = self
        let child = makeWebView(configuration)
        w.contentView = child
        w.cascadeTopLeft(from: mainWindow?.frame.origin ?? .zero)
        w.center()
        w.makeKeyAndOrderFront(nil)
        extraWindows.append(w)
        return child
    }

    func webViewDidClose(_ webView: WKWebView) {
        webView.window?.close()
    }

    // MARK: dialogs

    func webView(_ webView: WKWebView, runJavaScriptAlertPanelWithMessage message: String,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping () -> Void) {
        let a = NSAlert()
        a.messageText = message
        a.addButton(withTitle: "OK")
        a.runModal()
        completionHandler()
    }

    func webView(_ webView: WKWebView, runJavaScriptConfirmPanelWithMessage message: String,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping (Bool) -> Void) {
        let a = NSAlert()
        a.messageText = message
        a.addButton(withTitle: "OK")
        a.addButton(withTitle: "Cancel")
        completionHandler(a.runModal() == .alertFirstButtonReturn)
    }

    func webView(_ webView: WKWebView, runJavaScriptTextInputPanelWithPrompt prompt: String,
                 defaultText: String?, initiatedByFrame frame: WKFrameInfo,
                 completionHandler: @escaping (String?) -> Void) {
        let a = NSAlert()
        a.messageText = prompt
        let field = NSTextField(frame: NSRect(x: 0, y: 0, width: 300, height: 24))
        field.stringValue = defaultText ?? ""
        a.accessoryView = field
        a.addButton(withTitle: "OK")
        a.addButton(withTitle: "Cancel")
        completionHandler(a.runModal() == .alertFirstButtonReturn ? field.stringValue : nil)
    }

    func webView(_ webView: WKWebView, runOpenPanelWith parameters: WKOpenPanelParameters,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping ([URL]?) -> Void) {
        let p = NSOpenPanel()
        p.allowsMultipleSelection = parameters.allowsMultipleSelection
        p.canChooseDirectories = parameters.allowsDirectories
        p.canChooseFiles = true
        if let w = webView.window {
            p.beginSheetModal(for: w) { completionHandler($0 == .OK ? p.urls : nil) }
        } else {
            completionHandler(p.runModal() == .OK ? p.urls : nil)
        }
    }

    // window.print() from the page (Export > Print)
    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) {
        guard message.name == "print", let web = message.webView, let w = web.window else { return }
        let info = NSPrintInfo.shared
        info.orientation = .landscape
        let op = web.printOperation(with: info)
        op.view?.frame = web.bounds
        op.runModal(for: w, delegate: self, didRun: #selector(printDone(_:success:context:)), contextInfo: nil)
    }

    @objc func printDone(_ op: NSPrintOperation, success: Bool, context: UnsafeMutableRawPointer?) {
        webView?.evaluateJavaScript("window.dispatchEvent(new Event('afterprint'))")
    }

    // MARK: downloads: ask where to save

    func download(_ download: WKDownload, decideDestinationUsing response: URLResponse,
                  suggestedFilename: String, completionHandler: @escaping (URL?) -> Void) {
        let p = NSSavePanel()
        p.nameFieldStringValue = suggestedFilename
        p.directoryURL = FileManager.default.urls(for: .downloadsDirectory, in: .userDomainMask).first
        p.canCreateDirectories = true
        let finish: (NSApplication.ModalResponse) -> Void = { [weak self] r in
            guard r == .OK, let url = p.url else { completionHandler(nil); return }
            try? FileManager.default.removeItem(at: url)  // the user already agreed to replace it
            self?.downloadTargets[ObjectIdentifier(download)] = url
            completionHandler(url)
        }
        if let w = download.webView?.window ?? mainWindow {
            p.beginSheetModal(for: w, completionHandler: finish)
        } else {
            finish(p.runModal())
        }
    }

    func downloadDidFinish(_ download: WKDownload) {
        downloadTargets.removeValue(forKey: ObjectIdentifier(download))
        NSApp.requestUserAttention(.informationalRequest)
    }

    func download(_ download: WKDownload, didFailWithError error: Error, resumeData: Data?) {
        downloadTargets.removeValue(forKey: ObjectIdentifier(download))
        let a = NSAlert()
        a.messageText = "The download failed"
        a.informativeText = error.localizedDescription
        a.runModal()
    }

    // MARK: quit

    func windowShouldClose(_ sender: NSWindow) -> Bool {
        guard sender === mainWindow else { return true }  // user guide etc.: just close
        if confirmQuit() {
            quitConfirmed = true
            NSApp.terminate(nil)
        }
        return false
    }

    func windowWillClose(_ notification: Notification) {
        if let w = notification.object as? NSWindow { extraWindows.removeAll { $0 === w } }
    }

    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {
        if quitConfirmed || !ready || quitting { return .terminateNow }
        return confirmQuit() ? .terminateNow : .terminateCancel
    }

    private func confirmQuit() -> Bool {
        let busy = runningJobs()
        guard busy > 0 else { return true }
        let a = NSAlert()
        a.messageText = "Processing is still running"
        a.informativeText = "\(busy) job\(busy == 1 ? " is" : "s are") still running. Quitting stops "
            + "\(busy == 1 ? "it" : "them"); finished results are kept."
        a.addButton(withTitle: "Keep Running")
        a.addButton(withTitle: "Quit Anyway")
        NSApp.activate(ignoringOtherApps: true)
        return a.runModal() == .alertSecondButtonReturn
    }

    private func runningJobs() -> Int {
        guard ready else { return 0 }
        var count = 0
        let done = DispatchSemaphore(value: 0)
        var req = URLRequest(url: baseURL.appendingPathComponent("api/jobs"))
        req.timeoutInterval = 2
        URLSession.shared.dataTask(with: req) { data, _, _ in
            defer { done.signal() }
            guard let data, let obj = try? JSONSerialization.jsonObject(with: data) else { return }
            let jobs = (obj as? [[String: Any]])
                ?? ((obj as? [String: Any])?["jobs"] as? [[String: Any]]) ?? []
            count = jobs.filter { ["queued", "running"].contains($0["state"] as? String ?? "") }.count
        }.resume()
        _ = done.wait(timeout: .now() + 3)
        return count
    }

    func applicationWillTerminate(_ notification: Notification) {
        quitting = true
        guard let p = engine, p.isRunning else { return }
        p.terminate()  // SIGTERM: the web server shuts down cleanly
        let deadline = Date().addingTimeInterval(5)
        while p.isRunning && Date() < deadline { usleep(100_000) }
        if p.isRunning { kill(p.processIdentifier, SIGKILL) }
    }

    private func engineStopped(_ status: Int32) {
        guard !quitting else { return }
        fail("\(appName) stopped unexpectedly (code \(status)).")
    }

    private func fail(_ message: String) {
        guard !quitting else { return }
        quitting = true
        timer?.invalidate()
        startWindow?.orderOut(nil)
        let a = NSAlert()
        a.alertStyle = .critical
        a.messageText = message
        a.informativeText = "Details are in the log file. Please send it with your question to "
            + "alicanbakir@calefamily.org."
        a.addButton(withTitle: "Quit")
        a.addButton(withTitle: "Show Log and Quit")
        NSApp.activate(ignoringOtherApps: true)
        if a.runModal() == .alertSecondButtonReturn { showLog() }
        if let p = engine, p.isRunning { p.terminate() }
        NSApp.terminate(nil)
    }

    // MARK: menus

    private func item(_ title: String, _ action: Selector?, _ key: String = "",
                      _ mods: NSEvent.ModifierFlags = .command) -> NSMenuItem {
        let i = NSMenuItem(title: title, action: action, keyEquivalent: key)
        i.keyEquivalentModifierMask = mods
        return i
    }

    private func submenu(_ main: NSMenu, _ title: String, _ items: [NSMenuItem]) {
        let top = NSMenuItem()
        main.addItem(top)
        let m = NSMenu(title: title)
        items.forEach { m.addItem($0) }
        top.submenu = m
    }

    private func buildMenu() {
        let main = NSMenu()
        submenu(main, appName, [
            item("About \(appName)", #selector(NSApplication.orderFrontStandardAboutPanel(_:))),
            .separator(),
            item("Hide \(appName)", #selector(NSApplication.hide(_:)), "h"),
            item("Hide Others", #selector(NSApplication.hideOtherApplications(_:)), "h", [.command, .option]),
            item("Show All", #selector(NSApplication.unhideAllApplications(_:))),
            .separator(),
            item("Quit \(appName)", #selector(NSApplication.terminate(_:)), "q"),
        ])
        submenu(main, "File", [
            item("Open in Browser", #selector(openInBrowser), "b", [.command, .shift]),
            item("Show Log", #selector(showLog)),
            .separator(),
            item("Close Window", #selector(NSWindow.performClose(_:)), "w"),
        ])
        // without an Edit menu, copy and paste do not work in the page's text fields
        submenu(main, "Edit", [
            item("Undo", Selector(("undo:")), "z"),
            item("Redo", Selector(("redo:")), "z", [.command, .shift]),
            .separator(),
            item("Cut", #selector(NSText.cut(_:)), "x"),
            item("Copy", #selector(NSText.copy(_:)), "c"),
            item("Paste", #selector(NSText.paste(_:)), "v"),
            item("Select All", #selector(NSText.selectAll(_:)), "a"),
        ])
        submenu(main, "View", [
            item("Reload", #selector(reloadPage), "r"),
            .separator(),
            item("Actual Size", #selector(zoomReset), "0"),
            item("Zoom In", #selector(zoomIn), "+"),
            item("Zoom Out", #selector(zoomOut), "-"),
            .separator(),
            item("Enter Full Screen", #selector(NSWindow.toggleFullScreen(_:)), "f", [.command, .control]),
        ])
        let windowItems = [
            item("Minimize", #selector(NSWindow.performMiniaturize(_:)), "m"),
            item("Zoom", #selector(NSWindow.performZoom(_:))),
            .separator(),
            item(appName, #selector(showWindow), "1"),
        ]
        submenu(main, "Window", windowItems)
        NSApp.mainMenu = main
        NSApp.windowsMenu = main.items.last?.submenu
    }

    // MARK: start window

    private func showStartWindow() {
        let w = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 440, height: 170),
                         styleMask: [.titled], backing: .buffered, defer: false)
        w.title = appName
        w.isReleasedWhenClosed = false
        let v = NSView(frame: w.contentRect(forFrameRect: w.frame))
        let icon = NSImageView(frame: NSRect(x: 24, y: 50, width: 80, height: 80))
        icon.image = NSApp.applicationIconImage
        v.addSubview(icon)
        let title = NSTextField(labelWithString: "\(appName) by CALE")
        title.font = .boldSystemFont(ofSize: 17)
        title.frame = NSRect(x: 124, y: 104, width: 300, height: 24)
        v.addSubview(title)
        let status = NSTextField(wrappingLabelWithString: "Starting…")
        status.frame = NSRect(x: 124, y: 52, width: 296, height: 44)
        status.textColor = .secondaryLabelColor
        v.addSubview(status)
        let spin = NSProgressIndicator(frame: NSRect(x: 124, y: 26, width: 200, height: 14))
        spin.isIndeterminate = true
        spin.style = .bar
        spin.startAnimation(nil)
        v.addSubview(spin)
        w.contentView = v
        w.center()
        w.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
        startWindow = w
        statusLabel = status
    }
}

let app = NSApplication.shared
let delegate = AppDelegate()
app.delegate = delegate
app.setActivationPolicy(.regular)
app.run()
