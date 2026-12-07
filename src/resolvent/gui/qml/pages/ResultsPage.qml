// Past tests: a list on the left, the chosen test's results on the right (stacked on narrow windows).
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs
import "../parts"

Item {
    id: pg
    objectName: "resultsPage"
    property var app: null
    property var runs: []
    property string selected: ""
    property var summary: null
    property string error: ""
    property string view: "tests"        // tests, compare, decide
    property string importNote: ""
    readonly property bool narrow: width < 860

    function load() {
        app.call("runs", {}, function (ok, d) {
            if (!ok) { pg.error = d; return }
            pg.runs = d.slice().reverse()
            var want = pg.app.lastRun || (pg.runs.length ? pg.runs[0].run_id : "")
            if (want && want !== pg.selected) pg.open(want)
        })
    }
    function open(id) {
        selected = id; summary = null
        app.call("summary", {run_id: id}, function (ok, d) { if (ok) pg.summary = d; else pg.error = d })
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
            Clip { text: pg.runName(parent.parent.modelData)
                   color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold; Layout.fillWidth: true; leftPadding: 8 }
            Clip { text: pg.runWhen(parent.parent.modelData)
                   color: theme.c.tx3; font.pixelSize: Math.round(11 * theme.text); Layout.fillWidth: true; leftPadding: 8 }
        }
    }
    // Import sits with the list of tests (it adds tests to it), not in the toolbar, so a short window
    // keeps its height for the results.
    component ImportBtn: Btn {
        text: "Import 1.2.0 results"; glyph: "\uE8B5"
        tip: "Copies the results of Resolvent 1.2.0 (from Linux) and analyzes them again. The originals are not changed, and imported tests can only be viewed."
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
    readonly property var notRanked: summary ? summary.units.filter(function (u) { return !u.rank }) : []
    readonly property real scaleMax: Math.max.apply(null, ranked.map(function (u) { return u.score_ci[1] || u.score || 0 }).concat([1]))

    // Import from Resolvent 1.2.0: the folder that holds the run folders (or one run folder).
    FolderDialog {
        id: importDialog
        title: "Choose the Resolvent 1.2.0 results folder"
        onAccepted: {
            pg.importNote = "Importing. Each test is analyzed again with the 2.0 rules, which takes a few seconds per test."
            pg.app.call("import", {path: backend.localPath(selectedFolder)}, function (ok, d) {
                if (!ok) { pg.importNote = "The import failed: " + d; return }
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
                items: [{id: "tests", name: "One test", tip: "The results of one test"},
                        {id: "compare", name: "Compare", tip: "Two or more tests side by side"},
                        {id: "decide", name: "Decide", tip: "Whether there are enough tests to change DNS, and what to pick"}]
                onPicked: function (id) { pg.view = id }
            }
        }
        Para { visible: pg.importNote !== ""; small: true; text: pg.importNote }

    StackLayout {
        Layout.fillWidth: true
        Layout.fillHeight: true
        currentIndex: ["tests", "compare", "decide"].indexOf(pg.view)

    GridLayout {
        columns: pg.narrow ? 1 : 2
        columnSpacing: 16; rowSpacing: 16

        Card {
            visible: !pg.narrow
            fill: true
            Layout.preferredWidth: 300
            Layout.fillHeight: true
            Heading { eyebrow: "Results"; title: "Tests (" + pg.runs.length + ")"
                      helpBody: "Every test is kept in Documents\\Resolvent\\runs. Tests imported from Resolvent 1.2.0 are marked and can only be viewed." }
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

        ScrollView {
            id: detail
            Layout.fillWidth: true
            Layout.fillHeight: true
            contentWidth: availableWidth
            clip: true
            ColumnLayout {
                width: detail.availableWidth
                spacing: 16
                Card {    // narrow windows: which test is shown, and a button to pick another
                    visible: pg.narrow && pg.runs.length > 0
                    Layout.fillWidth: true
                    Heading { eyebrow: "Results"; title: "Tests (" + pg.runs.length + ")"
                              helpBody: "Every test is kept in Documents\\Resolvent\\runs. Tests imported from Resolvent 1.2.0 are marked and can only be viewed." }
                    Para { visible: !!pg.current; text: pg.current ? pg.runName(pg.current) + ", " + pg.runWhen(pg.current) : "" }
                    BtnRow { Btn { text: "Choose another test"; glyph: "\uEA37"; tip: "Show the list of your tests"; onClicked: picker.open() }
                             ImportBtn {} }
                }
                Card {
                    visible: !pg.summary
                    Layout.fillWidth: true
                    Para { text: pg.error !== "" ? pg.error : pg.runs.length ? "Loading the results." : "No tests yet. Results appear here after your first test." }
                    BtnRow { visible: pg.narrow && pg.runs.length === 0; ImportBtn {} }
                }
                Card {
                    visible: !!pg.summary
                    Layout.fillWidth: true
                    Heading {
                        eyebrow: pg.summary ? (pg.summary.profile_title || "") + (pg.summary.time_of_day ? ", " + pg.summary.time_of_day : "") : ""
                        title: pg.summary && pg.summary.network && pg.summary.network.name ? pg.summary.network.name : "Results"
                        helpTitle: "Reading the score"
                        helpBody: "The score is the average wait for one everyday lookup, in milliseconds, plus a cost for failed lookups and for answers that point farther away than the best answer. Lower is better. The bar shows the 95% range. Results whose ranges overlap with the best one are tied with it."
                    }
                    Repeater { model: pg.summary ? pg.summary.headline : []
                               delegate: Para { required property var modelData; text: modelData } }
                    Para { small: true; visible: !!pg.summary && pg.summary.local && pg.summary.local.ping_available === false
                           text: "Your router did not answer ping, so local slowdowns could not be measured or set aside." }
                    Para { small: true; visible: !!pg.summary && pg.summary.local && pg.summary.local.ping_available === true
                           text: pg.summary && pg.summary.local ? "Router ping: usually " + (pg.summary.local.ping_usual_ms || 0).toFixed(0) + " ms, "
                                 + pg.summary.local.spikes + " slow moments set aside." : "" }
                    BtnRow {
                        Btn { text: "Open the report"; glyph: "\uE8A5"; tip: "The results as one page in your browser, to read, print, or send"
                              onClicked: backend.openFolder(pg.current.path + "/report.html") }
                        Btn { text: "Open the test folder"; glyph: "\uE838"; tip: "The test's files: results as CSV and text, the analysis, and every query"
                              onClicked: backend.openFolder(pg.current.path) }
                    }
                }
                Card {
                    visible: pg.ranked.length > 0
                    Layout.fillWidth: true
                    Heading { eyebrow: "Ranking"; title: "Score per resolver"
                              helpBody: "Lower is better. The shaded bar is the 95% range of each score, and the short upright mark is the score itself. Bold names were tied with the best: their ranges overlap with the best one, so this test cannot tell them apart." }
                    Repeater {
                        model: pg.ranked
                        delegate: GridLayout {
                            required property var modelData
                            readonly property bool narrow: detail.availableWidth < 700 * theme.text
                            Layout.fillWidth: true
                            columns: narrow ? 3 : 4
                            columnSpacing: 10; rowSpacing: 4
                            Text { text: modelData.rank; color: theme.c.tx3; font.pixelSize: Math.round(12 * theme.text); Layout.preferredWidth: Math.max(Math.ceil(22 * theme.text), implicitWidth); horizontalAlignment: Text.AlignRight }
                            Clip { text: modelData.label; color: theme.c.tx; font.pixelSize: Math.round(12 * theme.text); font.weight: modelData.tied_best ? Font.DemiBold : Font.Normal
                                   Layout.columnSpan: parent.narrow ? 2 : 1
                                   Layout.fillWidth: parent.narrow
                                   Layout.preferredWidth: parent.narrow ? -1 : Math.min(340 * theme.text, detail.availableWidth * 0.42) }
                            Item { visible: parent.narrow; Layout.preferredWidth: Math.ceil(22 * theme.text) }
                            Item {
                                Layout.fillWidth: true; height: 14
                                Rectangle { anchors.verticalCenter: parent.verticalCenter; width: parent.width; height: 2; color: theme.c.track }
                                Rectangle {   // the 95% range
                                    anchors.verticalCenter: parent.verticalCenter; height: 8; radius: 4
                                    color: modelData.tied_best ? theme.c.accBg : theme.c.track
                                    border.color: modelData.tied_best ? theme.c.acc : theme.c.stroke2
                                    x: parent.width * (modelData.score_ci[0] || modelData.score) / pg.scaleMax
                                    width: Math.max(2, parent.width * ((modelData.score_ci[1] || modelData.score) - (modelData.score_ci[0] || modelData.score)) / pg.scaleMax)
                                }
                                Rectangle {   // the score
                                    anchors.verticalCenter: parent.verticalCenter; width: 3; height: 14; radius: 1
                                    color: modelData.tied_best ? theme.c.acc : theme.c.tx2
                                    x: parent.width * modelData.score / pg.scaleMax - 1
                                }
                            }
                            Text { text: modelData.score.toFixed(1) + " ms"; color: theme.c.tx; font.pixelSize: Math.round(12 * theme.text)
                                   Layout.preferredWidth: Math.max(Math.ceil(72 * theme.text), implicitWidth); horizontalAlignment: Text.AlignRight }
                        }
                    }
                }
                Card {
                    visible: pg.notRanked.length > 0
                    Layout.fillWidth: true
                    Heading { eyebrow: "Not ranked"; title: "Left out, and why" }
                    Repeater { model: pg.notRanked
                               delegate: Para { required property var modelData; small: true; text: modelData.label + ": " + (modelData.why_not || modelData.disabled) } }
                }
                Card {
                    visible: !!pg.summary && pg.summary.devices.length > 0
                    Layout.fillWidth: true
                    Heading { eyebrow: "Your devices"; title: "What to set"
                              helpBody: "Each device card uses only the protocols that device supports. A change is worth making only when the same picks win across four Standard or Thorough tests: two at peak and two off-peak, on two days (see Decide)." }
                    Repeater {
                        model: pg.summary ? pg.summary.devices : []
                        delegate: ColumnLayout {
                            id: dev
                            required property var modelData
                            // Different companies (the default) or the same company, when this device has the choice.
                            property string choice: "different"
                            readonly property var shown: choice === "same" && modelData.same_company ? modelData.same_company : modelData
                            Layout.fillWidth: true
                            spacing: 4
                            Text { text: dev.modelData.name; color: theme.c.tx; font.pixelSize: Math.round(14 * theme.text); font.weight: Font.DemiBold; Layout.fillWidth: true; wrapMode: Text.Wrap }
                            Seg {
                                visible: !!dev.modelData.same_company
                                current: dev.choice
                                items: [{id: "different", name: "Different companies",
                                         tip: "Safer: if one company has an outage, the other still answers"},
                                        {id: "same", name: "Same company",
                                         tip: "More consistent: every server sends you to the same content servers, but one outage takes them all down"}]
                                onPicked: function (id) { dev.choice = id }
                            }
                            Para { text: dev.shown.verdict }
                            Repeater { model: dev.shown.lines || []; delegate: Para { required property var modelData; small: true; text: modelData } }
                        }
                    }
                }
                Item { Layout.preferredHeight: 8 }
            }
        }
    }
    CompareView { app: pg.app; runs: pg.runs }
    DecisionView { app: pg.app }
    }
    }
}
