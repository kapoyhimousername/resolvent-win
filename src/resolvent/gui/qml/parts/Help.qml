// The "?" button. Its teaching tip explains one card in a few complete sentences.
import QtQuick
import QtQuick.Controls
import QtQuick.Window
import QtQuick.Effects

AbstractButton {
    id: h
    property string title: ""
    property string body: ""
    implicitWidth: Math.max(24, Math.round(12 * theme.text) + 12); implicitHeight: implicitWidth
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus     // reachable with Tab, activated with Space
    Accessible.name: "Help: " + title
    ToolTip.visible: hovered && !tipPop.visible
    ToolTip.delay: 500
    ToolTip.text: "Help: " + title
    background: Rectangle {
        radius: width / 2; color: h.hovered || tipPop.visible ? theme.c.accBg : "transparent"
        border.color: h.hovered || tipPop.visible ? Qt.alpha(theme.c.acc, 0.6) : theme.c.stroke2; border.width: 1
        Behavior on color { enabled: motion.on; ColorAnimation { duration: motion.fast } }
        FocusRing { control: h; round: 12 }
    }
    contentItem: Text { text: "?"; color: h.hovered || tipPop.visible ? theme.c.acc : theme.c.tx2; font.pixelSize: Math.round(12 * theme.text); font.weight: Font.Bold
                        horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
    onClicked: tipPop.open()
    Popup {
        id: tipPop
        y: h.height + 8
        x: Math.min(0, -width + h.width)
        width: Math.min(Math.round(340 * Math.min(1.4, theme.text)), (h.Window.window ? h.Window.window.width : 360) - 16)
        margins: 8
        padding: 16
        transformOrigin: Item.TopRight
        // opens with a short fade and a scale from 96% toward the "?" button; closes with a fade
        enter: Transition {
            NumberAnimation { property: "opacity"; from: 0; to: 1; duration: motion.fast }
            NumberAnimation { property: "scale"; from: motion.on ? 0.96 : 1; to: 1; duration: motion.fast; easing.type: Easing.OutCubic }
        }
        exit: Transition { NumberAnimation { property: "opacity"; from: 1; to: 0; duration: motion.tap } }
        background: Item {
            RectangularShadow {
                anchors.fill: parent; visible: GraphicsInfo.api !== GraphicsInfo.Software
                radius: 12; offset: Qt.vector2d(0, 8); blur: 24; spread: -6; color: theme.surface.L4.shadow
            }
            Rectangle {
                anchors.fill: parent
                color: theme.c.solid; radius: 12; border.color: Qt.alpha(theme.c.acc, 0.55); border.width: 1
                Rectangle {        // the top light of an overlay
                    anchors { left: parent.left; right: parent.right; top: parent.top; margins: 1 }
                    height: 28; radius: 11
                    gradient: Gradient {
                        GradientStop { position: 0; color: Qt.rgba(1, 1, 1, theme.dark ? 0.06 : 0.7) }
                        GradientStop { position: 1; color: Qt.rgba(1, 1, 1, 0) }
                    }
                }
            }
        }
        contentItem: Column {
            spacing: 6
            Text { width: tipPop.availableWidth; text: h.title; color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold; wrapMode: Text.Wrap }
            // one sentence per line, with a little air between them
            Repeater {
                model: tipPop.visible ? theme.lines(h.body).split("\n").filter(function (t) { return t !== "" }) : []
                delegate: Text { required property string modelData
                                 width: tipPop.availableWidth; text: modelData; color: theme.c.tx2; font.pixelSize: Math.round(13 * theme.text)
                                 lineHeight: 1.35; wrapMode: Text.Wrap }
            }
        }
    }
}
