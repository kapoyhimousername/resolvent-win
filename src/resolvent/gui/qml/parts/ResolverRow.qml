// One resolver in the list: check box, name, operator, its protocols, and whether it filters.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

AbstractButton {
    id: r
    property var resolver: ({})
    property bool on: false
    signal flip()
    onClicked: flip()
    implicitHeight: Math.max(58, contentItem.implicitHeight + 16)
    hoverEnabled: true
    Accessible.role: Accessible.CheckBox
    Accessible.name: resolver.name || ""
    Accessible.checked: on
    ToolTip.visible: hovered; ToolTip.delay: 600
    ToolTip.text: (resolver.name || "") + ((resolver.notes || "") !== "" ? "\n" + resolver.notes : "")
    background: Rectangle {
        radius: 6
        color: r.on ? theme.c.solid : (r.hovered ? theme.c.card : theme.c.card2)
        border.color: r.on ? theme.c.acc : theme.c.stroke
    }
    contentItem: RowLayout {
        spacing: 10
        Rectangle {
            Layout.leftMargin: 6
            width: 16; height: 16; radius: 3
            color: r.on ? theme.c.acc : "transparent"
            border.color: r.on ? theme.c.acc : theme.c.stroke2
            Glyph { anchors.centerIn: parent; visible: r.on; code: ""; size: 11; color: theme.c.accTx }
        }
        ColumnLayout {
            spacing: 2
            Layout.fillWidth: true
            Text { text: r.resolver.name || ""; color: theme.c.tx; font.pixelSize: 13; font.weight: Font.DemiBold
                   Layout.fillWidth: true; wrapMode: Text.Wrap; maximumLineCount: 2; elide: Text.ElideRight }
            Text {
                Layout.fillWidth: true; wrapMode: Text.Wrap
                color: theme.c.tx3; font.pixelSize: 11
                text: (r.resolver.protocols || []).map(function (p) { return ({udp: "UDP", tcp: "TCP", dot: "DoT", doh: "DoH", doh3: "DoH3", doq: "DoQ"})[p] }).join("  ")
                      + (r.resolver.ipv6 ? "   IPv6" : "")
            }
        }
        Tag { visible: (r.resolver.filtering || "none") !== "none"; tone: "warn"; Layout.rightMargin: 6
              text: ({security: "Blocks malware", family: "Family filter", ads: "Blocks ads"})[r.resolver.filtering] || "" }
        Tag { visible: r.resolver.kind === "network"; tone: "cy"; text: "Baseline"; Layout.rightMargin: 6 }
    }
}
