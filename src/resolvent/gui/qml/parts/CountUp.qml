// A number that counts to its value: from zero when revealKey changes (a new test opened), and rolling from
// the last value on other changes (live updates). It takes the final value's room from the start, so
// nothing beside it moves while it counts, and its digits all have one width. Without full motion the value
// shows at once.
import QtQuick

Item {
    id: cu
    property real value: 0
    property var format: function (v) { return Math.round(v).toString() }
    property var revealKey: undefined
    property int rollMs: motion.reveal
    property alias font: label.font
    property alias color: label.color
    property int align: Text.AlignLeft
    property real shown: value
    property bool _jump: false
    implicitWidth: Math.ceil(finalSize.advanceWidth) + 2
    implicitHeight: label.implicitHeight
    Accessible.role: Accessible.StaticText
    Accessible.name: format(value)
    TextMetrics { id: finalSize; font: label.font; text: cu.format(cu.value) }
    Text {
        id: label
        anchors.left: cu.align === Text.AlignLeft ? parent.left : undefined
        anchors.right: cu.align === Text.AlignRight ? parent.right : undefined
        anchors.horizontalCenter: cu.align === Text.AlignHCenter ? parent.horizontalCenter : undefined
        anchors.verticalCenter: parent.verticalCenter
        text: cu.format(cu.shown)
        font.features: { "tnum": 1 }
        color: theme.c.tx
        Accessible.ignored: true
    }
    Behavior on shown {
        enabled: motion.on && !cu._jump
        NumberAnimation { duration: cu.rollMs; easing.type: Easing.OutExpo }
    }
    onRevealKeyChanged: {
        if (!motion.on) return
        _jump = true; shown = 0; _jump = false
        shown = Qt.binding(function () { return cu.value })
    }
}
