// Name by name: the middle answer time of each name for the best addresses. Darker is slower than the
// fastest address for that name, so a resolver that is slow only for some sites stands out.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../parts"

Card {
    id: hm
    property var s: null
    property var ranked: []
    property int showNames: 25
    readonly property color acc: theme.c.acc     // a color, so its red, green and blue can be read
    // As many of the best addresses as fit (at least two), and your network's DNS last.
    readonly property int fit: Math.max(2, Math.floor((width - 40 - nameW) / (Math.ceil(40 * theme.text) + 2)))
    readonly property var cols: {
        var base = s ? s.units.filter(function (u) { return u.baseline && u.score != null })[0] : null
        var room = Math.min(base ? 6 : 5, fit)
        var out = ranked.filter(function (u) { return !base || u.uid !== base.uid }).slice(0, base ? room - 1 : room)
        if (base) out.push(base)
        return out
    }
    readonly property var rows: s ? (s.per_name || []).filter(function (r) { return hm.cols.some(function (c) { return r.ms[c.uid] != null }) }) : []
    readonly property real cellW: Math.max(Math.ceil(40 * theme.text), Math.min(90 * theme.text, Math.floor((width - 40 - nameW) / Math.max(1, cols.length)) - 2))
    readonly property real nameW: Math.max(90, Math.min(220 * theme.text, (width - 40) * 0.36))
    Layout.fillWidth: true
    visible: !hide && (rows.length > 0 && cols.length > 1)
    Heading { eyebrow: "By domain"; title: "Lookup time by domain"
              helpTitle: "How do I read this grid?"
              helpBody: "Each cell is the median lookup time of one domain on one server, in milliseconds. Stronger color means slower than the fastest server for that domain. A single value a little above 1000 ms is usually one lost packet. The columns are the 5 fastest servers and Automatic DNS (Auto)." }
    Row {
        Layout.fillWidth: true
        spacing: 2
        Item { width: hm.nameW; height: 1 }
        Repeater {
            model: hm.cols
            delegate: Text { required property var modelData; required property int index
                             width: hm.cellW; text: modelData.baseline ? "Auto" : "#" + modelData.rank; horizontalAlignment: Text.AlignHCenter
                             color: theme.c.tx2; font.pixelSize: Math.round(11 * theme.text); font.weight: Font.DemiBold
                             HoverHandler { id: hh }
                             ToolTip.visible: hh.hovered; ToolTip.text: modelData.label }
        }
    }
    Repeater {
        model: hm.rows.slice(0, hm.showNames)
        delegate: Row {
            id: r
            required property var modelData
            readonly property real lo: Math.min.apply(null, hm.cols.map(function (c) { return modelData.ms[c.uid] != null ? modelData.ms[c.uid] : 1e9 }))
            readonly property real hi: Math.max.apply(null, hm.cols.map(function (c) { return modelData.ms[c.uid] != null ? modelData.ms[c.uid] : 0 }))
            Layout.fillWidth: true
            spacing: 2
            Clip { width: hm.nameW; lines: 3; text: r.modelData.q; color: theme.c.tx; font.pixelSize: Math.round(11 * theme.text); anchors.verticalCenter: parent.verticalCenter }
            Repeater {
                model: hm.cols
                delegate: Rectangle {
                    required property var modelData
                    readonly property var v: r.modelData.ms[modelData.uid]
                    readonly property real f: v == null ? 0 : (v - r.lo) / Math.max(r.hi - r.lo, r.lo, 10)   // full color from twice the fastest time
                    width: hm.cellW; height: Math.ceil(20 * theme.text); radius: 3
                    color: v == null ? "transparent" : Qt.rgba(hm.acc.r, hm.acc.g, hm.acc.b, 0.08 + 0.72 * f)
                    border.color: v == null ? theme.c.stroke : "transparent"
                    HoverHandler { id: ch }
                    ToolTip.visible: ch.hovered; ToolTip.delay: 200
                    ToolTip.text: r.modelData.q + "\n" + modelData.label + ": " + (v == null ? "Not asked" : v.toFixed(1) + " ms, " + (v - r.lo).toFixed(1) + " ms slower than the fastest server")
                    Text { anchors.centerIn: parent; text: v == null ? "" : v.toFixed(0)
                           color: f > 0.8 ? theme.c.accTx : theme.c.tx; font.pixelSize: Math.round(10 * theme.text) }
                }
            }
        }
    }
    BtnRow {
        Btn { visible: hm.rows.length > hm.showNames; text: "Show " + Math.min(50, hm.rows.length - hm.showNames) + " more domains"
              tip: "Domains asked of the most servers are listed first"; onClicked: hm.showNames += 50 }
        Btn { visible: hm.showNames > 25; text: "Show first 25 only"; onClicked: hm.showNames = 25 }
    }
    Para { small: true; text: theme.count(hm.rows.length, "domain") + " in this test. Each cell shows milliseconds." }
}
