// The decision for one device across the counted tests that include it (decide._device_decisions): use, keep
// or change, which servers, the count behind it, and how much faster or slower than Automatic DNS the first
// server was in each test. It sits in its network's card as an inset well (not a card on a card), with a
// small radar of the per-test results; a "Use" or "Change" verdict gets an ember rail and the route arrow.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../parts"

Rectangle {
    id: dcd
    property var d: null              // one entry of the network's "devices"
    property bool ready: false
    readonly property bool narrow: width < 560 * theme.text
    readonly property bool change: !!d && (d.outcome === "change" || d.outcome === "use")
    // the count behind the verdict: with current servers, the tests that suggested a change, otherwise the
    // tests in which the first pick was tied with the fastest
    // keep or change: the device has current servers entered (older summaries: measured ones)
    readonly property bool byChanges: !!d && (d.entered !== undefined ? !!d.entered : d.current.length > 0)
    // the dots count toward at least 4 tests, as a recommendation needs (decide.evidence does the same)
    readonly property int total: !d ? 0 : Math.max(4, d.runs)
    readonly property int count: !d ? 0 : byChanges ? (d.changes || 0) : d.won
    // the first pick uses DoT, DoH, DoH3 or DoQ (its uid ends with "/protocol")
    readonly property bool encrypted: !!d && d.picks.length > 0 && ["dot", "doh", "doh3", "doq"].indexOf(String(d.picks[0]).split("/").pop()) >= 0
    Layout.fillWidth: true
    implicitHeight: col.implicitHeight + 36
    radius: 10
    color: theme.c.well
    border.color: dcd.change ? Qt.alpha(theme.c.ember, 0.45) : theme.c.stroke
    clip: true
    Rectangle {                         // the ember rail of a recommended change
        visible: dcd.change
        width: 3; radius: 1.5; color: theme.c.ember
        anchors { left: parent.left; top: parent.top; bottom: parent.bottom; margins: 8 }
    }
    Radar {
        width: Math.min(dcd.narrow ? 160 : 220, dcd.height + 40) * theme.text; height: width
        x: dcd.width - width * (dcd.narrow ? 0.55 : 0.85); y: (dcd.height - height) / 2
        strength: dcd.narrow ? 0.45 : 0.8
        tint: theme.c.acc
        clipRect: Qt.rect(-x, -y, dcd.width, dcd.height); clipRadius: dcd.radius
        // one blip per counted test: farther out the more it differed from Automatic DNS, green when faster
        blips: dcd.d ? dcd.d.deltas.map(function (x, i) { return {a: (i * 0.618 + 0.1) % 1, r: 0.25 + Math.min(0.7, Math.abs(x) / 20), good: x < 0} }) : []
    }
    ColumnLayout {
        id: col
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 18 }
        anchors.rightMargin: dcd.narrow ? 18 : 18 + Math.min(200 * theme.text, dcd.width * 0.3)
        spacing: 8
        Text { text: dcd.d ? dcd.d.name : ""; color: theme.c.tx3; font.pixelSize: Math.round(11 * theme.text)
               font.weight: Font.DemiBold; font.letterSpacing: 0.8; font.capitalization: Font.AllUppercase
               Layout.fillWidth: true; wrapMode: Text.Wrap }
        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            Glyph { visible: dcd.change; code: "\uE72A"; size: 16; color: theme.c.ember; Layout.alignment: Qt.AlignTop; Layout.topMargin: 3 }
            Text { text: dcd.d ? dcd.d.verdict : ""; color: theme.c.tx; font.pixelSize: Math.round(17 * theme.text); font.weight: Font.Bold
                   Layout.fillWidth: true; wrapMode: Text.Wrap }
        }
        // the verdict already gives the count, so this line names what the dots show and the rule's need
        // (a "keep" verdict with current servers already states the need, so the line stays hidden there)
        Text { visible: !!dcd.d && dcd.d.runs > 0 && !(dcd.byChanges && dcd.d.outcome === "keep")
               text: !dcd.d ? "" : (dcd.byChanges ? "Tests that suggested a change" : "Tests where the first server tied with the fastest")
                                   + (dcd.d.need ? ": " + dcd.d.need + " of " + dcd.total + " needed" : "")
               color: theme.c.tx3; font.pixelSize: Math.round(12 * theme.text); font.weight: Font.DemiBold
               Layout.fillWidth: true; wrapMode: Text.Wrap }
        SegDots { visible: !!dcd.d && dcd.d.runs > 0; total: dcd.total; filled: dcd.count
                  Layout.preferredWidth: Math.min(280 * theme.text, col.width) }
        Para {
            visible: !!dcd.d && dcd.d.delta_mean != null
            small: true
            text: !dcd.d || dcd.d.delta_mean == null ? ""
                  : dcd.d.labels[0] + " compared with Automatic DNS: " + (dcd.d.delta_mean < 0 ? "−" : "+") + Math.abs(dcd.d.delta_mean).toFixed(0)
                    + " ms per lookup on average, from " + (dcd.d.delta_lo < 0 ? "−" : "+") + Math.abs(dcd.d.delta_lo).toFixed(0) + " to "
                    + (dcd.d.delta_hi < 0 ? "−" : "+") + Math.abs(dcd.d.delta_hi).toFixed(0) + " ms across tests."
                    + (dcd.d.delta_mean > 0 && dcd.encrypted ? " Encrypted DNS usually takes a few milliseconds longer, and it hides lookups from the internet provider." : "")
        }
        Para { visible: !!dcd.d && dcd.d.labels.length > 0; small: true; color: theme.c.tx3
               text: !dcd.d ? "" : dcd.byChanges
                     ? ((dcd.d.current.length ? "It uses " + (dcd.d.current_labels || dcd.d.current).join(" and ") + " now." : "")
                       + (dcd.d.outcome === "change" || !dcd.d.changes ? "" : " When a change was suggested, it was most often to " + dcd.d.labels.join(" and ") + ".")).trim()
                     : "These tests picked " + dcd.d.labels.join(" and ") + " most often."
                       + (dcd.d.outcome === "keep" ? "" : " To get a keep or change answer, enter the servers this device uses now in Settings > Devices.") }
    }
}
