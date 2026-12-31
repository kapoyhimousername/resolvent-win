// Past tests: a list on the left, the chosen test's results on the right (stacked on narrow windows).
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs
import "../parts"
import "results"

Item {
    id: pg
    objectName: "resultsPage"
    property var app: null
    property var runs: []
    property string selected: ""
    property var summary: null
    // The cards below the ranking are filled in steps right after a test opens, so the top of the page appears at
    // once and no step holds the window for long.
    property int stage: 0
    onSummaryChanged: { if (!summary) stage = 0; else if (motion.on) { stage = 0; steps.restart() } else stage = 4 }
    Timer { id: steps; interval: 40; repeat: true; onTriggered: { pg.stage++; if (pg.stage >= 4) stop() } }
    property string error: ""
    property string view: "tests"        // tests, compare, decide
    property string part: "overview"     // overview, charts, table: the views of one test
    onPartChanged: detail.contentY = 0
    property string importNote: ""
    readonly property bool narrow: width < 860

    function load() {
        app.call("decide", {}, function (ok, d) { if (ok) pg.decisions = d })
        app.call("runs", {}, function (ok, d) {
            if (!ok) { pg.error = d; return }
            pg.runs = d.slice().reverse()
            var want = pg.app.lastRun || (pg.runs.length ? pg.runs[0].run_id : "")
            if (want && want !== pg.selected) pg.open(want)
        })
    }
    function open(id) {
        selected = id; summary = null; pickedUid = ""
        // a reply for a test picked earlier arrives after the newer pick: keep only the reply for the test shown
        app.call("summary", {run_id: id}, function (ok, d) {
            if (id !== pg.selected) return
            if (ok) pg.summary = d; else pg.error = d })
    }
    onVisibleChanged: if (visible && app) load()

    // One test in the list: the network, then the date, length, and time of day.
    component RunItem: AbstractButton {
        required property var modelData
        signal chosen()
        width: ListView.view ? ListView.view.width : implicitWidth
        height: Math.max(54, contentItem.implicitHeight + 12)
        hoverEnabled: true
        onClicked: { pg.open(modelData.run_id); chosen() }
        Accessible.name: modelData.run_id
        focusPolicy: Qt.StrongFocus
        background: Rectangle { radius: 6; color: pg.selected === parent.modelData.run_id ? theme.c.accBg : (parent.hovered ? theme.c.track : "transparent")
                                FocusRing { control: parent.parent; round: 6 } }
        contentItem: ColumnLayout {
            spacing: 2
            Item { Layout.fillHeight: true }
            Clip { text: pg.runName(parent.parent.modelData)
                   color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold; Layout.fillWidth: true; leftPadding: 8 }
            Clip { text: pg.runWhen(parent.parent.modelData)
                   color: theme.c.tx3; font.pixelSize: Math.round(12 * theme.text); Layout.fillWidth: true; leftPadding: 8 }
            Item { Layout.fillHeight: true }
        }
    }
    // Import sits with the list of tests (it adds tests to it), not in the toolbar, so a short window
    // keeps its height for the results.
    component ImportBtn: Btn {
        text: "Import 1.2.0 results"; glyph: "load"
        tip: "Copies tests from Resolvent 1.2.0 for Linux and analyzes them with the current rules. The original files stay as they are. Imported tests do not count toward a recommendation."
        onClicked: importDialog.open()
    }
    function runName(r) { return r.network && r.network.name ? r.network.name : "Imported from 1.2.0" }
    function runWhen(r) {
        return (r.started ? new Date(r.started * 1000).toLocaleString(Qt.locale(), "d MMM yyyy, HH:mm") : r.run_id)
               + (r.profile_title || r.profile ? ", " + (r.profile_title || r.profile) : "")
               + (r.time_of_day ? ", " + r.time_of_day : "")
    }

    readonly property var current: runs.filter(function (r) { return r.run_id === selected })[0] || null
    // The window title names the test on screen, for example "PLDT Deco, 3 Dec 20:15 - Resolvent".
    Binding {
        target: pg.app; property: "documentTitle"; when: !!pg.app
        value: pg.view === "tests" && pg.current ? pg.runName(pg.current) + ", "
               + (pg.current.started ? new Date(pg.current.started * 1000).toLocaleString(Qt.locale(), "d MMM HH:mm") : pg.current.run_id)
               : ""
    }

    // On a narrow window the list moves into this popup, so the results get the whole height.
    Popup {
        id: picker
        modal: true
        anchors.centerIn: Overlay.overlay
        width: Math.min(420 * theme.text, pg.width - 16)
        height: Math.min(pickerList.contentHeight + 32, pg.height - 16)
        padding: 12
        Overlay.modal: Rectangle { color: theme.c.scrim }
        background: Rectangle { radius: 8; color: theme.c.solid; border.color: theme.c.stroke2 }
        contentItem: ListView {
            id: pickerList
            clip: true
            spacing: 4
            model: pg.runs
            delegate: RunItem { onChosen: picker.close() }
        }
    }

    readonly property var ranked: summary ? summary.units.filter(function (u) { return u.rank })
                                            .sort(function (a, b) { return a.rank - b.rank }) : []
    // the comparison point: the fastest ranked Automatic DNS server (one that failed the reliability checks
    // is not a fair point to compare with, so it is named as unranked instead)
    readonly property var base: summary ? summary.units.filter(function (u) { return u.baseline && u.eligible && u.score != null })
                                           .sort(function (a, b) { return a.score - b.score })[0] || null : null
    readonly property bool baseUnranked: !!summary && !base && summary.units.some(function (u) { return u.baseline })
    property string pickedUid: ""
    // the test shown: a new value plays the cards' entrance, the count-ups and the chart draw-in once
    readonly property var revealKey: summary ? summary.run_id : undefined
    property var decisions: []        // Decide's answer, for the evidence on the hero card
    readonly property var netDecision: summary && summary.network ? decisions.filter(function (d) { return d.network_id === summary.network.id })[0] || null : null

    // Import from Resolvent 1.2.0: the folder that holds the run folders (or one run folder).
    FolderDialog {
        id: importDialog
        title: "Choose the Resolvent 1.2.0 results folder"
        onAccepted: {
            pg.importNote = "Importing tests… Each test takes a few seconds."
            pg.app.call("import", {path: backend.localPath(selectedFolder)}, function (ok, d) {
                if (!ok) { pg.importNote = "Could not import the tests. " + d; return }
                pg.importNote = "Imported " + d.imported.length + (d.imported.length === 1 ? " test" : " tests")
                                + (d.skipped.length ? ". Skipped " + d.skipped.length + ": " + d.skipped.slice(0, 3).join("; ") + (d.skipped.length > 3 ? "; and more" : "") : "") + "."
                pg.load()
            })
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 16
        spacing: 12
        Flow {
            Layout.fillWidth: true
            spacing: 12
            Seg {
                current: pg.view
                items: [{id: "tests", name: "One test", tip: "Every result of the selected test"},
                        {id: "compare", name: "Compare", tip: "Scores of 2 or more tests side by side"},
                        {id: "decide", name: "Decide", tip: "Shows the recommendation for each network"}]
                onPicked: function (id) { pg.view = id }
            }
        }
        Para { visible: pg.importNote !== ""; small: true; text: pg.importNote }

    Swap { target: views; index: views.currentIndex; vertical: false }   // outside: a StackLayout child is a view
    StackLayout {
        id: views
        Layout.fillWidth: true
        Layout.fillHeight: true
        currentIndex: ["tests", "compare", "decide"].indexOf(pg.view)

    GridLayout {
        columns: pg.narrow ? 1 : 2
        columnSpacing: 16; rowSpacing: 16

        Card {
            visible: !pg.narrow
            fill: true
            Layout.fillWidth: false
            Layout.preferredWidth: Math.round(270 * Math.min(1.3, theme.text))
            Layout.fillHeight: true
            Heading { eyebrow: "Results"; title: "Tests (" + pg.runs.length + ")"
                      helpTitle: "Where are tests saved?"
                      helpBody: "Each test has its own folder in " + backend.shortPaths.reports + ". Tests imported from Resolvent 1.2.0 are marked. They do not count toward a recommendation." }
            ListView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.preferredHeight: 120   // grows to fill the card. A short window keeps the button below it in view.
                clip: true
                spacing: 4
                model: pg.runs
                delegate: RunItem {}
            }
            BtnRow { ImportBtn {} }
        }

        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 12
            // The header stays in place: which test this is, and the views of its results.
            GridLayout {
                id: resultHead
                visible: !!pg.summary
                Layout.fillWidth: true
                columns: width >= part.implicitWidth + 200 * theme.text ? 2 : 1
                columnSpacing: 16; rowSpacing: 6
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 0
                    Clip { text: pg.current ? pg.runName(pg.current) : ""; color: theme.c.tx; font.family: theme.display; font.pixelSize: Math.round(18 * theme.text); font.weight: Font.Bold; Layout.fillWidth: true }
                    Clip { text: pg.current ? pg.runWhen(pg.current) : ""; color: theme.c.tx3; font.pixelSize: Math.round(12 * theme.text); Layout.fillWidth: true }
                }
                Seg {
                    id: part
                    current: pg.part
                    items: [{id: "overview", name: "Overview", tip: "The recommendation and the ranking"},
                            {id: "charts", name: "Charts", tip: "Speed over time, steadiness, protocols and domains"},
                            {id: "table", name: "All numbers", tip: "Every server with every number, and notes about the test"}]
                    onPicked: function (id) { pg.part = id }
                }
            }
        Swap { target: detailBody; index: ["overview", "charts", "table"].indexOf(pg.part); vertical: false }
        Page {
            id: detail
            Layout.fillWidth: true
            Layout.fillHeight: true
            ColumnLayout {
                id: detailBody
                width: detail.availableWidth
                spacing: 16
                Card {    // narrow windows: which test is shown, and a button to pick another
                    visible: pg.narrow && pg.runs.length > 0
                    Layout.fillWidth: true
                    Heading { eyebrow: "Results"; title: "Tests (" + pg.runs.length + ")"
                              helpTitle: "Where are tests saved?"
                      helpBody: "Each test has its own folder in " + backend.shortPaths.reports + ". Tests imported from Resolvent 1.2.0 are marked. They do not count toward a recommendation." }
                    Para { visible: !!pg.current; text: pg.current ? pg.runName(pg.current) + ", " + pg.runWhen(pg.current) : "" }
                    BtnRow { Btn { text: "Choose another test"; glyph: "list"; onClicked: picker.open() }
                             ImportBtn {} }
                }
                Card {
                    visible: !pg.summary
                    Layout.fillWidth: true
Item { visible: pg.runs.length === 0 && pg.error === ""; Layout.fillWidth: true; Layout.preferredHeight: 96
                   DecoField { anchors.fill: parent; fade: Math.max(width * 0.35, 80); clipRadius: 8 } }
                    Para { text: pg.error !== "" ? pg.error : pg.runs.length ? "Loading results…" : "No tests yet. Results appear here when a test finishes." }
                    BtnRow { visible: pg.runs.length === 0 && pg.error === ""
                             Btn { text: "Go to Test page"; accent: true; glyph: "speed"; onClicked: pg.app.page = "test" }
                             ImportBtn { visible: pg.narrow } }
                }
                HeroCard {
                    visible: !!pg.summary && pg.part === "overview"
                    s: pg.summary; ranked: pg.ranked; base: pg.base; baseUnranked: pg.baseUnranked; dec: pg.netDecision; current: pg.current
                }
                Card {
                    visible: !!pg.summary && pg.part === "overview" && pg.summary.headline.length > 0
                    Layout.fillWidth: true
                    revealKey: pg.revealKey; order: 1
                    Heading { eyebrow: "Summary"; title: "Main results"
                              helpTitle: "How is the score calculated?"
                              helpBody: "The score is the time one everyday lookup costs on a server, in milliseconds. Lower is better. It adds up lookup time, waits for resent and failed lookups, new connections, and the distance of the answers. Two servers are tied when this test cannot tell them apart or when they differ by less than 3 ms or 5%." }
                    Repeater { model: pg.summary ? pg.summary.headline : []
                               delegate: Para { required property var modelData; text: modelData } }
                }
                DevicesCard { hide: pg.part !== "overview"; s: pg.summary; revealKey: pg.revealKey; order: 2 }
                RankingCard {
                    revealKey: pg.revealKey; order: 3
                    visible: pg.part === "overview" && pg.ranked.length > 0
                    units: pg.summary ? pg.summary.units : []
                    selected: pg.pickedUid
                    onPick: function (uid) { pg.pickedUid = pg.pickedUid === uid ? "" : uid }
                }
                DetailCard {
                    hide: pg.part !== "overview"
                    u: pg.summary && pg.pickedUid ? pg.summary.units.filter(function (x) { return x.uid === pg.pickedUid })[0] || null : null
                    answers: pg.summary ? (pg.summary.answers || []) : []
                    https: pg.summary ? (pg.summary.https || []) : []
                }
                TimelineCard { hide: pg.part !== "charts"; s: pg.stage > 0 ? pg.summary : null; ranked: pg.stage > 0 ? pg.ranked : []; revealKey: pg.stage > 1 ? pg.revealKey : undefined; order: 1 }
                ConsistencyCard { hide: pg.part !== "charts"; ranked: pg.stage > 0 ? pg.ranked : []; revealKey: pg.stage > 1 ? pg.revealKey : undefined; order: 2 }
                ProtocolsCard { hide: pg.part !== "charts"; s: pg.stage > 1 ? pg.summary : null; ranked: pg.stage > 1 ? pg.ranked : []; revealKey: pg.stage > 2 ? pg.revealKey : undefined; order: 1 }
                HeatmapCard { hide: pg.part !== "charts"; s: pg.stage > 2 ? pg.summary : null; ranked: pg.stage > 2 ? pg.ranked : [] }
                TableCard { visible: !!pg.summary && pg.part === "table"; units: pg.summary ? pg.summary.units : [] }
                NotesCard { hide: pg.part !== "table"; s: pg.stage > 3 ? pg.summary : null; part: "unranked" }
                NotesCard { hide: pg.part !== "table"; s: pg.stage > 3 ? pg.summary : null; part: "notes" }
                Item { Layout.preferredHeight: 8 }
            }
        }
        }
    }
    CompareView { app: pg.app; runs: pg.runs }
    DecisionView { app: pg.app }
    }
    }
}
