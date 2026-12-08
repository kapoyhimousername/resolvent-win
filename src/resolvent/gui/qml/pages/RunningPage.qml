// The test in progress: overall progress, a live board of the fastest resolvers so far, events, and Stop.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../parts"

ScrollView {
    id: pg
    objectName: "runningPage"
    property var app: null
    property var prog: null
    property var board: []
    property var events: []
    property string state: "idle"        // idle | running | stopping | finished | failed
    property string detail: ""
    property var headline: []
    contentWidth: availableWidth
    readonly property real inner: Math.min(availableWidth - 48, 1100) - 40   // the width inside a card
    clip: true

    Connections {
        target: backend
        function onRunEvent(ev) {
            if (ev.type === "started") { pg.state = "running"; pg.events = []; pg.board = []; pg.prog = null; pg.headline = [] }
            else if (ev.type === "progress") { pg.prog = ev; if (ev.board) pg.board = ev.board.slice(0, 12) }
            else if (ev.type === "event" || ev.type === "unit-down") {
                var e = pg.events.slice(-30)
                e.push(ev.type === "event" ? (ev.what + (ev.detail ? ": " + ev.detail : "")) : ("Not tested: " + ev.label + " (" + ev.why + ")"))
                pg.events = e
            }
            else if (ev.type === "finished") {
                pg.state = "finished"; pg.headline = ev.headline || []; pg.detail = ev.stop_reason || ""
                pg.app.running = false
                pg.app.lastRun = ev.run_dir.split(/[\\/]/).pop()
            }
            else if (ev.type === "failed") { pg.state = "failed"; pg.detail = ev.detail; pg.app.running = false }
        }
    }
    readonly property real frac: prog && prog.planned > 0 ? Math.min(1, prog.queries / prog.planned) : 0
    // The same progress on the app's taskbar button: green while running, yellow while stopping, red when
    // the test failed, and none when it finished or no test runs.
    function showOnTaskbar() {
        if (typeof keeper === "undefined") return
        if (state === "running") keeper.taskbar(prog && prog.phase === "dns" ? frac : -1, prog && prog.phase === "dns" ? "normal" : "indeterminate")
        else if (state === "stopping") keeper.taskbar(frac, "paused")
        else if (state === "failed") keeper.taskbar(1, "error")
        else keeper.taskbar(-1, "none")
    }
    onStateChanged: {
        showOnTaskbar()
        if ((state === "finished" || state === "failed") && typeof keeper !== "undefined") keeper.flash()
    }
    onFracChanged: showOnTaskbar()
    function phaseText() {
        if (!prog) return "Opening connections to the resolvers."
        if (prog.phase === "probes") return "The DNS queries are done. Resolvent is checking how near the answers are."
        if (prog.phase === "owners") return "Looking up who owns the answer addresses: " + prog.owners_done + " of " + prog.owners_total + "."
        return prog.queries.toLocaleString(Qt.locale(), "f", 0) + " of about " + prog.planned.toLocaleString(Qt.locale(), "f", 0) + " queries"
               + (prog.rounds > 1 ? ", round " + prog.round + " of " + prog.rounds : "") + "."
    }
    function clock(sec) { sec = Math.max(0, Math.round(sec)); var m = Math.floor(sec / 60), x = sec % 60
                          return m + ":" + (x < 10 ? "0" : "") + x }
    readonly property real boardMax: Math.max.apply(null, board.map(function (b) { return b.median_ms || 0 }).concat([1]))

    ColumnLayout {
        width: Math.min(pg.availableWidth - 48, 1100)
        x: (pg.availableWidth - width) / 2
        spacing: 16
        Item { Layout.preferredHeight: 8 }
        Card {
            Layout.fillWidth: true
            Heading {
                eyebrow: pg.state === "finished" ? "Done" : pg.state === "failed" ? "Stopped" : "Testing"
                title: pg.state === "finished" ? "The test is finished" : pg.state === "failed" ? "The test stopped with an error"
                       : (pg.app && pg.app.detected ? pg.app.detected.network.name : "")
                helpBody: "Resolvent asks the resolvers in a shuffled order, at a steady pace, so no resolver gets an easier moment than another. It pings your router every second, and queries sent while the router was slow are set aside for every resolver alike."
            }
            Para { visible: pg.state === "running" || pg.state === "stopping"; text: pg.phaseText() }
            // The gauge: time so far against the expected length on a radar dial, with the four numbers that
            // matter beside it (they move under it on a narrow window).
            GridLayout {
                visible: pg.state === "running" || pg.state === "stopping"
                Layout.fillWidth: true
                columns: pg.inner >= 620 * theme.text ? 2 : 1
                columnSpacing: 24; rowSpacing: 16
                Item {
                    id: gauge
                    readonly property real total: pg.prog && pg.prog.eta_s != null ? pg.prog.elapsed_s + pg.prog.eta_s : 0
                    Layout.preferredWidth: Math.round(Math.min(240 * theme.text, pg.inner))
                    Layout.preferredHeight: Layout.preferredWidth
                    Layout.alignment: Qt.AlignHCenter
                    Radar {
                        anchors.fill: parent
                        ticks: 60
                        progress: !pg.prog || pg.prog.phase !== "dns" ? (pg.prog ? 1 : 0) : pg.frac
                        arcColor: pg.state === "stopping" ? theme.c.amb : theme.c.acc
                        blips: pg.board.slice(0, 8).map(function (b, i) {
                            return {a: (i * 0.137 + 0.05) % 1, r: b.median_ms ? 0.2 + 0.75 * b.median_ms / pg.boardMax : 0.95, good: i === 0} })
                    }
                    Column {
                        anchors.centerIn: parent
                        width: parent.width * 0.62
                        spacing: 2
                        Text { width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap
                               text: pg.prog ? pg.clock(pg.prog.elapsed_s) + (gauge.total > 0 ? " of " + pg.clock(gauge.total) : "") : "0:00"
                               color: theme.c.tx; font.pixelSize: Math.round(22 * theme.text); font.weight: Font.Bold }
                        Text { width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap
                               text: !pg.prog ? "Starting" : pg.prog.phase !== "dns" ? "Checking the answers"
                                     : pg.prog.eta_s != null ? "about " + Math.max(1, Math.round(pg.prog.eta_s / 60)) + " min left" : "working"
                               color: theme.c.tx2; font.pixelSize: Math.round(12 * theme.text) }
                    }
                    Accessible.role: Accessible.ProgressBar
                    Accessible.name: "Test progress"
                }
                GridLayout {
                    Layout.fillWidth: true
                    columns: 2
                    columnSpacing: 10; rowSpacing: 10
                    uniformCellWidths: true
                    Repeater {
                        model: [
                            {k: "Lookups", v: pg.prog ? pg.prog.queries.toLocaleString(Qt.locale(), "f", 0) : "0",
                             s: pg.prog ? "of about " + pg.prog.planned.toLocaleString(Qt.locale(), "f", 0) : "", tone: "",
                             tip: "DNS lookups sent so far, of the number planned"},
                            {k: "Failed", v: pg.prog ? String(pg.prog.errors) : "0", s: pg.prog && pg.prog.queries > 0
                             ? (100 * pg.prog.errors / pg.prog.queries).toFixed(1) + "% of lookups" : "", tone: pg.prog && pg.prog.errors > 0 ? "warn" : "ok",
                             tip: "Lookups with no answer or an error. A resolver that fails often is paused for a minute."},
                            {k: "Time set aside", v: pg.prog ? Math.round(pg.prog.set_aside_s || 0) + " s" : "0 s",
                             s: pg.prog && pg.prog.ping_ms != null ? "router ping " + Math.round(pg.prog.ping_ms) + " ms" : "no router ping",
                             tone: "", tip: "Moments when the PC paused or most resolvers failed at once. Lookups from them count for no resolver. Slow router moments are set aside too, after the test."},
                            {k: "Pace", v: pg.prog ? pg.prog.rate.toFixed(1) + " per s" : "", s: pg.prog ? pg.prog.units_live + " addresses in the test" : "",
                             tone: "", tip: "Lookups per second, kept under the speed limits in Settings"}]
                        delegate: Rectangle {
                            required property var modelData
                            Layout.fillWidth: true
                            implicitHeight: tile.implicitHeight + 20
                            radius: 8; color: theme.c.card2; border.color: theme.c.stroke
                            HoverHandler { id: th }
                            ToolTip.visible: th.hovered; ToolTip.delay: 500; ToolTip.text: modelData.tip
                            ColumnLayout {
                                id: tile
                                anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 12 }
                                spacing: 1
                                Text { text: modelData.k.toUpperCase(); color: theme.c.tx3; font.pixelSize: Math.round(11 * theme.text)
                                       font.weight: Font.DemiBold; font.letterSpacing: 0.5; Layout.fillWidth: true; wrapMode: Text.Wrap }
                                Text { text: modelData.v; color: modelData.tone === "warn" ? theme.c.amb : theme.c.tx
                                       font.pixelSize: Math.round(20 * theme.text); font.weight: Font.Bold; Layout.fillWidth: true; wrapMode: Text.Wrap }
                                Text { visible: modelData.s !== ""; text: modelData.s; color: theme.c.tx3; font.pixelSize: Math.round(11 * theme.text)
                                       Layout.fillWidth: true; wrapMode: Text.Wrap }
                            }
                        }
                    }
                }
            }
            Repeater {
                model: pg.headline
                delegate: Para { required property var modelData; text: modelData }
            }
            Para { visible: pg.detail !== ""; text: pg.state === "failed" ? pg.detail : "The test ended early: " + pg.detail + ". The results cover what was measured." }
            BtnRow {
                Btn { visible: pg.state === "running"; text: "Stop the test"; glyph: "\uE711"; tip: "End the test now. The results cover what was measured."
                      onClicked: { pg.state = "stopping"; pg.app.call("stop", {}) } }
                Btn { visible: pg.state === "finished"; text: "Open the results"; glyph: "\uE9D9"; accent: true; tip: "See the ranking and what to set on each device"
                      onClicked: pg.app.page = "results" }
                Btn { visible: pg.state === "finished" || pg.state === "failed"; text: "Set up another test"; glyph: "\uE768"; tip: "Back to the Test page"
                      onClicked: { pg.state = "idle"; pg.app.page = "test" } }
            }
            Para { visible: pg.state === "finished"; small: true
                   text: "If you turned off web protection for this test, turn it on again now." }
        }
        Card {
            visible: pg.board.length > 0
            Layout.fillWidth: true
            Heading { eyebrow: "So far"; title: "Typical answer time"
                      helpBody: "The middle value of the answers each resolver gave so far, on connections that were already open. The final ranking also counts failures, slow answers, and how near each answer points." }
            Repeater {
                model: pg.board
                // On a narrow window the name gets a line of its own above the bar, so it is not cut short.
                delegate: GridLayout {
                    required property var modelData
                    readonly property bool narrow: pg.inner < 640 * theme.text
                    Layout.fillWidth: true
                    columns: narrow ? 2 : 3
                    columnSpacing: 10; rowSpacing: 4
                    Clip { text: modelData.label; color: modelData.off ? theme.c.tx3 : theme.c.tx; font.pixelSize: Math.round(12 * theme.text)
                           Layout.columnSpan: parent.narrow ? 2 : 1
                           Layout.fillWidth: parent.narrow
                           Layout.preferredWidth: parent.narrow ? -1 : Math.min(360 * theme.text, pg.inner * 0.4) }
                    Rectangle {
                        Layout.fillWidth: true; height: 8; radius: 4; color: theme.c.track
                        Rectangle { height: parent.height; radius: 4; color: theme.c.acc
                                    width: modelData.median_ms ? parent.width * modelData.median_ms / pg.boardMax : 0 }
                    }
                    Text { text: modelData.off ? "stopped" : modelData.median_ms != null ? modelData.median_ms.toFixed(1) + " ms" : "no answers yet"
                           color: theme.c.tx2; font.pixelSize: Math.round(12 * theme.text); Layout.preferredWidth: Math.max(Math.ceil(90 * theme.text), implicitWidth); horizontalAlignment: Text.AlignRight }
                }
            }
        }
        Card {
            visible: pg.events.length > 0
            Layout.fillWidth: true
            Heading { eyebrow: "Log"; title: "What happened"
                      helpBody: "Pauses, blocked protocols, and slow moments as they happen, newest first. A resolver that fails too often within 30 seconds is paused for 60 seconds, which usually means it limits how fast it answers. Everything here is also saved in the test's folder." }
            Repeater {
                model: pg.events.slice(-10).reverse()
                delegate: Para { required property var modelData; small: true; text: modelData }
            }
        }
        Item { Layout.preferredHeight: 16 }
    }
}
