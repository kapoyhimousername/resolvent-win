// A segmented switch: one choice out of a few, shown side by side (wraps on a narrow window).
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Flow {
    id: seg
    property var items: []          // [{id, name, tip}]
    property string current: ""
    signal picked(string id)
    spacing: 4
    // As wide as its buttons, but never wider than the room it has (then the buttons wrap).
    readonly property real natural: {
        var w = 0
        for (var i = 0; i < children.length; ++i)
            if (children[i].implicitWidth > 0) w += children[i].implicitWidth + spacing
        return Math.max(0, w - spacing)
    }
    width: parent && parent.width > 0 ? Math.min(natural, parent.width) : natural
    // Inside a layout the layout sets the width: fill the row, but never wider than the buttons need.
    Layout.fillWidth: true
    Layout.maximumWidth: natural
    Repeater {
        model: seg.items
        delegate: AbstractButton {
            id: sb
            required property var modelData
            readonly property bool on: seg.current === modelData.id
            TextMetrics { id: tm; text: sb.modelData.name; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold }
            implicitWidth: Math.ceil(tm.advanceWidth) + 28
            implicitHeight: Math.max(32, Math.ceil(tm.height) + 14)
            hoverEnabled: true
            focusPolicy: Qt.StrongFocus     // reachable with Tab, activated with Space
            Accessible.role: Accessible.RadioButton
            Accessible.name: modelData.name
            Accessible.checked: on
            ToolTip.visible: (modelData.tip || "") !== "" && hovered; ToolTip.delay: 500; ToolTip.text: modelData.tip || ""
            onClicked: seg.picked(modelData.id)
            background: Rectangle {
                radius: 6
                color: sb.on ? theme.c.accBg : (sb.hovered ? theme.c.track : "transparent")
                border.color: sb.on ? theme.c.acc : theme.c.stroke
                FocusRing { control: sb; round: 6 }
            }
            contentItem: Text {
                text: sb.modelData.name; color: sb.on ? theme.c.acc : theme.c.tx
                font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold
                horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
            }
        }
    }
}
