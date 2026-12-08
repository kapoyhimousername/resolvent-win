// A box for several lines of text (server addresses, names), with a border that turns red when a line has
// an error. One entry per line, so lines never wrap: the box scrolls sideways instead.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ScrollView {
    id: box
    property alias text: area.text
    property alias placeholder: area.placeholderText
    property string label: ""
    property bool bad: false
    property int rows: 6
    signal edited()
    Layout.fillWidth: true
    Layout.preferredHeight: Math.ceil(rows * 19 * theme.text) + 18
    clip: true
    TextArea {
        id: area
        font.family: "Consolas"
        font.pixelSize: Math.round(13 * theme.text)
        color: theme.c.tx
        placeholderTextColor: theme.c.tx3
        selectByMouse: true
        wrapMode: TextEdit.NoWrap
        Accessible.name: box.label
        onTextChanged: box.edited()
        background: Rectangle {
            radius: 4; color: theme.c.card2
            border.color: box.bad ? theme.c.red : area.activeFocus ? theme.c.acc : theme.c.stroke2
            border.width: box.bad || area.activeFocus ? 2 : 1
        }
    }
}
