// What each line of a TextBox means, or why it cannot be used: a mark, the line number, and one sentence.
// rows: [{number, text, ok, words, note}] (blank lines and comments are left out by the caller).
import QtQuick
import QtQuick.Layouts

ColumnLayout {
    id: lc
    property var rows: []
    spacing: 4
    Layout.fillWidth: true
    Repeater {
        model: lc.rows
        delegate: RowLayout {
            required property var modelData
            Layout.fillWidth: true
            spacing: 8
            Glyph { code: modelData.ok ? "\uE73E" : "\uE711"; size: 12; color: modelData.ok ? theme.c.grn : theme.c.red
                    Layout.alignment: Qt.AlignTop; Layout.topMargin: 3 }
            Text {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                textFormat: Text.PlainText
                color: modelData.ok ? theme.c.tx2 : theme.c.red
                font.pixelSize: Math.round(12 * theme.text)
                text: "Line " + modelData.number + (modelData.text ? " (" + modelData.text.trim() + ")" : "") + ": "
                      + modelData.words + (modelData.note ? " " + modelData.note : "")
            }
        }
    }
}
