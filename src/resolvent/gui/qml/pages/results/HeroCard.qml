// The answer first: the best resolver for this network against the network's own DNS, how much faster per
// everyday lookup, and how much evidence the tests so far give for a change. A translucent radar sits behind
// it, with the ranked resolvers placed by speed (nearer the center is faster).
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../parts"

Rectangle {
    id: hc
    property var s: null              // the summary
    property var ranked: []
    property var base: null           // this network's DNS (the baseline)
    property var dec: null            // Decide's entry for this network, or null
    property var current: null        // the test in the list (path, run_id)
    readonly property var best: ranked.length ? ranked[0] : null
    readonly property real delta: best && base ? best.score - base.score : 0
    readonly property bool narrow: width < 640 * theme.text
    readonly property var tally: dec && best ? dec.tally.filter(function (t) { return t.uid === best.uid })[0] || null : null
    // the decision's own reading of this server (decide.evidence), or the first-test note without a decision
    readonly property var ev: tally && tally.evidence ? tally.evidence
                              : {tied: 0, runs: 0, total: 4, recommended: false, note: hc.dec ? notCounted : noCounted}
    readonly property string notCounted: "This server was not in any test on this network that counts toward a recommendation."
    readonly property string noCounted: "No tests on this network count toward a recommendation yet. A recommendation needs 4 Standard or Thorough tests: 2 at peak hours and 2 off-peak, on at least 2 different days."
    Layout.fillWidth: true
    clip: true
    color: theme.c.card; radius: 8; border.color: theme.c.stroke
    implicitHeight: col.implicitHeight + 40
    Radar {
        id: radar
        x: hc.narrow ? hc.width - width * 0.62 : hc.width - width - 12
        y: hc.narrow ? -height * 0.25 : (hc.height - height) / 2
        width: hc.narrow ? 220 : Math.min(260 * theme.text, hc.width * 0.34)
        height: width
        strength: hc.narrow ? 0.55 : 1
        rings: 5; spokes: 12
        blips: hc.ranked.slice(0, 10).map(function (u, i) {
            var lo = hc.ranked[0].score, hi = hc.ranked[Math.min(hc.ranked.length, 10) - 1].score
            return {a: (i * 0.618) % 1, r: hi > lo ? 0.15 + 0.8 * (u.score - lo) / (hi - lo) : 0.3, good: i === 0} })
    }
    ColumnLayout {
        id: col
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 20 }
        anchors.rightMargin: hc.narrow ? 20 : radar.width + 36
        spacing: 10
        Text { text: hc.best && hc.base && hc.best.uid === hc.base.uid ? "Fastest server, Automatic DNS" : "Fastest server"
               color: theme.c.tx3; font.pixelSize: Math.round(11 * theme.text); font.weight: Font.DemiBold; font.letterSpacing: 0.6
               font.capitalization: Font.AllUppercase; Layout.fillWidth: true; wrapMode: Text.Wrap }
        Text { text: hc.best ? hc.best.label : "No server could be ranked in this test"; color: theme.c.tx
               font.pixelSize: Math.round(24 * theme.text); font.weight: Font.Bold; Layout.fillWidth: true; wrapMode: Text.Wrap }
        // the two bars: the best and the network's own DNS, on one scale from zero
        Repeater {
            model: hc.best && hc.base && hc.best.uid !== hc.base.uid ? [{name: hc.best.name, v: hc.best.score, good: true},
                                                                         {name: "Automatic DNS", v: hc.base.score, good: false}] : []
            delegate: ColumnLayout {
                required property var modelData
                Layout.fillWidth: true
                spacing: 3
                RowLayout {
                    Layout.fillWidth: true
                    Text { text: modelData.name; color: theme.c.tx2; font.pixelSize: Math.round(12 * theme.text); Layout.fillWidth: true; wrapMode: Text.Wrap }
                    Text { text: modelData.v.toFixed(0) + " ms"; color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold }
                }
                Rectangle {
                    Layout.fillWidth: true; Layout.preferredHeight: 8; radius: 4; color: theme.c.track
                    Rectangle { height: parent.height; radius: 4; color: modelData.good ? theme.c.grn : theme.c.tx3
                                width: parent.width * modelData.v / Math.max(hc.best.score, hc.base.score) }
                }
            }
        }
        Text {
            visible: !!hc.best && !!hc.base && hc.best.uid !== hc.base.uid
            Layout.fillWidth: true; wrapMode: Text.Wrap
            color: hc.delta < 0 ? theme.c.grn : theme.c.amb
            font.pixelSize: Math.round(14 * theme.text); font.weight: Font.DemiBold
            text: !hc.base ? "" : Math.abs(hc.delta).toFixed(0) + " ms " + (hc.delta < 0 ? "faster" : "slower") + " per lookup than Automatic DNS ("
                  + Math.abs(100 * hc.delta / hc.base.score).toFixed(0) + "%)"
        }
        Para { visible: !!hc.best && !hc.base; small: true
               text: "Automatic DNS was not in this test, so these scores cannot be compared with the DNS this network uses now. Include it in the next test." }
        // evidence: in how many of the counted tests on this network this server was tied with the fastest
        ColumnLayout {
            visible: !!hc.best && !!hc.s && hc.s.profile !== "custom"
            Layout.fillWidth: true
            spacing: 4
            Text { text: "Evidence"
                   color: theme.c.tx3; font.pixelSize: Math.round(11 * theme.text); font.weight: Font.DemiBold; font.letterSpacing: 0.5
                   font.capitalization: Font.AllUppercase
                   Layout.fillWidth: true; wrapMode: Text.Wrap }
            SegDots { total: hc.ev.total; filled: hc.ev.tied; Layout.preferredWidth: Math.min(260 * theme.text, parent.width) }
            Para { small: true; text: hc.ev.note }
        }
        Para { visible: !!hc.s && hc.s.profile === "custom"; small: true
               text: "Custom tests can be compared with other tests but do not count toward a recommendation, because their length can change from test to test." }
        Flow {
            Layout.fillWidth: true; spacing: 6
            Tag { visible: !!hc.s && !!hc.s.previous_on_network && hc.s.previous_on_network.warm; tone: "warn"; glyph: "\uE7BA"
                  text: "Router cache may be warm"
                  tip: hc.s && hc.s.previous_on_network ? "This test started " + Math.round(hc.s.previous_on_network.gap_minutes) + " min after the previous test on this network. The router may still hold answers from it, which makes Automatic DNS look faster than usual." : "" }
            Tag { visible: !!hc.s && !!hc.s.network && !!hc.s.network.provider && !!hc.s.network.provider.label; tone: "mute"
                  text: hc.s && hc.s.network && hc.s.network.provider ? (hc.s.network.provider.shown || hc.s.network.provider.label) : ""
                  tip: "Internet provider during this test. One internet provider can use several network numbers (ASNs), so the number can change while the network stays the same." }
            Tag { visible: !!hc.s; tone: "mute"; text: hc.s ? (hc.s.profile_title || hc.s.profile) + " test, " + hc.s.time_of_day : ""
                  tip: hc.s && hc.s.peak_hours ? "Peak hours on this network: " + theme.hours(hc.s.peak_hours) + ". Most of the test ran " + (hc.s.time_of_day === "peak" ? "inside" : "outside") + " them." : "" }
        }
        BtnRow {
            Btn { text: "Open report"; glyph: "\uE8A5"; tip: "Opens report.html in your browser, to read, print or share"
                  onClicked: backend.openFolder(hc.current.path + "/report.html") }
            Btn { text: "Open test folder"; glyph: "\uE838"; tip: "Results as CSV and text, the analysis, and every lookup sent"
                  onClicked: backend.openFolder(hc.current.path) }
        }
    }
}
