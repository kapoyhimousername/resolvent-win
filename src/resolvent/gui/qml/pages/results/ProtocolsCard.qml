// The best address of each protocol side by side (what each kind of device could get), and how fast the
// websites opened at the addresses the best resolvers gave.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../parts"

Card {
    id: pc
    property var s: null
    property var ranked: []
    readonly property var protoNames: ({udp: "Unencrypted DNS (UDP)", tcp: "Unencrypted DNS (TCP)", dot: "DNS over TLS (DoT)", doh: "DNS over HTTPS (DoH)",
                                        doh3: "DNS over HTTP/3 (DoH3)", doq: "DNS over QUIC (DoQ)"})
    readonly property var bestPer: ["udp", "tcp", "dot", "doh", "doh3", "doq"].map(function (p) {
        return {p: p, u: pc.ranked.filter(function (u) { return u.protocol === p })[0] || null} }).filter(function (x) { return !!x.u })
    readonly property real max: Math.max.apply(null, bestPer.map(function (x) { return x.u.score }).concat([1]))
    readonly property var sites: {
        var out = []
        if (s) (s.https || []).forEach(function (h) { if (out.indexOf(h.site) < 0) out.push(h.site) })
        return out
    }
    // As many of the best addresses as fit beside the site names (one at least).
    readonly property var siteCols: ranked.slice(0, Math.max(1, Math.min(4, Math.floor((width - 40 - 150 * theme.text) / (56 * theme.text + 8)))))
    Layout.fillWidth: true
    visible: bestPer.length > 0
    Heading { eyebrow: "By protocol"; title: "Fastest server for each protocol"
              helpTitle: "Why compare protocols?"
              helpBody: "Devices support different protocols. A router may support only unencrypted DNS, and a phone only DNS over TLS (DoT) or DNS over HTTPS (DoH). This shows the fastest server for each protocol in this test. Encrypted protocols usually take a few more milliseconds, in return for privacy from your internet provider." }
    Repeater {
        model: pc.bestPer
        delegate: GridLayout {
            required property var modelData
            Layout.fillWidth: true
            columns: pc.width < 640 * theme.text ? 1 : 3
            columnSpacing: 10; rowSpacing: 2
            ColumnLayout {
                spacing: 0
                Layout.fillWidth: pc.width < 640 * theme.text
                Layout.preferredWidth: pc.width < 640 * theme.text ? -1 : Math.min(320 * theme.text, pc.width * 0.38)
                RowLayout {             // the protocol as a badge: encrypted ones filled, with a lock
                    spacing: 6
                    Rectangle {
                        readonly property bool enc: ["dot", "doh", "doh3", "doq"].indexOf(modelData.p) >= 0
                        Layout.preferredHeight: Math.ceil(20 * theme.text)
                        Layout.preferredWidth: badgeRow.implicitWidth + 12
                        radius: 5
                        color: enc ? theme.c.cyBg : "transparent"
                        border.width: 1; border.color: enc ? Qt.alpha(theme.c.cy, 0.5) : theme.c.stroke2
                        Row {
                            id: badgeRow
                            anchors.centerIn: parent
                            spacing: 4
                            Glyph { visible: parent.parent.enc; code: "\uE72E"; size: 10; color: theme.c.cy; anchors.verticalCenter: parent.verticalCenter }
                            Text { text: pc.protoNames[modelData.p]; color: parent.parent.enc ? theme.c.cy : theme.c.tx2
                                   font.pixelSize: Math.round(11 * theme.text); font.weight: Font.DemiBold; anchors.verticalCenter: parent.verticalCenter }
                        }
                    }
                }
                Clip { text: modelData.u.label; color: theme.c.tx3; font.pixelSize: Math.round(11 * theme.text); Layout.fillWidth: true }
            }
            Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 8; radius: 4; color: theme.c.track
                        Rectangle { height: parent.height; radius: 4; width: parent.width * modelData.u.score / pc.max
                                    gradient: Gradient {
                                        orientation: Gradient.Horizontal
                                        GradientStop { position: 0; color: modelData.u.tied_best ? theme.c.acc : theme.c.tx3 }
                                        GradientStop { position: 1; color: modelData.u.tied_best ? theme.c.cy : theme.c.tx3 }
                                    } } }
            Text { text: modelData.u.score.toFixed(1) + " ms"; color: theme.c.tx; font.pixelSize: Math.round(12 * theme.text)
                   Layout.preferredWidth: Math.max(Math.ceil(72 * theme.text), implicitWidth); horizontalAlignment: Text.AlignRight }
        }
    }
    Text { visible: pc.sites.length > 0; text: "Website response at each server's answer"; color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text)
           font.weight: Font.DemiBold; Layout.fillWidth: true; wrapMode: Text.Wrap; Layout.topMargin: 6 }
    Para { visible: pc.sites.length > 0; small: true
           text: "Time to the first byte over HTTPS, in milliseconds, from the website address each server returned. A server that sends you to a distant website server makes every page from that site slower, even when its lookups are fast." }
    GridLayout {
        visible: pc.sites.length > 0
        Layout.fillWidth: true
        columns: pc.siteCols.length + 1
        columnSpacing: 8; rowSpacing: 4
        Text { text: "Website"; color: theme.c.tx3; font.pixelSize: Math.round(11 * theme.text); Layout.fillWidth: true }
        Repeater { model: pc.siteCols
                   delegate: Text { required property var modelData; text: "#" + modelData.rank; color: theme.c.tx3; font.pixelSize: Math.round(11 * theme.text)
                                    horizontalAlignment: Text.AlignRight; Layout.preferredWidth: Math.ceil(56 * theme.text)
                                    HoverHandler { id: sh } ToolTip.visible: sh.hovered; ToolTip.text: modelData.label } }
        Repeater {
            model: pc.sites.length * (pc.siteCols.length + 1)
            delegate: Text {
                required property int index
                readonly property int row: Math.floor(index / (pc.siteCols.length + 1))
                readonly property int col: index % (pc.siteCols.length + 1)
                readonly property var hit: col === 0 ? null : (pc.s.https || []).filter(function (h) { return h.site === pc.sites[row] && h.uid === pc.siteCols[col - 1].uid })[0]
                text: col === 0 ? pc.sites[row] : hit ? hit.ms.toFixed(0) : "-"
                color: col === 0 ? theme.c.tx : theme.c.tx2; font.pixelSize: Math.round(12 * theme.text)
                horizontalAlignment: col === 0 ? Text.AlignLeft : Text.AlignRight
                Layout.fillWidth: col === 0; Layout.preferredWidth: col === 0 ? -1 : Math.ceil(56 * theme.text)
                wrapMode: col === 0 ? Text.WrapAnywhere : Text.NoWrap
            }
        }
    }
}
