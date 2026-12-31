// The reminder: a small drop of glass with a smaller one under it, like a thought. It rises, floats for a moment and
// dissolves. It has no words and takes no clicks.
import QtQuick
import QtQuick.Effects

Item {
    id: bb
    property bool shown: false
    width: 26; height: 26
    opacity: shown ? 1 : 0
    visible: opacity > 0
    Accessible.ignored: true
    Behavior on opacity { NumberAnimation { duration: motion.on ? 700 : motion.fast; easing.type: Easing.InOutQuad } }
    property real lift: 0
    SequentialAnimation on lift {
        running: bb.visible && motion.on; loops: Animation.Infinite
        NumberAnimation { to: -3; duration: 1400; easing.type: Easing.InOutSine }
        NumberAnimation { to: 0; duration: 1400; easing.type: Easing.InOutSine }
    }
    scale: shown || !motion.on ? 1 : 0.5
    Behavior on scale { enabled: motion.on; NumberAnimation { duration: 700; easing.type: Easing.OutBack; easing.overshoot: 2 } }
    component Drop: Rectangle {
        radius: width / 2
        gradient: Gradient {
            GradientStop { position: 0; color: Qt.rgba(1, 1, 1, theme.dark ? 0.34 : 0.95) }
            GradientStop { position: 0.55; color: Qt.alpha(theme.c.cy, theme.dark ? 0.16 : 0.12) }
            GradientStop { position: 1; color: Qt.alpha(theme.c.acc, theme.dark ? 0.42 : 0.30) }
        }
        border.width: 1; border.color: Qt.alpha(theme.dark ? "#ffffff" : theme.c.acc, theme.dark ? 0.45 : 0.35)
    }
    RectangularShadow { anchors.fill: big; radius: big.radius; blur: 10; offset.y: 2; color: theme.c.glowAcc; visible: GraphicsInfo.api !== GraphicsInfo.Software }
    Drop {
        id: big
        width: 19; height: 19; x: 6; y: 1 + bb.lift
        Rectangle { width: 6; height: 4; radius: 2; x: 4; y: 3; rotation: -30; color: Qt.rgba(1, 1, 1, theme.dark ? 0.75 : 1) }     // the glint
    }
    Drop { width: 7; height: 7; x: 2; y: 18 + bb.lift * 0.5 }
}
