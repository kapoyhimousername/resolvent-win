// A one-line box to find something in a list.
import QtQuick
import QtQuick.Controls

TextField {
    id: fb
    property string placeholder: ""
    signal edited(string text)
    implicitHeight: Math.max(32, Math.ceil(19 * theme.text) + 13)
    leftPadding: 34; rightPadding: 10
    font.pixelSize: Math.round(13 * theme.text)
    color: theme.c.tx
    placeholderText: placeholder
    placeholderTextColor: theme.c.tx3
    selectByMouse: true
    Accessible.name: placeholder
    onTextChanged: edited(text)
    background: Rectangle {
        radius: Math.min(height / 2, 16); color: theme.c.well
        border.width: fb.activeFocus ? 2 : 1; border.color: fb.activeFocus ? theme.c.acc : theme.c.stroke
        Glyph { code: "find"; size: 15; color: theme.c.tx3; anchors { left: parent.left; leftMargin: 12; verticalCenter: parent.verticalCenter } }
    }
}
