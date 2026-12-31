// The test in progress: overall progress, a live board of the fastest resolvers so far, events, and Stop.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../parts"

Page {
    id: pg
    objectName: "runningPage"
    property var app: null
    property var prog: null
    property var board: []
    property var events: []
    property string state: "idle"        // idle | running | stopping | finished | failed
    property string detail: ""
    property var headline: []
    property string netName: ""
    // {kind, s, why} while the test waits (for the internet, the router, or a time in its schedule), else null
    readonly property var waiting: state === "running" && prog && prog.waiting ? prog.waiting : null
    property string waitWhy: ""
    readonly property real inner: Math.min(availableWidth - 48, 1100) - 40   // the width inside a card

    Connections {
        target: backend
        function onRunEvent(ev) {
            if (ev.type === "started") { pg.state = "running"; pg.events = []; pg.board = []; pg.prog = null; pg.headline = []; pg.waitWhy = ""
                                         pg.netName = pg.app.detected ? pg.app.detected.network.name : "" }
            else if (ev.type === "progress") { pg.prog = ev; if (ev.board) pg.board = ev.board.slice(0, 12) }
            else if (ev.type === "event" || ev.type === "unit-down") {
                var e = pg.events.slice(-30)
                e.push(ev.type === "event" ? (ev.what + (ev.detail ? ". " + ev.detail : "")) : ("Not tested: " + ev.label + ". " + ev.why))
                pg.events = e
            }
            else if (ev.type === "offline") pg.waitWhy = ev.why
            else if (ev.type === "online") { pg.waitWhy = ""; if (!pg.app.detected) pg.app.detect() }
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
        if (state === "running") keeper.taskbar(prog && prog.phase === "dns" ? frac : -1, waiting ? "paused" : prog && prog.phase === "dns" ? "normal" : "indeterminate")
        else if (state === "stopping") keeper.taskbar(frac, "paused")
        else if (state === "failed") keeper.taskbar(1, "error")
        else keeper.taskbar(-1, "none")
    }
    onStateChanged: {
        showOnTaskbar()
        if ((state === "finished" || state === "failed") && typeof keeper !== "undefined") keeper.flash()
    }
    onFracChanged: showOnTaskbar()
    onWaitingChanged: showOnTaskbar()
    function phaseText() {
        if (!prog) return "Connecting to the servers…"
        if (waiting) return (waitWhy || "Waiting for the connection.") + " The test goes on by itself."
        if (prog.phase === "probes") return "Lookups finished. Timing connections to the website addresses each server returned…"
        if (prog.phase === "owners") return "Identifying the networks of the returned addresses… " + prog.owners_done + " of " + prog.owners_total + "."
        // the counts are in the Lookups tile, so this line says what the test is doing
        return "Sending lookups to every server in random order" + (prog.rounds > 1 ? ", round " + prog.round + " of " + prog.rounds : "") + "."
    }
    function clock(sec) { sec = Math.max(0, Math.round(sec)); var m = Math.floor(sec / 60), x = sec % 60
                          return m + ":" + (x < 10 ? "0" : "") + x }
    // the fastest server so far that is still in the test (the board is sorted that way)
    readonly property var fastest: board.filter(function (b) { return !b.off && b.median_ms != null })[0] || null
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
                       : pg.waiting ? "Paused" : pg.netName
                helpTitle: "How does Resolvent keep the test fair?"
                helpBody: "Every server gets the same domains in a random order at the same pace. Half of the domains are looked up 8 at a time, as when a page opens. Resolvent also pings the router every second. Lookups from moments when the router was slow or many servers lost packets are set aside for every server."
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
                        sweep: pg.state === "running" && !pg.waiting
                        progress: !pg.prog || pg.prog.phase !== "dns" ? (pg.prog ? 1 : 0) : pg.frac
                        arcColor: pg.state === "stopping" || pg.waiting ? theme.c.amb : theme.c.acc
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
                               text: !pg.prog ? "Starting…" : pg.waiting ? "Paused for " + pg.clock(pg.waiting.s) : pg.prog.phase !== "dns" ? "Checking answers…"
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
                             tip: "The planned number can drop when a server is stopped for failing",
                             back: {k: "Done", v: pg.prog && pg.prog.planned > 0 ? Math.min(100, Math.round(100 * pg.prog.queries / pg.prog.planned)) + "%" : "0%",
                                    s: "of the planned lookups", tone: ""}},
                            {k: "Failed", v: pg.prog ? String(pg.prog.errors) : "0", s: pg.prog && pg.prog.queries > 0
                             ? (100 * pg.prog.errors / pg.prog.queries).toFixed(1) + "% of lookups" : "", tone: pg.prog && pg.prog.errors > 0 ? "warn" : "ok",
                             tip: "Lookups with no answer or an error. A server with a burst of errors is paused for 60 seconds.",
                             back: {k: "Answered", v: pg.prog && pg.prog.queries > 0 ? (100 - 100 * pg.prog.errors / pg.prog.queries).toFixed(1) + "%" : "-",
                                    s: "of lookups so far", tone: pg.prog && pg.prog.errors === 0 && pg.prog.queries > 0 ? "good" : ""}},
                            {k: "Excluded time", v: pg.prog ? Math.round(pg.prog.set_aside_s || 0) + " s" : "0 s",
                             s: pg.prog && pg.prog.ping_ms != null ? "Router ping " + Math.round(pg.prog.ping_ms) + " ms" : "No router ping",
                             tone: "", tip: "Time when the PC paused or most servers failed at once. Lookups from that time count for no server. Router delays are set aside later when the test is analyzed.",
                             back: {k: "Counted time", v: pg.prog && pg.prog.elapsed_s > 0 ? Math.max(0, Math.round(100 * (1 - (pg.prog.set_aside_s || 0) / pg.prog.elapsed_s))) + "%" : "-",
                                    s: "of the test so far", tone: ""}},
                            {k: "Pace", v: pg.prog ? pg.prog.rate.toFixed(1) + " per second" : "", s: pg.prog ? pg.prog.units_live + (pg.prog.units_live === 1 ? " server in the test" : " servers in the test") : "",
                             tone: "", tip: "Lookups per second. The limits are in Settings > Limits and scoring.",
                             back: {k: "Fastest so far", v: pg.fastest ? pg.fastest.median_ms.toFixed(1) + " ms" : "-",
                                    s: pg.fastest ? pg.fastest.label : "Median lookup time", tone: ""}}]
                        // inset live tiles on the feature card: each flips now and then to a related number
                        delegate: LiveTile {
                            required property var modelData
                            tip: modelData.tip
                            faces: [modelData, modelData.back]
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
                Btn { visible: pg.state === "running"; text: "Stop test"; glyph: "stop"; tip: "Ends the test now. The results cover what was measured until then. A stopped test does not count toward a recommendation."
                      onClicked: { pg.state = "stopping"; pg.app.call("stop", {}) } }
                Btn { visible: pg.state === "finished"; text: "View results"; glyph: "pulse"; accent: true
                      onClicked: pg.app.page = "results" }
                Btn { visible: pg.state === "finished" || pg.state === "failed"; text: "New test"; glyph: "play"; tip: "Returns to the Test page"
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
                      helpBody: "No. This is the median lookup time of each server so far. The final score also counts slow, resent and failed lookups, new connections, and the distance of the answers." }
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
                      helpBody: "The list shows pauses, blocked protocols and slow moments. The newest is first. A server with too many errors within 30 seconds is paused for 60 seconds. Its DNS provider may limit how many lookups it answers." }
            Repeater {
                model: pg.events.slice(-10).reverse()
                delegate: Para { required property var modelData; small: true; text: modelData }
            }
        }
        Item { Layout.preferredHeight: 16 }
    }
}
