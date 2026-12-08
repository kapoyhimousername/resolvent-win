// The decision for one device across the counted tests: keep or change, which servers, how many tests they
// won, and how much faster or slower than the network's own DNS they were in every test. The radar web
// sits behind it, as on the hero card.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../parts"

Rectangle {
    id: dcd
    property var d: null              // one entry of the network's "devices"
    property bool ready: false
    readonly property bool narrow: width < 560 * theme.text
    readonly property bool change: !!d && d.verdict.indexOf("Change") === 0
    Layout.fillWidth: true
    implicitHeight: col.implicitHeight + 36
    radius: 8
    color: dcd.change ? theme.c.grnBg : theme.c.card2
    border.color: dcd.change ? theme.c.grn : theme.c.stroke
    clip: true
    Radar {
        width: Math.min(dcd.narrow ? 160 : 220, dcd.height + 40) * theme.text; height: width
        x: dcd.width - width * (dcd.narrow ? 0.55 : 0.85); y: (dcd.height - height) / 2
        strength: dcd.narrow ? 0.45 : 0.8
        tint: dcd.change ? theme.c.grn : theme.c.acc
        blips: dcd.d ? dcd.d.deltas.map(function (x, i) { return {a: (i * 0.618 + 0.1) % 1, r: 0.25 + Math.min(0.7, Math.abs(x) / 20), good: x < 0} }) : []
    }
    ColumnLayout {
        id: col
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 18 }
        anchors.rightMargin: dcd.narrow ? 18 : 18 + Math.min(200 * theme.text, dcd.width * 0.3)
        spacing: 8
        Text { text: dcd.d ? "DECISION FOR " + dcd.d.name.toUpperCase() : ""; color: theme.c.tx3; font.pixelSize: Math.round(11 * theme.text)
               font.weight: Font.DemiBold; font.letterSpacing: 0.6; Layout.fillWidth: true; wrapMode: Text.Wrap }
        Text { text: dcd.d ? dcd.d.verdict : ""; color: theme.c.tx; font.pixelSize: Math.round(18 * theme.text); font.weight: Font.Bold
               Layout.fillWidth: true; wrapMode: Text.Wrap }
        Text { visible: !!dcd.d && dcd.d.runs > 0; text: dcd.d ? "WON " + dcd.d.won + " OF " + dcd.d.runs + " TESTS" : ""
               color: theme.c.tx3; font.pixelSize: Math.round(11 * theme.text); font.weight: Font.DemiBold; font.letterSpacing: 0.5; Layout.fillWidth: true }
        SegDots { visible: !!dcd.d && dcd.d.runs > 0; total: dcd.d ? dcd.d.runs : 0; filled: dcd.d ? dcd.d.won : 0
                  Layout.preferredWidth: Math.min(280 * theme.text, col.width) }
        Para {
            visible: !!dcd.d && dcd.d.delta_mean != null
            small: true
            text: !dcd.d || dcd.d.delta_mean == null ? ""
                  : (dcd.d.delta_mean < 0 ? "−" : "+") + Math.abs(dcd.d.delta_mean).toFixed(0) + " ms compared with your network's DNS on average, and between "
                    + (dcd.d.delta_lo < 0 ? "−" : "+") + Math.abs(dcd.d.delta_lo).toFixed(0) + " and " + (dcd.d.delta_hi < 0 ? "−" : "+") + Math.abs(dcd.d.delta_hi).toFixed(0)
                    + " ms in every test." + (dcd.d.delta_mean > 0 ? " Encrypted DNS costs a little time for the privacy it gives." : "")
        }
        Para { visible: !!dcd.d && dcd.d.labels.length > 0; small: true; color: theme.c.tx3
               text: dcd.d ? "Picked most often: " + dcd.d.labels.join(" and ") + "." + (dcd.d.current.length ? " Uses now: " + dcd.d.current.length + " known server" + (dcd.d.current.length > 1 ? "s" : "") + "." : " Add the servers it uses now in Settings, Devices, to get a keep or change answer.") : "" }
    }
}
