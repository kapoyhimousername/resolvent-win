// The ranking: each resolver address with its score and 95% range on one scale. Filter by protocol and by
// kind, sort by score, name or protocol, and pick a row to see what its score is made of.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../parts"

Card {
    id: rc
    property var units: []            // every unit of the test
    property string selected: ""      // uid of the picked row
    property string proto: "all"
    property string sortBy: "score"
    property bool encryptedOnly: false
    signal pick(string uid)
    readonly property var protoNames: ({udp: "UDP", tcp: "TCP", dot: "DoT", doh: "DoH", doh3: "DoH3", doq: "DoQ"})
    readonly property var protos: {
        var seen = []
        units.forEach(function (u) { if (seen.indexOf(u.protocol) < 0) seen.push(u.protocol) })
        return ["udp", "tcp", "dot", "doh", "doh3", "doq"].filter(function (p) { return seen.indexOf(p) >= 0 })
    }
    readonly property var shown: units.filter(function (u) { return u.rank && (rc.proto === "all" || u.protocol === rc.proto) })
        .sort(function (a, b) {
            if (rc.sortBy === "name") return a.label.localeCompare(b.label)
            if (rc.sortBy === "protocol") return rc.protos.indexOf(a.protocol) - rc.protos.indexOf(b.protocol) || a.rank - b.rank
            return a.rank - b.rank })
    readonly property real scaleMax: Math.max.apply(null, shown.map(function (u) { return u.score_ci[1] || u.score || 0 }).concat([1]))
    readonly property bool narrow: width < 700 * theme.text
    // the range capsules grow from the score mark outward when a new test opens
    property real grow: 1
    onRevealKeyChanged: if (motion.on) growIn.restart(); else grow = 1
    NumberAnimation { id: growIn; target: rc; property: "grow"; from: 0; to: 1; duration: motion.reveal
                      easing.type: Easing.BezierSpline; easing.bezierCurve: motion.decel }
    Layout.fillWidth: true
    Heading { eyebrow: "Ranking"; title: "Score by server"
              helpTitle: "How is the score calculated?"
              helpBody: "The score is the average lookup time in milliseconds, plus a cost for failed lookups and for answers that send you to a more distant website server. Lower is better.\n\nThe shaded bar is the 95% range and the vertical mark is the score. Servers in bold are tied with the fastest when their 95% ranges overlap (this test cannot tell them apart) or when they are less than 3 ms or 5% slower (too small to notice in use). The thin line marks Automatic DNS. Select a row to see the parts of its score." }
    Flow {
        Layout.fillWidth: true; spacing: 12
        Seg { current: rc.proto; onPicked: function (id) { rc.proto = id }
              items: [{id: "all", name: "All", tip: "Show servers of every protocol"}].concat(rc.protos.map(function (p) { return {id: p, name: rc.protoNames[p], tip: "Show " + rc.protoNames[p] + " servers only" } })) }
        Seg { current: rc.sortBy; onPicked: function (id) { rc.sortBy = id }
              items: [{id: "score", name: "By score", tip: "Lowest score first"}, {id: "name", name: "By name", tip: "Alphabetical"},
                      {id: "protocol", name: "By protocol", tip: "Grouped by protocol, lowest score first in each group"}] }
    }
    Para { visible: rc.shown.length === 0; small: true; text: "No ranked server uses this protocol in this test." }
    Repeater {
        model: rc.shown
        delegate: AbstractButton {
            id: row
            required property var modelData
            readonly property var u: modelData
            readonly property var base: rc.units.filter(function (x) { return x.baseline && x.eligible && x.score != null })
                                                 .sort(function (a, b) { return a.score - b.score })[0] || null
            Layout.fillWidth: true
            implicitHeight: grid.implicitHeight + 8
            hoverEnabled: true
            focusPolicy: Qt.StrongFocus
            Accessible.name: u.label + ", rank " + u.rank + ", score " + u.score + " ms"
            ToolTip.visible: hovered; ToolTip.delay: 600
            ToolTip.text: "Score " + u.score.toFixed(1) + " ms, 95% range " + u.score_ci[0].toFixed(1) + " to " + u.score_ci[1].toFixed(1) + " ms. Select to see the parts of the score."
            onClicked: rc.pick(u.uid)
            background: Rectangle { radius: 6; color: rc.selected === row.u.uid ? theme.c.accBg : row.hovered ? theme.c.track : "transparent"
                                    border.width: rc.selected === row.u.uid ? 1 : 0; border.color: Qt.alpha(theme.c.acc, 0.45)
                                    FocusRing { control: row; round: 6 } }
            contentItem: GridLayout {
                id: grid
                columns: rc.narrow ? 3 : 4
                columnSpacing: 10; rowSpacing: 2
                Text { text: row.u.rank; color: row.u.rank === 1 ? theme.c.ember : theme.c.tx3; font.pixelSize: Math.round(12 * theme.text)
                       font.weight: row.u.rank === 1 ? Font.Bold : Font.Normal; font.features: { "tnum": 1 }
                       Layout.preferredWidth: Math.max(Math.ceil(22 * theme.text), implicitWidth); horizontalAlignment: Text.AlignRight }
                Clip { text: row.u.label
                       color: theme.c.tx; font.pixelSize: Math.round(12 * theme.text); font.weight: row.u.tied_best ? Font.DemiBold : Font.Normal
                       Layout.columnSpan: rc.narrow ? 2 : 1
                       Layout.fillWidth: rc.narrow
                       Layout.preferredWidth: rc.narrow ? -1 : Math.min(340 * theme.text, rc.width * 0.4) }
                Item { visible: rc.narrow; Layout.preferredWidth: Math.ceil(22 * theme.text) }
                Item {
                    Layout.fillWidth: true; Layout.preferredHeight: 14
                    Rectangle { anchors.verticalCenter: parent.verticalCenter; width: parent.width; height: 2; color: theme.c.track }
                    Rectangle {   // your network's DNS, for reference
                        visible: !!row.base
                        x: row.base ? parent.width * row.base.score / rc.scaleMax : 0
                        width: 1; height: parent.height; color: theme.c.tx3; opacity: 0.6
                    }
                    Rectangle {   // the 95% range: a capsule, lit from blue to cyan when tied with the fastest
                        readonly property real lowX: parent.width * (row.u.score_ci[0] || row.u.score) / rc.scaleMax
                        readonly property real highX: parent.width * (row.u.score_ci[1] || row.u.score) / rc.scaleMax
                        readonly property real markX: parent.width * row.u.score / rc.scaleMax
                        anchors.verticalCenter: parent.verticalCenter; height: 8; radius: 4
                        x: markX - (markX - lowX) * rc.grow
                        width: Math.max(2, (highX - lowX) * rc.grow)
                        gradient: Gradient {
                            orientation: Gradient.Horizontal
                            GradientStop { position: 0; color: row.u.tied_best ? Qt.alpha(theme.c.acc, 0.38) : theme.c.track }
                            GradientStop { position: 1; color: row.u.tied_best ? Qt.alpha(theme.c.cy, 0.38) : theme.c.track }
                        }
                        border.color: row.u.tied_best ? Qt.alpha(theme.c.acc, 0.85) : theme.c.stroke2
                    }
                    Rectangle {   // the score
                        anchors.verticalCenter: parent.verticalCenter; width: 3; height: 14; radius: 1
                        color: row.u.tied_best ? theme.c.acc : theme.c.tx2
                        x: parent.width * row.u.score / rc.scaleMax - 1
                    }
                }
                Text { text: row.u.score.toFixed(1) + " ms"; color: theme.c.tx; font.pixelSize: Math.round(12 * theme.text)
                       Layout.preferredWidth: Math.max(Math.ceil(72 * theme.text), implicitWidth); horizontalAlignment: Text.AlignRight }
            }
        }
    }
}
