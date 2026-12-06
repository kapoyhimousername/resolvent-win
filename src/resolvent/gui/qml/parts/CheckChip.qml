// A choice chip: a title, an optional second line, and a check mark when chosen.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

AbstractButton {
    id: c
    property string title: ""
    property string sub: ""
    property string tip: ""
    property bool on: false
    signal flip()
    onClicked: flip()
    implicitWidth: Math.max(120, col.implicitWidth + 44)
    implicitHeight: sub !== "" ? 52 : 36
    hoverEnabled: true
    Accessible.role: Accessible.CheckBox
    Accessible.name: title
    Accessible.checked: on
    ToolTip.visible: tip !== "" && hovered; ToolTip.delay: 500; ToolTip.text: tip
    background: Rectangle {
        radius: 6
        color: c.on ? theme.c.accBg : (c.hovered ? theme.c.card : theme.c.card2)
        border.color: c.on ? theme.c.acc : theme.c.stroke
        opacity: c.enabled ? 1 : 0.5
    }
    contentItem: RowLayout {
        spacing: 10
        Rectangle {
            Layout.leftMargin: 4
            width: 16; height: 16; radius: 3
            color: c.on ? theme.c.acc : "transparent"
            border.color: c.on ? theme.c.acc : theme.c.stroke2
            Glyph { anchors.centerIn: parent; visible: c.on; code: ""; size: 11; color: theme.c.accTx }
        }
        ColumnLayout {
            id: col
            spacing: 0
            Layout.fillWidth: true
            Text { text: c.title; color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold }
            Text { visible: c.sub !== ""; text: c.sub; color: theme.c.tx3; font.pixelSize: Math.round(11 * theme.text) }
        }
    }
}
