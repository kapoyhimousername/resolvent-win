// The Resolvent window: sidebar, pages, the opening panel while the network is read, and the safety checks.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Effects
import "parts"
import "pages"

Window {
    id: win
    // Microsoft's naming guidance: the app name alone, or "document - app" while a document is open. Here
    // the document is the test shown on the Results page.
    property string documentTitle: ""
    title: page === "results" && documentTitle !== "" ? documentTitle + " - Resolvent" : "Resolvent"
    width: 1280; height: 860
    minimumWidth: 480; minimumHeight: 400
    visible: false
    onClosing: keeper.save()
    // Keyboard use: when Tab moves to a control outside the visible part of a page, scroll it into view.
    onActiveFocusItemChanged: {
        var item = activeFocusItem
        if (!item) return
        for (var p = item.parent; p; p = p.parent) {
            if (p.contentY !== undefined && p.contentHeight !== undefined && p.height > 0 && p.contentHeight > p.height) {
                var r = item.mapToItem(p.contentItem, 0, 0)
                var margin = 16
                if (r.y < p.contentY + margin) p.contentY = Math.max(0, r.y - margin)
                else if (r.y + item.height > p.contentY + p.height - margin)
                    p.contentY = Math.min(p.contentHeight - p.height, r.y + item.height - p.height + margin)
                return
            }
        }
    }
    color: theme.c.canvas
    // Colors for the built-in controls (tooltips, scroll bars, the busy circle).
    palette.window: theme.c.solid
    palette.windowText: theme.c.tx
    palette.base: theme.c.solid
    palette.text: theme.c.tx
    palette.button: theme.c.card2
    palette.buttonText: theme.c.tx
    palette.toolTipBase: theme.c.solid
    palette.toolTipText: theme.c.tx
    palette.mid: theme.c.stroke2
    palette.dark: theme.c.tx3
    palette.highlight: theme.c.acc
    palette.highlightedText: theme.c.accTx

    // ---- shared state, filled by the engine
    property var catalog: null        // resolvers, profiles, devices, settings
    property var detected: null       // snapshot, network, wifi
    property var safety: null         // report, intercept
    property string page: "test"
    property bool running: false
    property bool busy: !backend.ready || !catalog || !detected
    property var pending: ({})        // request id -> callback
    readonly property bool compact: width < 900

    function call(cmd, params, cb) {
        var id = backend.call(cmd, params || {})
        if (cb) pending[id] = cb
        return id
    }
    Connections {
        target: backend
        function onReplied(id, ok, data) {
            var cb = win.pending[id]
            if (cb) { delete win.pending[id]; cb(ok, JSON.parse(data)) }
        }
        function onReadyChanged() {
            if (backend.ready) {
                win.call("config", {}, function (ok, d) { if (ok) win.catalog = d; else win.fatal = d })
                win.detect()
                win.call("watch", {})
            }
        }
        function onEngineFailed(reason) { win.fatal = reason }
        function onNetworkEvent(d) {
            // During a test the page keeps the network it started with. The engine decides whether the test goes on.
            if (d.test_running) return
            win.detected = null; win.detect()
        }
    }
    property string fatal: ""
    property var runInfo: null        // the reply to "start": run folder, estimate, skipped
    property var lastRun: ""          // the folder name of the test that finished last
    function startChecks(profile, choices, scope) { checks.begin(profile, choices, scope) }
    function editNetwork(n) { netEditor.edit(n) }
    function openSettings(section, scope) { settingsPage.scope = scope || "main"; settingsPage.show(section); page = "settings" }
    function runStarted(info) { runInfo = info; running = true; page = "running" }
    function detect() {
        win.call("detect", {}, function (ok, d) { if (!ok) { win.fatal = d; return }
            win.detected = d
            // the section can move with the PC to another network and back
            if (win.router.open) win.call("router_state", {}, function (ok2, st) { if (ok2) win.setRouter(st) })
        })
    }

    // ---- the hidden section for the owner's router. Closed until the PIN was entered, and again after a restart.
    property var router: ({open: false})            // router/section.py, state()
    property var routerCatalog: null
    readonly property bool routerHere: router.open && !!router.here && !!router.set_up
    function setRouter(st) {
        var opened = st.open && !router.open
        router = st
        if (!st.open) { routerCatalog = null; if (page === "router") page = "test"; return }
        if (st.set_up) win.call("config", {scope: "router"}, function (ok, d) { if (ok) win.routerCatalog = d })
        if (opened) page = "router"
    }
    function checkRouter() { routerPage.check() }
    readonly property bool reminding: side.reminding        // the version number shimmers (Sidebar.qml)
    property int knocks: 0                          // presses on the version number in About
    Timer { id: knockTimer; interval: 3000; onTriggered: win.knocks = 0 }
    function knock() {
        knocks += 1; knockTimer.restart()
        if (knocks < 7) return
        knocks = 0
        if (router.open) page = "router"; else unlock.begin()
    }

    // ---- canvas tint over Mica (opaque when Mica is not available)
    // ---- Mica: the blurred wallpaper at this window's place on the desktop, under the theme's tint. It
    // moves against the window as the window moves, and turns into the plain color when the window is
    // inactive, when transparency effects are off, or when Battery Saver is on (as Microsoft's Mica does).
    readonly property bool micaShown: theme.mica && backdrop.source !== "" && win.active
    Image {
        objectName: "micaPicture"
        source: backdrop.source
        cache: false; asynchronous: true; smooth: true; mipmap: false
        fillMode: Image.Stretch
        x: backdrop.desk.x - win.x; y: backdrop.desk.y - win.y
        width: backdrop.desk.width; height: backdrop.desk.height
        visible: theme.mica && backdrop.source !== ""
    }
    Rectangle {
        anchors.fill: parent; color: theme.c.canvas
        opacity: win.micaShown ? theme.micaOverlay : 1
        Behavior on opacity { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
    }

    Item {
        id: shell
        objectName: "shell"
        anchors.fill: parent
        // While the opening panel covers the window, the page behind it takes no clicks, hover (tooltips),
        // or Tab: the panel is only drawn on top and does not stop input by itself.
        enabled: !opening.visible
        RowLayout {
            anchors.fill: parent
            spacing: 0
            Sidebar {
                id: side
                Layout.fillHeight: true
                Layout.preferredWidth: win.compact ? 64 : 228
                compact: win.compact
                page: win.page
                app: win
                onNavigate: function (p) { win.page = p }
            }
            // The content sheet: a translucent layer over Mica, so the glass cards on it read as glass, and
            // opaque when Mica is not shown. A page that comes in slides from the side of the sidebar it lies
            // on, out of a light blur, and its cards follow from the top down (parts/Swap.qml).
            Rectangle {
                Layout.fillWidth: true; Layout.fillHeight: true
                color: win.micaShown ? theme.c.sheet : theme.c.win
                radius: 10
                border.color: theme.c.stroke
                clip: true
                LightField {
                    anchors.fill: parent
                    pageIndex: pages.currentIndex
                    pointer: sheetHover.point.position; pointerIn: sheetHover.hovered
                }
                HoverHandler { id: sheetHover }   // only watches the pointer, for the light field's lean
                StackLayout {
                    id: pages
                    anchors.fill: parent
                    currentIndex: ["test", "running", "results", "router", "settings", "about"].indexOf(win.page)
                    TestPage { app: win; closed: win.routerHere }
                    RunningPage { id: runningPage; app: win }
                    ResultsPage { app: win }
                    RouterPage { id: routerPage; app: win }
                    SettingsPage { id: settingsPage; app: win }
                    AboutPage { app: win }
                }
                Swap { target: pages; index: pages.currentIndex; vertical: true }   // outside: a StackLayout child is a page
            }
        }
    }

    // ---- the opening panel and the dialogs: the window behind them is blurred (frosted), so the panel in
    // front is the one thing in focus. The blur eases in and out with a dialog.
    readonly property bool veiled: opening.visible || checks.shown || netEditor.visible || resolverEditor.visible || unlock.visible || offline.visible
    property real veil: veiled ? 1 : 0
    Behavior on veil { enabled: motion.on; NumberAnimation { duration: motion.slow; easing.type: Easing.OutCubic } }
    // The picture takes the place of the window while it is blurred. Without that, sharp text shines through where the
    // window has no background of its own (the sidebar).
    readonly property bool blurred: veil > 0.01 && GraphicsInfo.api !== GraphicsInfo.Software
    ShaderEffectSource { id: still; anchors.fill: shell; sourceItem: win.blurred ? shell : null; hideSource: win.blurred; live: true; visible: false }
    MultiEffect {
        anchors.fill: shell
        source: still
        visible: win.blurred
        blurEnabled: true; blur: opening.visible ? 1.0 : 0.55 * win.veil; blurMax: 48
    }
    Rectangle {
        id: opening
        anchors.fill: parent
        visible: win.busy
        color: theme.c.scrim
        // A solid card holds the text, so it reads well whether or not the blur behind it is drawn (the
        // blur needs the graphics card; the software renderer leaves it out).
        Rectangle {
            anchors.centerIn: parent
            width: openingBody.width + 64
            height: openingBody.implicitHeight + 56
            radius: 14
            color: theme.c.solid
            border.color: theme.c.stroke2
            Rectangle {                // the top sheen that gives the panel its thickness
                anchors { left: parent.left; right: parent.right; top: parent.top; margins: 1 }
                height: 36; radius: 13
                gradient: Gradient {
                    GradientStop { position: 0; color: Qt.rgba(1, 1, 1, theme.dark ? 0.07 : 0.8) }
                    GradientStop { position: 1; color: Qt.rgba(1, 1, 1, 0) }
                }
            }
        }
        ColumnLayout {
            id: openingBody
            anchors.centerIn: parent
            width: Math.min(420 * theme.text, parent.width - 96)
            spacing: 14
            // The logo gives up room first when the window is short (large text in a small Snap zone).
            Logo {
                kind: "complete"
                size: Math.max(0, Math.min(144, opening.height - 56 - 32 - 3 * openingBody.spacing
                                              - openingTitle.implicitHeight - openingText.implicitHeight
                                              - (openingSpin.visible ? openingSpin.implicitHeight : 0)))
                visible: size >= 48
                Layout.preferredWidth: size; Layout.preferredHeight: size
                Layout.alignment: Qt.AlignHCenter
            }
            Text { id: openingTitle; text: win.fatal !== "" ? "Resolvent could not start" : "Detecting your network"
                   color: theme.c.tx; font.pixelSize: Math.round(20 * theme.text); font.weight: Font.DemiBold
                   Layout.fillWidth: true; wrapMode: Text.Wrap; horizontalAlignment: Text.AlignHCenter }
            Para { id: openingText; horizontalAlignment: Text.AlignHCenter; small: true
                   text: win.fatal !== "" ? win.fatal
                         : !backend.ready ? "Starting the test engine…"
                         : !win.catalog ? "Loading the resolver list…"
                         : "Detecting the router, DNS servers and internet provider… This takes about 5 seconds." }
            // a small radar scope that listens while the network is read (red and still if the start failed)
            Radar {
                id: openingSpin
                visible: opening.height > 300
                implicitWidth: 72; implicitHeight: 72
                Layout.preferredWidth: 72; Layout.preferredHeight: 72; Layout.alignment: Qt.AlignHCenter
                rings: 3; spokes: 8; ticks: 0; strength: 1.2
                tint: win.fatal !== "" ? theme.c.red : theme.c.acc
                sweep: win.fatal === "" && opening.visible
            }
        }
    }

    SafetyChecks { id: checks; app: win }
    UnlockDialog { id: unlock; objectName: "unlockDialog"; app: win; behind: shell }
    OfflineDialog { id: offline; objectName: "offlineDialog"; app: win; behind: shell; waiting: runningPage.waiting }
    NetworkEditor { id: netEditor; objectName: "networkEditor"; app: win }
    ResolverEditor { id: resolverEditor; objectName: "resolverEditor"; app: win }
}
