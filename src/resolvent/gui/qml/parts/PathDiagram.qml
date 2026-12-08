// The way a DNS query leaves this PC: the PC and its connection, the router, the internet provider, and
// the DNS servers the network hands out. Side by side when there is room, stacked on narrow windows.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

GridLayout {
    id: path
    property var nodes: []           // [{glyph, title, sub, tip}]
    // Side by side only when each box has room for a provider's full name on a few lines.
    readonly property bool narrow: width < (nodes.length * 180 + (nodes.length - 1) * 28) * theme.text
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
            Glyph {
                visible: !cell.isNode
                code: path.narrow ? "\uE70D" : "\uE76C"     // ChevronDown, ChevronRight
                size: 10; color: theme.c.tx3
                x: path.narrow ? 25 - size / 2 : parent.width - size
                y: path.narrow ? parent.height - size : parent.height / 2 - size / 2
            }
            Rectangle {
                id: box
                visible: cell.isNode
                width: parent.width
                implicitHeight: row.implicitHeight + 16
                radius: 6
                color: theme.c.card2
                border.color: theme.c.stroke
                HoverHandler { id: hover }
                ToolTip.visible: hover.hovered && !!cell.node && (cell.node.tip || "") !== ""
                ToolTip.text: cell.node ? (cell.node.tip || "") : ""
                ToolTip.delay: 400
                RowLayout {
                    id: row
                    anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 8 }
                    spacing: 8
                    Rectangle {
                        Layout.preferredWidth: 32; Layout.preferredHeight: 32; radius: 6
                        Layout.alignment: Qt.AlignTop
                        color: theme.c.accBg
                        Glyph { anchors.centerIn: parent; code: cell.node ? cell.node.glyph : ""; size: 16; color: theme.c.acc }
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
