// A progress bar in the theme's colors, filled with a blue to cyan light. The fraction animates, not the
// width, so a window resize moves the bar at once. indeterminate: a band moves along while the length is
// unknown.
import QtQuick

Rectangle {
    id: m
    property real value: 0
    property bool indeterminate: false
    property color fill: theme.c.acc
    implicitHeight: 8
    radius: height / 2
    color: theme.c.track
    clip: true
    Accessible.role: Accessible.ProgressBar
    Rectangle {
        visible: !m.indeterminate
        property real frac: Math.min(1, Math.max(0, m.value))
        Behavior on frac { enabled: motion.on; NumberAnimation { duration: motion.normal; easing.type: Easing.BezierSpline; easing.bezierCurve: motion.decel } }
        height: parent.height; radius: parent.radius
        width: Math.max(frac > 0 ? height : 0, parent.width * frac)
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: m.fill }
            GradientStop { position: 1; color: Qt.lighter(m.fill, theme.dark ? 1.18 : 1.1) }
        }
    }
    Rectangle {
        id: band
        visible: m.indeterminate
        height: parent.height; radius: parent.radius; color: m.fill
        width: parent.width * 0.3
        NumberAnimation on x {
            running: m.indeterminate && m.visible && motion.ambient
            loops: Animation.Infinite; duration: 1400
            from: -band.width; to: m.width
        }
    }
}
