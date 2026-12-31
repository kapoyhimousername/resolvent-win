// The way a DNS query leaves this PC: the PC and its connection, the router, the internet provider, and
// the DNS servers the network hands out. Side by side when there is room, stacked on narrow windows.
// When a network is detected (a new revealKey), a packet runs once along each connector in turn, like a
// lookup leaving the PC, and an echo marks its arrival at the DNS servers.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

GridLayout {
    id: path
    property var nodes: []           // [{glyph, title, sub, tip}]
    property var revealKey: undefined
    signal sendPacket()
    signal arrived()
    onRevealKeyChanged: if (motion.on && revealKey !== undefined) sendTimer.restart()
    Timer { id: sendTimer; interval: 250; onTriggered: path.sendPacket() }
    // Side by side only when each box has room for a provider's full name on a few lines.
    readonly property bool narrow: width < (nodes.length * 150 + (nodes.length - 1) * 28) * theme.text
    Layout.fillWidth: true
    columns: narrow ? 1 : Math.max(1, nodes.length * 2 - 1)
    columnSpacing: 0; rowSpacing: 0
    Repeater {
        model: Math.max(0, path.nodes.length * 2 - 1)
        delegate: Item {
            id: cell
            required property int index
            readonly property bool isNode: index % 2 === 0
            readonly property var node: isNode ? path.nodes[index / 2] : null
            Layout.fillWidth: isNode
            Layout.preferredWidth: isNode ? 1 : (path.narrow ? -1 : 28)
            Layout.preferredHeight: isNode ? box.implicitHeight : (path.narrow ? 20 : box.implicitHeight)
            implicitHeight: isNode ? box.implicitHeight : 20
            Layout.alignment: Qt.AlignTop
            // the connector: a line with an arrow head, across or down
            Rectangle {
                visible: !cell.isNode
                color: theme.c.stroke2
                x: path.narrow ? 24 : 0
                y: path.narrow ? 0 : parent.height / 2 - 1
                width: path.narrow ? 2 : parent.width - 6
                height: path.narrow ? parent.height - 6 : 2
            }
            Rectangle {                 // the packet that runs along this connector once
                id: packet
                visible: !cell.isNode && opacity > 0
                width: 6; height: 6; radius: 3; color: theme.c.cy
                opacity: 0
                x: path.narrow ? 22 : t * Math.max(0, cell.width - 12)
                y: path.narrow ? t * Math.max(0, cell.height - 12) : cell.height / 2 - 3
                property real t: 0
                Connections { target: path; function onSendPacket() { if (!cell.isNode) run.restart() } }
                SequentialAnimation {
                    id: run
                    PauseAnimation { duration: Math.max(0, (cell.index - 1) / 2 * 260) }
                    PropertyAction { target: packet; property: "opacity"; value: 1 }
                    NumberAnimation { target: packet; property: "t"; from: 0; to: 1; duration: 320; easing.type: Easing.InOutSine }
                    NumberAnimation { target: packet; property: "opacity"; to: 0; duration: 120 }
                    ScriptAction { script: if (cell.index === path.nodes.length * 2 - 3) path.arrived() }
                }
            }
            Glyph {
                visible: !cell.isNode
                code: path.narrow ? "down" : "right"     // ChevronDown, ChevronRight
                size: 10; color: theme.c.tx3
                x: path.narrow ? 25 - size / 2 : parent.width - size
                y: path.narrow ? parent.height - size : parent.height / 2 - size / 2
            }
            Rectangle {
                id: box
                visible: cell.isNode
                width: parent.width
                implicitHeight: row.implicitHeight + 16
                radius: 10
                color: hover.hovered ? theme.c.well : "transparent"     // no box: the card around it is one already
                Behavior on color { enabled: motion.on; ColorAnimation { duration: motion.fast } }
                HoverHandler { id: hover }
                ToolTip.visible: hover.hovered && !!cell.node && (cell.node.tip || "") !== ""
                ToolTip.text: cell.node ? (cell.node.tip || "") : ""
                ToolTip.delay: 400
                RowLayout {
                    id: row
                    anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 8 }
                    spacing: 8
                    Rectangle {                 // the icon tile, lit from the top
                        Layout.preferredWidth: 36; Layout.preferredHeight: 36; radius: 11
                        Layout.alignment: Qt.AlignTop
                        gradient: Gradient {
                            GradientStop { position: 0; color: Qt.alpha(theme.c.acc, theme.dark ? 0.30 : 0.18) }
                            GradientStop { position: 1; color: Qt.alpha(theme.c.cy, theme.dark ? 0.14 : 0.10) }
                        }
                        border.width: 1; border.color: Qt.alpha(theme.c.acc, 0.35)
                        Glyph { anchors.centerIn: parent; code: cell.node ? cell.node.glyph : ""; size: 18; color: theme.c.acc }
                        DecoEcho {
                            id: nodeEcho
                            x: 16; y: 16; tint: theme.c.cy; reach: 30
                            Connections { target: path; function onArrived() { if (cell.index === path.nodes.length * 2 - 2) nodeEcho.play() } }
                        }
                    }
                    ColumnLayout {
                        spacing: 0
                        Layout.fillWidth: true
                        Text { text: cell.node ? cell.node.title : ""; color: theme.c.tx; font.pixelSize: Math.round(12 * theme.text)
                               font.weight: Font.DemiBold; Layout.fillWidth: true; wrapMode: Text.Wrap }
                        Text { text: cell.node ? cell.node.sub : ""; color: theme.c.tx3; font.pixelSize: Math.round(11 * theme.text)
                               Layout.fillWidth: true; wrapMode: Text.WrapAtWordBoundaryOrAnywhere }
                    }
                }
            }
        }
    }
}
