// The surface of a dialog or panel that floats over the window (level 4): solid, so its text never depends
// on what is behind it, with a deep soft shadow, a light top edge and a hairline rim.
import QtQuick
import QtQuick.Effects

Item {
    id: ov
    property real radius: 12
    RectangularShadow {
        anchors.fill: parent; visible: GraphicsInfo.api !== GraphicsInfo.Software
        radius: ov.radius; offset: Qt.vector2d(0, theme.surface.L4.y); blur: theme.surface.L4.blur; spread: theme.surface.L4.spread
        color: theme.surface.L4.shadow
    }
    Rectangle {
        anchors.fill: parent
        radius: ov.radius; color: theme.c.solid; border.width: 1; border.color: theme.surface.L4.edge
        Rectangle {
            anchors { left: parent.left; right: parent.right; top: parent.top; margins: 1 }
            height: 40; radius: ov.radius - 1
            gradient: Gradient {
                GradientStop { position: 0; color: Qt.rgba(1, 1, 1, theme.dark ? 0.07 : 0.8) }
                GradientStop { position: 1; color: Qt.rgba(1, 1, 1, 0) }
            }
        }
    }
}
