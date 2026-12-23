// Body text that wraps to the width of its column, and to about 80 characters at most. A text of several
// sentences gets one line per sentence (theme.lines), so it can be scanned.
import QtQuick
import QtQuick.Layouts

Item {
    id: para
    property string text: ""
    property bool small: false
    property alias color: body.color
    property alias font: body.font
    property alias horizontalAlignment: body.horizontalAlignment
    property alias lineHeight: body.lineHeight
    Layout.fillWidth: true
    Layout.maximumWidth: Math.round((small ? 12 : 13) * theme.text * 44)
    implicitWidth: body.implicitWidth
    implicitHeight: body.implicitHeight
    Text {
        id: body
        width: para.width
        text: theme.lines(para.text)
        wrapMode: Text.Wrap
        color: para.small ? theme.c.tx2 : theme.c.tx
        font.pixelSize: Math.round((para.small ? 12 : 13) * theme.text)
        lineHeight: 1.35
        textFormat: Text.PlainText
    }
}
