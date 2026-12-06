// The keyboard focus ring: drawn around a control while it has focus from the keyboard (Tab), as
// Windows does, and never for mouse clicks.
import QtQuick

Rectangle {
    property Item control: parent
    property real round: 6
    anchors.fill: parent
    anchors.margins: -3
    radius: round + 3
    color: "transparent"
    border.color: theme.c.acc
    border.width: 2
    visible: !!control && control.visualFocus === true
}
