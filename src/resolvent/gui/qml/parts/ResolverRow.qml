// One resolver in the list: check box, name, operator, its protocols, and whether it filters.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

AbstractButton {
    id: r
    property var resolver: ({})
    property bool on: false
    readonly property string filterTag: ({security: "Blocks malware", family: "Family filter", ads: "Blocks ads"})[resolver.filtering] || ""
    signal flip()
    onClicked: flip()
    implicitHeight: Math.max(46, contentItem.implicitHeight + 12)
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus     // reachable with Tab, activated with Space
    Accessible.role: Accessible.CheckBox
    Accessible.name: resolver.name || ""
    Accessible.checked: on
    ToolTip.visible: hovered; ToolTip.delay: 600
    ToolTip.text: (resolver.name || "") + ((resolver.notes || "") !== "" ? "\n" + resolver.notes : "")
    background: Rectangle {
        radius: 10
        color: r.down ? theme.c.track : r.hovered ? theme.c.well : "transparent"
        Behavior on color { enabled: motion.on; ColorAnimation { duration: motion.fast } }
        FocusRing { control: r; round: 10 }
    }
    contentItem: RowLayout {
        spacing: 10
        Rectangle {
            Layout.leftMargin: 6
            Layout.preferredWidth: 18; Layout.preferredHeight: 18; radius: 5
            color: r.on ? theme.c.acc : "transparent"
            border.color: r.on ? theme.c.acc : theme.c.tx3
            Behavior on color { enabled: motion.on; ColorAnimation { duration: motion.fast } }
            Glyph { anchors.centerIn: parent; visible: r.on; code: "check"; size: 11; color: theme.c.accTx }
        }
        ColumnLayout {
            spacing: 2
            Layout.fillWidth: true
            Layout.rightMargin: 8
            Text { text: r.resolver.name || ""; color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold
                   Layout.fillWidth: true; wrapMode: Text.Wrap; maximumLineCount: 4; elide: Text.ElideRight }
            Text {
                Layout.fillWidth: true; wrapMode: Text.Wrap
                color: theme.c.tx3; font.pixelSize: Math.round(12 * theme.text)
                textFormat: Text.StyledText
                text: (r.resolver.protocols || []).map(function (p) { return ({udp: "UDP", tcp: "TCP", dot: "DoT", doh: "DoH", doh3: "DoH3", doq: "DoQ"})[p] }).join("  ")
                      + (r.resolver.ipv6 && r.resolver.kind !== "network" ? "&nbsp;&nbsp; IPv6" : "")
                      + (r.filterTag !== "" ? "&nbsp;&nbsp; <font color='" + theme.c.amb + "'>" + r.filterTag + "</font>" : "")
                      + (r.resolver.kind === "network" ? "&nbsp;&nbsp; <font color='" + theme.c.cy + "'>Comparison point</font>" : "")
            }
        }
    }
}
