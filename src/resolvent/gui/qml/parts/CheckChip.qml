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
    // The natural width comes from the text's own size (the wrapped column's width depends on the chip).
    TextMetrics { id: tm1; text: c.title; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold }
    TextMetrics { id: tm2; text: c.sub; font.pixelSize: Math.round(11 * theme.text) }
    implicitWidth: Math.max(120, Math.ceil(Math.max(tm1.advanceWidth, c.sub !== "" ? tm2.advanceWidth : 0)) + 46)
    // In a wrapping row a chip is never wider than the row; its text wraps instead.
    width: parent && parent.width > 0 ? Math.min(implicitWidth, parent.width) : implicitWidth
    implicitHeight: Math.max(sub !== "" ? 52 : 36, col.implicitHeight + 16)
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus     // reachable with Tab, activated with Space
    Accessible.role: Accessible.CheckBox
    Accessible.name: title
    Accessible.checked: on
    ToolTip.visible: tip !== "" && hovered; ToolTip.delay: 500; ToolTip.text: tip
    background: Rectangle {
        radius: 6
        color: c.on ? theme.c.accBg : (c.hovered ? theme.c.card : theme.c.card2)
        border.color: c.on ? theme.c.acc : theme.c.stroke
        opacity: c.enabled ? 1 : 0.5
        FocusRing { control: c; round: 6 }
    }
    contentItem: RowLayout {
        spacing: 10
        Rectangle {
            Layout.leftMargin: 4
            Layout.preferredWidth: 16; Layout.preferredHeight: 16; radius: 3
            color: c.on ? theme.c.acc : "transparent"
            border.color: c.on ? theme.c.acc : theme.c.stroke2
            Glyph { anchors.centerIn: parent; visible: c.on; code: "\uE73E"; size: 11; color: theme.c.accTx }
        }
        ColumnLayout {
            id: col
            spacing: 0
            Layout.fillWidth: true
            Text { text: c.title; color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold
                   Layout.fillWidth: true; wrapMode: Text.Wrap }
            Text { visible: c.sub !== ""; text: c.sub; color: theme.c.tx3; font.pixelSize: Math.round(11 * theme.text)
                   Layout.fillWidth: true; wrapMode: Text.Wrap }
        }
    }
}
