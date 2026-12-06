// A glass card: translucent fill, hairline border, 8 px corners. Children stack in a column.
import QtQuick
import QtQuick.Layouts

Rectangle {
    id: card
    default property alias content: body.data
    property int pad: 20
    property int gap: 12
    color: theme.c.card
    radius: 8
    border.color: theme.c.stroke
    border.width: 1
    implicitHeight: body.implicitHeight + 2 * pad
    ColumnLayout {
        id: body
        spacing: card.gap
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: card.pad }
    }
}
