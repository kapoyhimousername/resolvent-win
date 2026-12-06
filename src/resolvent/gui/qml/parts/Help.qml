// The "?" button. Its teaching tip explains one card in a few complete sentences.
import QtQuick
import QtQuick.Controls
import QtQuick.Window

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
        radius: width / 2; color: h.hovered ? theme.c.accBg : "transparent"
        border.color: theme.c.stroke2; border.width: 1
        FocusRing { control: h; round: 12 }
    }
    contentItem: Text { text: "?"; color: theme.c.tx2; font.pixelSize: Math.round(12 * theme.text); font.weight: Font.Bold
                        horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
    onClicked: tipPop.open()
    Popup {
        id: tipPop
        y: h.height + 8
        x: Math.min(0, -width + h.width)
        width: Math.min(320, (h.Window.window ? h.Window.window.width : 360) - 16)
        margins: 8
        padding: 16
        background: Rectangle { color: theme.c.solid; radius: 8; border.color: theme.c.acc; border.width: 1 }
        contentItem: Column {
            spacing: 6
            Text { width: tipPop.availableWidth; text: h.title; color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold; wrapMode: Text.Wrap }
            Text { width: tipPop.availableWidth; text: h.body; color: theme.c.tx2; font.pixelSize: Math.round(13 * theme.text); lineHeight: 1.4; wrapMode: Text.Wrap }
        }
    }
}
