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
                e.push(ev.type === "event" ? (ev.what + (ev.detail ? ". " + ev.detail : "")) : ("Not tested: " + ev.label + ". " + ev.why))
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
        if (!prog) return "Connecting to the servers…"
        if (prog.phase === "probes") return "Lookups finished. Timing connections to the website addresses each server returned…"
        if (prog.phase === "owners") return "Identifying the networks of the returned addresses… " + prog.owners_done + " of " + prog.owners_total + "."
        // the counts are in the Lookups tile, so this line says what the test is doing
        return "Sending lookups to every server in a shuffled order" + (prog.rounds > 1 ? ", round " + prog.round + " of " + prog.rounds : "") + "."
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
            id: gaugeCard
            Layout.fillWidth: true
            level: 3                    // the live state is this page's feature card
            Heading {
                level: 3
                eyebrow: pg.state === "finished" ? "Finished" : pg.state === "failed" ? "Stopped" : "Testing"
                title: pg.state === "finished" ? "Test finished" : pg.state === "failed" ? "Test stopped by an error"
                       : (pg.app && pg.app.detected ? pg.app.detected.network.name : "")
                helpTitle: "How does Resolvent keep the test fair?"
                helpBody: "It asks the servers in a shuffled order at an even pace, so no server gets a quieter moment than another. It also pings the router every second, and lookups sent while the router was slow are excluded for every server alike."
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
                        sweep: pg.state === "running"
                        progress: !pg.prog || pg.prog.phase !== "dns" ? (pg.prog ? 1 : 0) : pg.frac
                        arcColor: pg.state === "stopping" ? theme.c.amb : theme.c.acc
                        blips: pg.board.slice(0, 8).map(function (b, i) {
                            // in the outer band, so no blip sits under the clock in the middle; faster is farther in
                            return {a: (i * 0.137 + 0.05) % 1, r: b.median_ms ? 0.62 + 0.33 * b.median_ms / pg.boardMax : 0.95, good: i === 0} })
                    }
                    Column {
                        anchors.centerIn: parent
                        width: parent.width * 0.62
                        spacing: 2
                        Text { width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap
                               text: pg.prog ? pg.clock(pg.prog.elapsed_s) + (gauge.total > 0 ? " of " + pg.clock(gauge.total) : "") : "0:00"
                               color: theme.c.tx; font.pixelSize: Math.round(22 * theme.text); font.weight: Font.Bold }
                        Text { width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap
                               text: !pg.prog ? "Starting…" : pg.prog.phase !== "dns" ? "Checking answers…"
                                     : pg.prog.eta_s != null ? "About " + Math.max(1, Math.round(pg.prog.eta_s / 60)) + " min left" : "Testing…"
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
                             tip: "The planned number can drop when a server is stopped for failing"},
                            {k: "Failed", v: pg.prog ? String(pg.prog.errors) : "0", s: pg.prog && pg.prog.queries > 0
                             ? (100 * pg.prog.errors / pg.prog.queries).toFixed(1) + "% of lookups" : "", tone: pg.prog && pg.prog.errors > 0 ? "warn" : "ok",
                             tip: "Lookups with no answer or an error. A server with a burst of errors is paused for 60 seconds."},
                            {k: "Excluded time", v: pg.prog ? Math.round(pg.prog.set_aside_s || 0) + " s" : "0 s",
                             s: pg.prog && pg.prog.ping_ms != null ? "Router ping " + Math.round(pg.prog.ping_ms) + " ms" : "No router ping",
                             tone: "", tip: "Time when the PC paused or most servers failed at once. Lookups from that time are not counted for any server. Router delays are excluded too, when the test is analyzed."},
                            {k: "Pace", v: pg.prog ? pg.prog.rate.toFixed(1) + " per second" : "", s: pg.prog ? pg.prog.units_live + (pg.prog.units_live === 1 ? " server in the test" : " servers in the test") : "",
                             tone: "", tip: "Lookups per second, kept under the limits in Settings > Limits and scoring"}]
                        delegate: Rectangle {     // an inset well on the feature card
                            required property var modelData
                            Layout.fillWidth: true
                            Layout.fillHeight: true      // one height per row, when one tile's text wraps
                            implicitHeight: tile.implicitHeight + 20
                            radius: 10; color: theme.c.well; border.color: theme.c.stroke
                            HoverHandler { id: th }
                            ToolTip.visible: th.hovered; ToolTip.delay: 500; ToolTip.text: modelData.tip
                            ColumnLayout {
                                id: tile
                                anchors { left: parent.left; right: parent.right; top: parent.top; margins: 12; topMargin: 10 }
                                spacing: 1
                                Text { text: modelData.k; color: theme.c.tx3Hi; font.pixelSize: Math.round(11 * theme.text)
                                       font.weight: Font.DemiBold; font.letterSpacing: 0.8; font.capitalization: Font.AllUppercase
                                       Layout.fillWidth: true; wrapMode: Text.Wrap }
                                Text { text: modelData.v; color: modelData.tone === "warn" ? theme.c.amb : theme.c.tx
                                       font.pixelSize: Math.round(22 * theme.text); font.weight: Font.DemiBold; font.features: { "tnum": 1 }
                                       Layout.fillWidth: true; wrapMode: Text.Wrap }
                                Text { visible: modelData.s !== ""; text: modelData.s; color: theme.c.tx3; font.pixelSize: Math.round(11 * theme.text)
                                       Layout.fillWidth: true; wrapMode: Text.Wrap }
                            }
                        }
                    }
                }
            }
            // finished: a still scope in green with one echo, beside the summary lines
            RowLayout {
                visible: pg.state === "finished"
                Layout.fillWidth: true
                spacing: 16
                Radar {
                    id: doneScope
                    Layout.preferredWidth: 72; Layout.preferredHeight: 72; Layout.alignment: Qt.AlignTop
                    rings: 3; spokes: 8; strength: 1.2; tint: theme.c.grn
                    DecoEcho { id: doneEcho; x: doneScope.width / 2; y: doneScope.height / 2; tint: theme.c.grn; reach: 56 }
                }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    Repeater {
                        model: pg.headline
                        delegate: Para { required property var modelData; text: modelData }
                    }
                }
            }
            Connections { target: pg; function onStateChanged() { if (pg.state === "finished") doneEcho.play() } }
            Para { visible: pg.detail !== ""; text: pg.state === "failed" ? pg.detail : "The test ended early because " + (pg.detail === "stopped by you" ? "you stopped it" : pg.detail) + ". The results cover what was measured until then." }
            BtnRow {
                Btn { visible: pg.state === "running"; text: "Stop test"; glyph: "\uE711"; tip: "Ends the test now. Results cover what was measured until then, and a stopped test does not count toward a recommendation."
                      onClicked: { pg.state = "stopping"; pg.app.call("stop", {}) } }
                Btn { visible: pg.state === "finished"; text: "View results"; glyph: "\uE9D9"; accent: true
                      onClicked: pg.app.page = "results" }
                Btn { visible: pg.state === "finished" || pg.state === "failed"; text: "New test"; glyph: "\uE768"; tip: "Returns to the Test page"
                      onClicked: { pg.state = "idle"; pg.app.page = "test" } }
            }
            Para { visible: pg.state === "finished"; small: true
                   text: "Turn web protection back on if you turned it off for this test." }
        }
        Card {
            visible: pg.board.length > 0
            Layout.fillWidth: true
            Heading { eyebrow: "Live"; title: "Median lookup time so far"
                      helpTitle: "Is this the final ranking?"
                      helpBody: "No. This is the median lookup time of each server so far, on connections that were already open. The final score also counts failed lookups, the slowest lookups, and how distant each answer is." }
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
                    Text { text: modelData.off ? "Stopped" : modelData.median_ms != null ? modelData.median_ms.toFixed(1) + " ms" : "No answers yet"
                           color: theme.c.tx2; font.pixelSize: Math.round(12 * theme.text); Layout.preferredWidth: Math.max(Math.ceil(90 * theme.text), implicitWidth); horizontalAlignment: Text.AlignRight }
                }
            }
        }
        Card {
            visible: pg.events.length > 0
            Layout.fillWidth: true
            Heading { eyebrow: "Log"; title: "Test events"
                      helpTitle: "What do these events mean?"
                      helpBody: "Pauses, blocked protocols and slow moments, newest first. A server with too many errors within 30 seconds is paused for 60 seconds, which usually means its DNS provider limits how many lookups it answers. Every event is also saved in the test folder." }
            Repeater {
                model: pg.events.slice(-10).reverse()
                delegate: Para { required property var modelData; small: true; text: modelData }
            }
        }
        Item { Layout.preferredHeight: 16 }
    }
}
