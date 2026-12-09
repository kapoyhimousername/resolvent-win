// One icon from Segoe Fluent Icons, the icon font of Windows 11. Every icon takes a square of its size,
// whatever the font reports, so rows of icons and text line up the same way.
import QtQuick

Item {
    property string code: ""
    property int size: 16
    property alias color: t.color
    implicitWidth: size; implicitHeight: size
    Accessible.ignored: true
    Text {
        id: t
        anchors.centerIn: parent
        text: parent.code
        font.family: "Segoe Fluent Icons"
        font.pixelSize: parent.size
        color: theme.c.tx
    }
}
