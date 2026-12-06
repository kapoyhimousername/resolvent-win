// The decision: per network, whether there are enough tests to change DNS, and what to pick.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../parts"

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
    function load() {
        networks = null; error = ""
        app.call("decide", {}, function (ok, d) { if (ok) dv.networks = d; else dv.error = d })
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
