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
    // Peak hours as set in Settings, for example "7 PM to 11 PM" (theme.hours, as everywhere else).
    readonly property var peak: app && app.catalog && app.catalog.settings.peak_hours ? app.catalog.settings.peak_hours : [19, 23]
    readonly property string peakText: theme.hours(peak)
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
            Heading { eyebrow: "Decide"; title: dv.networks !== null && dv.networks.length === 0 ? "No tests count toward a recommendation yet" : "Recommendations by network"
                      helpTitle: "When does Resolvent recommend a change?"
                      helpBody: "After 4 Standard or Thorough tests on the same network: 2 at peak hours (" + dv.peakText + " unless the network has its own peak hours) and 2 off-peak, on at least 2 different days. One test can be affected by a brief slowdown, so a single test is never enough.\n\nA recommended server must be tied with the fastest in at least 3 of every 4 tests and be ranked in all of them. Quick, Overnight, Custom, stopped and imported tests can be compared but are not counted." }
            Para { visible: dv.error !== ""; text: dv.error; color: theme.c.red }
Item { visible: dv.networks !== null && dv.networks.length === 0; Layout.fillWidth: true; Layout.preferredHeight: 96
                   DecoField { anchors.fill: parent; fade: Math.max(width * 0.35, 80); clipRadius: 8 } }
            Para { visible: dv.networks !== null && dv.networks.length === 0
                   text: "A recommendation needs 4 Standard or Thorough tests on a network, 2 at peak hours and 2 off-peak, on at least 2 different days. Quick tests show early results but are not counted." }
            BtnRow { visible: dv.networks !== null && dv.networks.length === 0 && !!dv.app
                     Btn { text: "Go to Test page"; accent: true; glyph: "\uEC4A"; onClicked: dv.app.page = "test" } }
        }
        Repeater {
            model: dv.networks || []
            delegate: Card {
                id: nc
                required property var modelData
                required property int index
                Layout.fillWidth: true
                level: index === 0 ? 3 : 2          // the first network's verdict is this view's feature card
                revealKey: dv.networks ? nc.modelData.network_id + ":" + nc.modelData.runs : undefined
                order: index
                Heading { level: nc.level; eyebrow: "Network"; title: nc.modelData.network
                          helpTitle: "What do the counts mean?"
                          helpBody: "Each tile counts the completed Standard and Thorough tests on this network. The bars below show, for each server, in how many of those tests it was tied with the fastest." }
                // Three progress tiles: tests at peak, tests off-peak, days, each with a ring that fills toward 2.
                GridLayout {
                    Layout.fillWidth: true
                    columns: dv.inner < 640 * theme.text ? 1 : 3
                    columnSpacing: 10; rowSpacing: 10
                    Repeater {
                        model: [{name: "Peak hours", have: nc.modelData.peak, need: 2, tip: "Tests that ran mostly during peak hours, " + theme.hours(nc.modelData.peak_hours || [19, 23])},
                                {name: "Off-peak", have: nc.modelData.off_peak, need: 2, tip: "Tests that ran mostly outside peak hours"},
                                {name: "Days", have: nc.modelData.days, need: 2, tip: "Different days with at least 1 counted test", days: true}]
                        delegate: Rectangle {        // an inset well on the card, not a card on a card
                            id: tile
                            required property var modelData
                            readonly property bool done: modelData.have >= modelData.need
                            Layout.fillWidth: true
                            Layout.fillHeight: true      // one height for the row, when one tile's count wraps
                            implicitHeight: tileRow.implicitHeight + 24
                            radius: 10
                            color: theme.c.well
                            border.color: done ? Qt.alpha(theme.c.grn, 0.45) : theme.c.stroke
                            HoverHandler { id: th }
                            ToolTip.visible: th.hovered; ToolTip.text: modelData.tip; ToolTip.delay: 400
                            RowLayout {
                                id: tileRow
                                anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 12 }
                                spacing: 12
                                ProgressRing { have: tile.modelData.have; need: tile.modelData.need; revealKey: nc.revealKey
                                               Layout.preferredWidth: 44; Layout.preferredHeight: 44 }
                                ColumnLayout {
                                    Layout.fillWidth: true
                                    spacing: 2
                                    Text { text: tile.modelData.name; color: theme.c.tx2; font.pixelSize: Math.round(12 * theme.text); font.weight: Font.DemiBold
                                           Layout.fillWidth: true; wrapMode: Text.Wrap }
                                    Text { text: tile.modelData.have + (tile.modelData.days ? (tile.modelData.have === 1 ? " day" : " days") : (tile.modelData.have === 1 ? " test" : " tests")) + ", " + tile.modelData.need + " needed"
                                           color: tile.done ? theme.c.grn : theme.c.tx; font.pixelSize: Math.round(18 * theme.text); font.weight: Font.Bold
                                           font.features: { "tnum": 1 }
                                           Layout.fillWidth: true; wrapMode: Text.Wrap }
                                }
                            }
                        }
                    }
                }
                Para { text: nc.modelData.verdict; font.weight: Font.DemiBold }
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    Glyph { code: nc.modelData.ready ? "\uE73E" : "\uE916"; size: 14; color: nc.modelData.ready ? theme.c.grn : theme.c.acc; Layout.alignment: Qt.AlignTop; Layout.topMargin: 2 }
                    Para { text: nc.modelData.next; small: true }
                }
                Repeater {
                    model: nc.modelData.devices
                    delegate: DecisionCard { required property var modelData; d: modelData; ready: nc.modelData.ready }
                }
                Para { small: true; visible: nc.modelData.warm_runs.length > 0
                       text: nc.modelData.warm_runs.length + (nc.modelData.warm_runs.length === 1 ? " test" : " tests") + " started within 6 hours of the previous test on this network. The router cache may still have held answers, so Automatic DNS may look faster in them than usual. These tests still count." }
                Para { small: true; visible: nc.modelData.providers.length > 0
                       text: "Internet provider: " + nc.modelData.providers.join(", ") + ". Tests count for one network even when the internet provider moves the line to another of its network numbers." }
                Para { small: true; visible: Object.keys(nc.modelData.not_counted).length > 0
                       text: "Not counted toward a recommendation: " + Object.keys(nc.modelData.not_counted).map(function (k) { var n = nc.modelData.not_counted[k]
                             return n + " " + ({custom: "Custom", length: "Quick or Overnight", imported: "imported", stopped: "stopped", method: "pre-2.1.0"})[k] + (n === 1 ? " test" : " tests") }).join(", ") + ". These tests can still be compared." }
                // The tie grid: each resolver against each counted test, oldest first. Filled: tied with the best.
                Text { visible: nc.modelData.grid.length > 0; text: "Results by test"; color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold
                       Layout.fillWidth: true; Layout.topMargin: 6 }
                Para { visible: nc.modelData.grid.length > 0; small: true
                       text: "Each column is one test, oldest first. P marks a peak-hours test, O an off-peak test, and * a test where the router cache may have been warm. Green means tied with the fastest, gray means ranked but slower, and red with NR means not ranked. Each number is the rank, and a dash means the server was not in that test. Point to a cell for the score." }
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
                                                                         + ", " + modelData.time_of_day + (modelData.warm ? ", router cache may be warm" : "") } }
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
                                        Text { anchors.centerIn: parent; text: !parent.modelData ? "-" : parent.modelData.rank ? "#" + parent.modelData.rank : "NR"   // as in Compare: a dash is not in the test
                                               color: theme.c.tx; font.pixelSize: Math.round(11 * theme.text) }
                                        HoverHandler { id: gh }
                                        ToolTip.visible: gh.hovered; ToolTip.delay: 200
                                        ToolTip.text: !modelData ? "Not in this test" : !modelData.eligible ? "Not ranked. " + modelData.why_not
                                                      : (modelData.tied ? "Tied with the fastest. " : "Ranked, slower than the fastest. ") + "Score " + modelData.score.toFixed(1) + " ms."
                                    }
                                }
                            }
                        }
                    }
                }
                Text { visible: nc.modelData.tally.length > 0; text: "Tied with the fastest, by server (" + nc.modelData.runs + (nc.modelData.runs === 1 ? " counted test)" : " counted tests)")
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
                        Text { text: parent.modelData.tied + " of " + parent.modelData.runs + (parent.modelData.eligible < parent.modelData.runs ? ", not ranked in " + (parent.modelData.runs - parent.modelData.eligible) : "")
                               color: parent.pick ? theme.c.acc : theme.c.tx2; font.pixelSize: Math.round(12 * theme.text)
                               Layout.preferredWidth: Math.max(Math.ceil(110 * theme.text), implicitWidth); horizontalAlignment: Text.AlignRight }
                    }
                }
            }
        }
        Item { Layout.preferredHeight: 8 }
    }
}
