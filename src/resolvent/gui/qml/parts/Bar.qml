// The scroll bar: thin at rest, wider under the pointer.
import QtQuick
import QtQuick.Controls

ScrollBar {
    id: b
    policy: ScrollBar.AsNeeded
    minimumSize: 0.06
    padding: 2
    visible: size < 0.999
    contentItem: Rectangle {
        implicitWidth: b.hovered || b.pressed ? 8 : 5; implicitHeight: b.hovered || b.pressed ? 8 : 5
        radius: Math.min(width, height) / 2
        color: theme.c.tx3
        opacity: b.pressed ? 0.8 : b.hovered ? 0.6 : b.active ? 0.45 : 0.2
        Behavior on opacity { NumberAnimation { duration: motion.normal } }
        Behavior on implicitWidth { NumberAnimation { duration: motion.fast } }
    }
}
