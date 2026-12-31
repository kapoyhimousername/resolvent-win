// A segmented switch: one choice out of a few, shown side by side on a recessed track (wraps on a narrow
// window). A lit thumb sits behind the current choice and slides to a new choice after a click or a key
// press. A resize or a wrap moves it at once, so it never lags the layout.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Item {
    id: seg
    property var items: []          // [{id, name, tip}]
    property string current: ""
    signal picked(string id)
    property bool intent: false
    readonly property real spacing: flow.spacing
    // As wide as its buttons, but never wider than the room it has (then the buttons wrap).
    readonly property real natural: {
        var w = 0
        for (var i = 0; i < flow.children.length; ++i)
            if (flow.children[i].implicitWidth > 0) w += flow.children[i].implicitWidth + flow.spacing
        return Math.max(0, w - flow.spacing) + 2 * pad
    }
    readonly property int pad: 3
    width: parent && parent.width > 0 ? Math.min(natural, parent.width) : natural
    implicitWidth: natural
    implicitHeight: flow.implicitHeight + 2 * pad
    height: implicitHeight
    // Inside a layout the layout sets the width: fill the row, but never wider than the buttons need.
    Layout.fillWidth: true
    Layout.maximumWidth: natural
    readonly property Item currentButton: {
        for (var i = 0; i < flow.children.length; ++i)
            if (flow.children[i].segId !== undefined && flow.children[i].segId === seg.current) return flow.children[i]
        return null
    }
    Timer { id: intentTimer; interval: 600; onTriggered: seg.intent = false }
    Rectangle {                     // the recessed track: a capsule (rounded ends), as are the thumb and the hover
        anchors.fill: parent
        radius: Math.min(height / 2, 20)
        color: theme.c.well
        border.width: 1; border.color: theme.c.stroke
    }
    // Liquid travel: the leading edge springs ahead and the trailing edge follows, so the thumb stretches
    // toward the new choice and then settles (on a new row of a wrapped strip it jumps).
    readonly property real tL: currentButton ? flow.x + currentButton.x : 0
    readonly property real tR: currentButton ? flow.x + currentButton.x + currentButton.width : 0
    property real eL: 0
    property real eR: 0
    property bool goingRight: false
    onTLChanged: { goingRight = tL > eL; eL = tL; eR = tR }
    onTRChanged: eR = tR
    Component.onCompleted: { eL = tL; eR = tR }
    Behavior on eL { enabled: seg.intent && motion.on; SpringAnimation { spring: seg.goingRight ? 3.4 : 10; damping: 0.45; epsilon: 0.25 } }
    Behavior on eR { enabled: seg.intent && motion.on; SpringAnimation { spring: seg.goingRight ? 10 : 3.4; damping: 0.45; epsilon: 0.25 } }
    Rectangle {                     // the thumb: lit glass behind the current choice
        id: thumb
        visible: !!seg.currentButton
        x: seg.eL
        y: seg.currentButton ? flow.y + seg.currentButton.y : 0
        width: Math.max(8, seg.eR - seg.eL)
        height: seg.currentButton ? seg.currentButton.height : 0
        radius: height / 2
        color: theme.dark ? Qt.alpha(theme.c.acc, 0.20) : theme.c.solid
        border.width: 1; border.color: Qt.alpha(theme.c.acc, theme.dark ? 0.55 : 0.45)

        Rectangle {                 // the top highlight on the thumb
            anchors { left: parent.left; right: parent.right; top: parent.top; margins: 1 }
            height: parent.height / 2; radius: height
            gradient: Gradient {
                GradientStop { position: 0; color: Qt.rgba(1, 1, 1, theme.dark ? 0.12 : 0.9) }
                GradientStop { position: 1; color: Qt.rgba(1, 1, 1, 0) }
            }
        }
    }
    Flow {
        id: flow
        x: seg.pad; y: seg.pad
        width: Math.max(0, seg.width - 2 * seg.pad)
        spacing: 2
        Repeater {
            model: seg.items
            delegate: AbstractButton {
                id: sb
                required property var modelData
                readonly property string segId: modelData.id
                readonly property bool on: seg.current === modelData.id
                TextMetrics { id: tm; text: sb.modelData.name; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold }
                implicitWidth: Math.ceil(tm.advanceWidth) + 28
                width: Math.min(implicitWidth, flow.width)      // a long name wraps when even one button has no room
                implicitHeight: Math.max(30, label.implicitHeight + 12)
                hoverEnabled: true
                focusPolicy: Qt.StrongFocus     // reachable with Tab, activated with Space
                Accessible.role: Accessible.RadioButton
                Accessible.name: modelData.name
                Accessible.checked: on
                ToolTip.visible: (modelData.tip || "") !== "" && hovered; ToolTip.delay: 500; ToolTip.text: modelData.tip || ""
                onClicked: { seg.intent = true; intentTimer.restart(); seg.picked(modelData.id) }
                background: Rectangle {
                    radius: height / 2
                    color: !sb.on && sb.hovered ? theme.c.track : "transparent"
                    FocusRing { control: sb; round: height / 2 }
                }
                contentItem: Text {
                    id: label
                    wrapMode: Text.Wrap
                    text: sb.modelData.name; color: sb.on ? theme.c.acc : theme.c.tx2
                    font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold
                    horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                }
            }
        }
    }
}
