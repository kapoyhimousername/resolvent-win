// A dialog of liquid glass over the blurred window. `behind` is the item it lies over.
import QtQuick
import QtQuick.Controls

Popup {
    id: gd
    property Item behind: null
    property color tint: theme.dark ? "#16223b" : "#fbfcff"
    property real cover: 0.78
    parent: Overlay.overlay
    anchors.centerIn: parent
    modal: true
    padding: 28
    width: Math.min(420 * Math.min(1.4, theme.text), (parent ? parent.width : 420) - 24)
    height: Math.min(implicitHeight, (parent ? parent.height : 600) - 24)
    closePolicy: Popup.CloseOnEscape
    Overlay.modal: Rectangle { color: Qt.alpha(theme.c.scrim, 0.35) }
    background: FloatGlass { radius: 28; tint: gd.tint; cover: gd.cover; frost: 40; source: gd.visible ? gd.behind : null; origin: Qt.point(gd.x, gd.y) }
    enter: Transition {
        NumberAnimation { property: "opacity"; from: 0; to: 1; duration: motion.slow; easing.type: Easing.OutCubic }
        NumberAnimation { property: "scale"; from: motion.on ? 0.94 : 1; to: 1; duration: motion.swap; easing.type: Easing.OutBack; easing.overshoot: 1.2 }
    }
    exit: Transition { NumberAnimation { property: "opacity"; from: 1; to: 0; duration: motion.fast } }
}
