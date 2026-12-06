// A progress bar in the theme's colors. indeterminate: a band moves along while the length is unknown.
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
        height: parent.height; radius: parent.radius; color: m.fill
        width: Math.max(m.value > 0 ? height : 0, parent.width * Math.min(1, Math.max(0, m.value)))
        Behavior on width { NumberAnimation { duration: 250 } }
    }
    Rectangle {
        id: band
        visible: m.indeterminate
        height: parent.height; radius: parent.radius; color: m.fill
        width: parent.width * 0.3
        NumberAnimation on x {
            running: m.indeterminate && m.visible
            loops: Animation.Infinite; duration: 1400
            from: -band.width; to: m.width
        }
    }
}
