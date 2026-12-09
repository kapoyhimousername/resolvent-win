// The decision: per network, whether there are enough tests to change DNS, and what to pick.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../parts"
import "results"

ScrollView {
    id: dv
    objectName: "decisionView"
    property var app: null
    property var networks: null
    property string error: ""
    contentWidth: availableWidth
    clip: true
    // The width inside a card (the page column is at most 1000 wide).
    readonly property real inner: Math.min(availableWidth - 32, 1000) - 40
    // Peak hours as set in Settings, for example "7 pm to 11 pm".
    function hour(h) { return h === 0 || h === 24 ? "midnight" : h === 12 ? "noon" : (h % 12) + (h < 12 ? " am" : " pm") }
    readonly property var peak: app && app.catalog && app.catalog.settings.peak_hours ? app.catalog.settings.peak_hours : [19, 23]
    readonly property string peakText: hour(peak[0]) + " to " + hour(peak[1])
    property int asked: 0
    function load() {
        networks = null; error = ""
        var ask = ++dv.asked     // only the reply to the latest request is shown
        app.call("decide", {}, function (ok, d) {
            if (ask !== dv.asked) return
            if (ok) dv.networks = d; else dv.error = d })
    }
    onVisibleChanged: if (visible && app) load()

    ColumnLayout {
        width: Math.min(dv.availableWidth - 32, 1000)
        x: (dv.availableWidth - width) / 2
        spacing: 16
        Item { Layout.preferredHeight: 0 }
        Card {
            Layout.fillWidth: true
            Heading { eyebrow: "Decide"; title: "Is it time to change DNS?"
                      helpBody: "A single test can be lucky. Resolvent recommends a change only after four Standard or Thorough tests on the same network: two at peak (" + dv.peakText + " unless a network has its own peak hours) and two off-peak, on at least two days. A pick must be tied with the best in at least three of every four tests and pass every test. Imported 1.2.0 tests are shown in comparisons but not counted." }
            Para { visible: dv.error !== ""; text: dv.error; color: theme.c.red }
            Para { visible: dv.networks !== null && dv.networks.length === 0
                   text: "No Standard or Thorough tests yet. Quick tests give a first impression and do not count toward a decision." }
        }
        Repeater {
            model: dv.networks || []
            delegate: Card {
                id: nc
                required property var modelData
                Layout.fillWidth: true
                Heading { eyebrow: "Network"; title: nc.modelData.network
                          helpBody: "Each tile counts the Standard and Thorough tests on this network that finished. The bars below show, for each resolver, in how many of those tests it was tied with the best." }
                // Three progress tiles: tests at peak, tests off-peak, days.
                GridLayout {
                    Layout.fillWidth: true
                    columns: dv.inner < 640 * theme.text ? 1 : 3
                    columnSpacing: 10; rowSpacing: 10
                    Repeater {
                        model: [{name: "At peak", have: nc.modelData.peak, need: 2, tip: "Tests started at peak hours (" + dv.peakText + " unless this network has its own)"},
                                {name: "Off-peak", have: nc.modelData.off_peak, need: 2, tip: "Tests started at other times"},
                                {name: "Days", have: nc.modelData.days, need: 2, tip: "Different days with at least one counted test", days: true}]
                        delegate: Rectangle {
                            required property var modelData
                            readonly property bool done: modelData.have >= modelData.need
                            Layout.fillWidth: true
                            implicitHeight: tileCol.implicitHeight + 24
                            radius: 8
                            color: done ? theme.c.grnBg : theme.c.card2
                            border.color: done ? theme.c.grn : theme.c.stroke
                            HoverHandler { id: th }
                            ToolTip.visible: th.hovered; ToolTip.text: modelData.tip; ToolTip.delay: 400
                            ColumnLayout {
                                id: tileCol
                                anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 12 }
                                spacing: 6
                                Text { text: parent.parent.modelData.name; color: theme.c.tx2; font.pixelSize: Math.round(12 * theme.text); font.weight: Font.DemiBold
                                       Layout.fillWidth: true; wrapMode: Text.Wrap }
                                Text { text: parent.parent.modelData.have + (parent.parent.modelData.days ? (parent.parent.modelData.have === 1 ? " day" : " days") : (parent.parent.modelData.have === 1 ? " test" : " tests")) + ", " + parent.parent.modelData.need + " needed"
                                       color: parent.parent.done ? theme.c.grn : theme.c.tx; font.pixelSize: Math.round(20 * theme.text); font.weight: Font.Bold
                                       Layout.fillWidth: true; wrapMode: Text.Wrap }
                                Meter { Layout.fillWidth: true; value: parent.parent.modelData.have / parent.parent.modelData.need
                                        fill: parent.parent.done ? theme.c.grn : theme.c.acc }
                            }
                        }
                    }
                }
                Para { text: nc.modelData.verdict; font.weight: Font.DemiBold }
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    Glyph { code: nc.modelData.ready ? "\uE73E" : "\uE916"; size: 14; color: nc.modelData.ready ? theme.c.grn : theme.c.acc; Layout.alignment: Qt.AlignTop; Layout.topMargin: 2 }
                    Para { text: "Next: " + nc.modelData.next; small: true }
                }
                Repeater {
                    model: nc.modelData.devices
                    delegate: DecisionCard { required property var modelData; d: modelData; ready: nc.modelData.ready }
                }
                Para { small: true; visible: nc.modelData.warm_runs.length > 0
                       text: nc.modelData.warm_runs.length + (nc.modelData.warm_runs.length === 1 ? " test" : " tests") + " started within 6 hours of the one before on this network (warm cache), so your network's DNS may look faster in them than it is. They still count." }
                Para { small: true; visible: nc.modelData.providers.length > 0
                       text: "Provider: " + nc.modelData.providers.join(", ") + ". Tests count for one network even when the provider moved your line to another of its numbers." }
                Para { small: true; visible: Object.keys(nc.modelData.not_counted).length > 0
                       text: "Not counted here: " + Object.keys(nc.modelData.not_counted).map(function (k) { return nc.modelData.not_counted[k] + " "
                             + ({custom: "Custom", length: "Quick or Overnight", imported: "imported", stopped: "stopped early"})[k] }).join(", ") + ". Compare shows them." }
                // The tie grid: each resolver against each counted test, oldest first. Filled: tied with the best.
                Text { visible: nc.modelData.grid.length > 0; text: "Test by test"; color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold
                       Layout.fillWidth: true; Layout.topMargin: 6 }
                Para { visible: nc.modelData.grid.length > 0; small: true
                       text: "Green: tied with the best in that test. Gray: ranked but slower. Red: not ranked. The number is its rank. Hover a cell for the score." }
                Flickable {
                    visible: nc.modelData.grid.length > 0
                    Layout.fillWidth: true
                    Layout.preferredHeight: tie.implicitHeight + (contentWidth > width ? 14 : 0)
                    contentWidth: Math.max(width, tie.implicitWidth); contentHeight: tie.implicitHeight
                    flickableDirection: Flickable.HorizontalFlick; boundsBehavior: Flickable.StopAtBounds; clip: true
                    ScrollBar.horizontal: ScrollBar { policy: parent.contentWidth > parent.width ? ScrollBar.AlwaysOn : ScrollBar.AlwaysOff }
                    Column {
                        id: tie
                        spacing: 3
                        readonly property real nameW: Math.min(300 * theme.text, Math.max(200 * theme.text, dv.inner * 0.38))
                        Row {
                            spacing: 3
                            Item { width: tie.nameW; height: 1 }
                            Repeater { model: nc.modelData.run_list
                                       delegate: Text { required property var modelData; width: Math.ceil(46 * theme.text); horizontalAlignment: Text.AlignHCenter
                                                        text: (modelData.time_of_day === "peak" ? "P" : "O") + (modelData.warm ? "*" : "")
                                                        color: theme.c.tx3; font.pixelSize: Math.round(11 * theme.text); font.weight: Font.DemiBold
                                                        HoverHandler { id: rh }
                                                        ToolTip.visible: rh.hovered; ToolTip.text: (modelData.started ? new Date(modelData.started * 1000).toLocaleString(Qt.locale(), "d MMM, HH:mm") : modelData.run_id)
                                                                         + ", " + modelData.time_of_day + (modelData.warm ? ", warm cache" : "") } }
                        }
                        Repeater {
                            model: nc.modelData.grid
                            delegate: Row {
                                id: gr
                                required property var modelData
                                spacing: 3
                                Clip { width: tie.nameW; lines: 2; text: gr.modelData.label; color: theme.c.tx; font.pixelSize: Math.round(12 * theme.text)
                                       font.weight: nc.modelData.picks.indexOf(gr.modelData.uid) >= 0 ? Font.DemiBold : Font.Normal; anchors.verticalCenter: parent.verticalCenter }
                                Repeater {
                                    model: gr.modelData.cells
                                    delegate: Rectangle {
                                        required property var modelData
                                        width: Math.ceil(46 * theme.text); height: Math.ceil(22 * theme.text); radius: 4
                                        color: !modelData ? "transparent" : !modelData.eligible ? theme.c.redBg : modelData.tied ? theme.c.grnBg : theme.c.track
                                        border.color: !modelData ? theme.c.stroke : !modelData.eligible ? theme.c.red : modelData.tied ? theme.c.grn : theme.c.stroke
                                        Text { anchors.centerIn: parent; text: !parent.modelData ? "" : parent.modelData.rank ? "#" + parent.modelData.rank : "\u2013"
                                               color: theme.c.tx; font.pixelSize: Math.round(11 * theme.text) }
                                        HoverHandler { id: gh }
                                        ToolTip.visible: gh.hovered; ToolTip.delay: 200
                                        ToolTip.text: !modelData ? "Not in this test" : !modelData.eligible ? "Not ranked: " + modelData.why_not
                                                      : (modelData.tied ? "Tied with the best, " : "Ranked, ") + "score " + modelData.score.toFixed(1) + " ms"
                                    }
                                }
                            }
                        }
                    }
                }
                Text { visible: nc.modelData.tally.length > 0; text: "How often each resolver was tied with the best (" + nc.modelData.runs + " counted tests)"
                       color: theme.c.tx3; font.pixelSize: Math.round(11 * theme.text); font.weight: Font.DemiBold; Layout.fillWidth: true; wrapMode: Text.Wrap }
                Repeater {
                    model: nc.modelData.tally.slice(0, 12)
                    delegate: GridLayout {
                        required property var modelData
                        readonly property bool pick: nc.modelData.picks.indexOf(modelData.uid) >= 0
                        readonly property bool narrow: dv.inner < 600 * theme.text
                        Layout.fillWidth: true
                        columns: narrow ? 2 : 3
                        columnSpacing: 10; rowSpacing: 2
                        Clip { text: parent.modelData.label; color: theme.c.tx; font.pixelSize: Math.round(12 * theme.text)
                               font.weight: parent.pick ? Font.DemiBold : Font.Normal
                               Layout.columnSpan: parent.narrow ? 2 : 1; Layout.fillWidth: parent.narrow
                               Layout.preferredWidth: parent.narrow ? -1 : Math.min(320 * theme.text, dv.inner * 0.45) }
                        Meter { Layout.fillWidth: true; value: parent.modelData.runs ? parent.modelData.tied / parent.modelData.runs : 0 }
                        Text { text: parent.modelData.tied + " of " + parent.modelData.runs + (parent.modelData.eligible < parent.modelData.runs ? ", failed " + (parent.modelData.runs - parent.modelData.eligible) : "")
                               color: parent.pick ? theme.c.acc : theme.c.tx2; font.pixelSize: Math.round(12 * theme.text)
                               Layout.preferredWidth: Math.max(Math.ceil(110 * theme.text), implicitWidth); horizontalAlignment: Text.AlignRight }
                    }
                }
            }
        }
        Item { Layout.preferredHeight: 8 }
    }
}
