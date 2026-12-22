// The answer first, on the page's feature card: the fastest server against Automatic DNS as one large
// number, the two scores as bars, and the evidence from the counted tests as a ring. A radar scope sits
// beside it with the ranked servers placed by speed (nearer the center is faster, the fastest in ember),
// each at the same bearing in every test. On a new test the number counts up, the bars grow, the blips
// appear from the center outward and an echo marks the fastest.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../parts"

Card {
    id: hc
    level: 3
    gap: 10
    revealKey: s ? s.run_id : undefined
    order: 0
    // the counted tests on this network stand behind this one: up to 2 sheets peek out under the card
    stack: dec && dec.runs ? Math.min(2, Math.max(0, dec.runs - 1)) : 0
    implicitHeight: Math.max(contentHeight, narrow ? 0 : radar.height + 32)
    property var s: null              // the summary
    property var ranked: []
    property var base: null           // this network's DNS (the baseline), when it was ranked
    property bool baseUnranked: false // Automatic DNS was tested but failed the reliability checks
    // Automatic DNS tied with the fastest: the 95% ranges overlap or the difference is too small to notice
    readonly property bool baseTied: !!base && !!best && base.uid !== best.uid && !!base.tied_best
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
    readonly property string noCounted: "No tests on this network count toward a recommendation yet. A recommendation needs 4 Standard or Thorough tests: 2 at peak hours and 2 off-peak, on at least 2 different days. Tests from before version 2.1.0 do not count, because they were measured differently."
    // A stable bearing for each server (from its id), so a server sits at the same place in every test.
    function bearing(uid) {
        var h = 2166136261
        for (var i = 0; i < uid.length; ++i) { h ^= uid.charCodeAt(i); h = (h * 16777619) >>> 0 }
        return (h % 3600) / 3600
    }
    property real grow: 1
    onRevealKeyChanged: if (motion.on) growIn.restart(); else grow = 1
    NumberAnimation { id: growIn; target: hc; property: "grow"; from: 0; to: 1; duration: motion.reveal
                      easing.type: Easing.BezierSpline; easing.bezierCurve: motion.decel }
    deco: Radar {
        id: radar
        x: hc.narrow ? hc.width - width * 0.62 : hc.width - width - 16
        y: hc.narrow ? -height * 0.25 : Math.max(16, (hc.height - height) / 2)
        width: hc.narrow ? 220 : Math.min(280 * theme.text, hc.width * 0.36)
        height: width
        strength: hc.narrow ? 0.55 : 1.1
        rings: 5; spokes: 12; ticks: hc.narrow ? 0 : 48
        revealKey: hc.revealKey
        clipRect: Qt.rect(-x, -y, hc.width, hc.height); clipRadius: hc.radius
        blips: hc.ranked.slice(0, 10).map(function (u, i) {
            var lo = hc.ranked[0].score, hi = hc.ranked[Math.min(hc.ranked.length, 10) - 1].score
            return {a: hc.bearing(u.uid), r: hi > lo ? 0.15 + 0.8 * (u.score - lo) / (hi - lo) : 0.3, good: !!u.tied_best, pick: i === 0} })
    }
    ColumnLayout {
        Layout.fillWidth: true
        Layout.rightMargin: hc.narrow ? 0 : radar.width + 20
        spacing: 10
        Heading {
            level: 3
            eyebrow: hc.best && hc.base && hc.best.uid === hc.base.uid ? "Fastest server is Automatic DNS" : "Fastest server"
            title: hc.best ? hc.best.label : "No server could be ranked in this test"
        }
        // the answer as one large number: how much faster or slower than Automatic DNS per lookup
        Flow {
            visible: !!hc.best && !!hc.base && hc.best.uid !== hc.base.uid
            Layout.fillWidth: true
            spacing: 10
            CountUp {
                id: big
                value: Math.abs(hc.delta)
                revealKey: hc.revealKey
                format: function (v) { return Math.round(v).toString() }
                color: hc.baseTied ? theme.c.tx2 : hc.delta < 0 ? theme.c.grn : theme.c.amb
                font.pixelSize: Math.round(44 * (1 + (theme.text - 1) * 0.5)); font.weight: Font.DemiBold
                font.family: Qt.platform.os === "windows" ? "Segoe UI Variable Display" : Qt.application.font.family
            }
            Text {
                width: Math.min(implicitWidth, parent.width)
                height: big.height; verticalAlignment: Text.AlignBottom; bottomPadding: Math.round(8 * theme.text)
                wrapMode: Text.Wrap
                text: !hc.base ? "" : "ms " + (hc.delta < 0 ? "faster" : "slower") + " per lookup than Automatic DNS ("
                      + Math.abs(100 * hc.delta / hc.base.score).toFixed(0) + "%)"
                color: theme.c.tx2; font.pixelSize: Math.round(14 * theme.text); font.weight: Font.DemiBold
            }
        }
        // the two bars: the best and Automatic DNS, on one scale from zero, growing on a new test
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
                    Text { text: modelData.v.toFixed(0) + " ms"; color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold
                           font.features: { "tnum": 1 } }
                }
                Rectangle {
                    Layout.fillWidth: true; Layout.preferredHeight: 8; radius: 4; color: theme.c.track
                    Rectangle {
                        height: parent.height; radius: 4
                        width: parent.width * modelData.v / Math.max(hc.best.score, hc.base.score) * hc.grow
                        gradient: Gradient {
                            orientation: Gradient.Horizontal
                            GradientStop { position: 0; color: modelData.good ? theme.c.grn : theme.c.tx3 }
                            GradientStop { position: 1; color: modelData.good ? theme.c.cy : theme.c.tx3 }
                        }
                    }
                }
            }
        }
        Para { visible: hc.baseTied; small: true
               text: "Automatic DNS was tied with the fastest in this test. A change of servers would make no noticeable difference." }
        Para { visible: !!hc.best && !hc.base; small: true
               text: hc.baseUnranked ? "Automatic DNS failed the reliability checks in this test. It is listed under Not ranked. The scores are not compared with it."
                                     : "Automatic DNS was not in this test. Include it in the next test to compare these scores with the DNS this network uses now." }
    }
    // evidence: in how many of the counted tests on this network this server was tied with the fastest
    RowLayout {
        visible: !!hc.best && !!hc.s && hc.s.profile !== "custom"
        Layout.fillWidth: true
        Layout.rightMargin: hc.narrow ? 0 : radar.width + 20
        spacing: 12
        ProgressRing {
            have: hc.ev.tied; need: Math.max(1, hc.ev.total > 4 ? hc.ev.total : 4)
            tint: hc.ev.recommended ? theme.c.ember : theme.c.acc
            doneTint: theme.c.grn
            revealKey: hc.revealKey
            Layout.preferredWidth: 44; Layout.preferredHeight: 44; Layout.alignment: Qt.AlignTop
        }
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 2
            Text { text: "Evidence"; color: theme.c.tx3Hi; font.pixelSize: Math.round(11 * theme.text); font.weight: Font.DemiBold
                   font.letterSpacing: 0.8; font.capitalization: Font.AllUppercase; Layout.fillWidth: true }
            Para { small: true; text: hc.ev.note }
        }
    }
    Para { visible: !!hc.s && hc.s.profile === "custom"; small: true; Layout.rightMargin: hc.narrow ? 0 : radar.width + 20
           text: "Custom tests can be compared with other tests. They do not count toward a recommendation because their length can change." }
    Flow {
        Layout.fillWidth: true; spacing: 6
        Layout.rightMargin: hc.narrow ? 0 : radar.width + 20
        Tag { visible: !!hc.s && !!hc.s.previous_on_network && hc.s.previous_on_network.warm; tone: "warn"; glyph: "\uE7BA"
              text: "Router cache may be warm"
              tip: hc.s && hc.s.previous_on_network && hc.s.previous_on_network.gap_minutes != null ? "This test started " + Math.round(hc.s.previous_on_network.gap_minutes) + " min after the previous test on this network. The router may still hold answers from it. Automatic DNS then looks faster than usual." : "" }
        Tag { visible: !!hc.s && !!hc.s.network && !!hc.s.network.provider && !!hc.s.network.provider.label; tone: "mute"
              text: hc.s && hc.s.network && hc.s.network.provider ? (hc.s.network.provider.shown || hc.s.network.provider.label) : ""
              tip: "Internet provider during this test. A provider can have several network numbers (ASNs). The number can change while the network stays the same." }
        Tag { visible: !!hc.s; tone: "mute"; text: hc.s ? (hc.s.profile_title || hc.s.profile) + " test" + (hc.s.time_of_day ? ", " + hc.s.time_of_day : "") : ""
              tip: hc.s && hc.s.peak_hours ? "Peak hours on this network: " + theme.hours(hc.s.peak_hours) + ". Most of the test ran " + (hc.s.time_of_day === "peak" ? "inside" : "outside") + " them." : "" }
    }
    BtnRow {
        Layout.rightMargin: hc.narrow ? 0 : radar.width + 20
        Btn { text: "Open report"; glyph: "\uE8A5"; tip: "Opens the report in your browser. It is one page with every result (report.html)."
              onClicked: backend.openFolder(hc.current.path + "/report.html") }
        Btn { text: "Open test folder"; glyph: "\uE838"; tip: "Opens the folder with the results as CSV and text and every lookup sent"
              onClicked: backend.openFolder(hc.current.path) }
    }
}
