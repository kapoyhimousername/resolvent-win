// Body text that wraps to the width of its column.
import QtQuick
import QtQuick.Layouts

Text {
    property bool small: false
    Layout.fillWidth: true
    wrapMode: Text.Wrap
    color: small ? theme.c.tx2 : theme.c.tx
    font.pixelSize: small ? 12 : 13
    lineHeight: 1.35
    textFormat: Text.PlainText
}
