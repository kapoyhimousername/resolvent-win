// One resolver in the list: check box, name, operator, its protocols, and whether it filters.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

AbstractButton {
    id: r
    property var resolver: ({})
    property bool on: false
    // Tags sit on the right, as in the mockup, when the row has room, and under the name when it has not.
    property real room: width      // the width the row will get, set by the list (see TestPage)
    readonly property bool roomy: room >= 380 * theme.text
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
            Layout.rightMargin: r.roomy ? 0 : 8
            Text { text: r.resolver.name || ""; color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold
                   Layout.fillWidth: true; wrapMode: Text.Wrap; maximumLineCount: 4; elide: Text.ElideRight }
            Text {
                Layout.fillWidth: true; wrapMode: Text.Wrap
                color: theme.c.tx3; font.pixelSize: Math.round(11 * theme.text)
                text: (r.resolver.protocols || []).map(function (p) { return ({udp: "UDP", tcp: "TCP", dot: "DoT", doh: "DoH", doh3: "DoH3", doq: "DoQ"})[p] }).join("  ")
                      + (r.resolver.ipv6 ? "   IPv6" : "")
            }
            Flow {
                Layout.fillWidth: true
                spacing: 6
                visible: !r.roomy && (r.filterTag !== "" || r.resolver.kind === "network")
                Tag { visible: r.filterTag !== ""; tone: "warn"; text: r.filterTag }
                Tag { visible: r.resolver.kind === "network"; tone: "cy"; text: "Comparison point"; tip: "Every test compares the other servers with Automatic DNS" }
            }
        }
        Tag { visible: r.roomy && r.filterTag !== ""; tone: "warn"; text: r.filterTag; Layout.rightMargin: 6 }
        Tag { visible: r.roomy && r.resolver.kind === "network"; tone: "cy"; text: "Comparison point"; tip: "Every test compares the other servers with Automatic DNS"; Layout.rightMargin: 6 }
    }
}
