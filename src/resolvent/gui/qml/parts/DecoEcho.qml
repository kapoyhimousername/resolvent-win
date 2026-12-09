// An echo: two rings that spread once from a point and fade, marking an arrival (a test finished, the pick
// found, a save done). Decorative: invisible at rest, and the layout check skips Deco items. Nothing plays
// without full motion.
import QtQuick

Item {
    id: echo
    property color tint: theme.c.grn
    property real reach: 48
    signal played()
    function play() { if (motion.on) played() }
    width: 0; height: 0                  // a point: place it with x and y
    Accessible.ignored: true
    Repeater {
        model: 2
        delegate: Rectangle {
            id: ring
            required property int index
            property real r: 0
            x: -r; y: -r; width: 2 * r; height: 2 * r; radius: r
            color: "transparent"; border.width: 1.5; border.color: echo.tint
            opacity: 0
            visible: opacity > 0
            Connections { target: echo; function onPlayed() { run.restart() } }
            SequentialAnimation {
                id: run
                PauseAnimation { duration: ring.index * 180 }
                ParallelAnimation {
                    NumberAnimation { target: ring; property: "r"; from: 4; to: echo.reach; duration: 900; easing.type: Easing.OutCubic }
                    NumberAnimation { target: ring; property: "opacity"; from: 0.75; to: 0; duration: 900; easing.type: Easing.InQuad }
                }
            }
        }
    }
}
