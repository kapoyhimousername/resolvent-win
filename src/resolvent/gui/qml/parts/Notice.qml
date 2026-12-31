// A short note on a card that needs attention, with an optional button.
import QtQuick
import QtQuick.Layouts

Rectangle {
    id: nt
    property string text: ""
    property string button: ""
    property string buttonTip: ""
    property string tone: "warn"            // warn, bad, info
    signal pressed()
    readonly property color ink: ({warn: theme.c.amb, bad: theme.c.red, info: theme.c.acc})[tone]
    Layout.fillWidth: true
    implicitHeight: col.implicitHeight + 24
    radius: 10
    color: ({warn: theme.c.ambBg, bad: theme.c.redBg, info: theme.c.accBg})[tone]
    RowLayout {
        id: col
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 12 }
        spacing: 10
        Glyph { code: nt.tone === "info" ? "info" : "warn"; size: 18; color: nt.ink; Layout.alignment: Qt.AlignTop }
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 8
            Para { text: nt.text; Layout.maximumWidth: 100000 }
            Btn { visible: nt.button !== ""; text: nt.button; tip: nt.buttonTip; onClicked: nt.pressed() }
        }
    }
}
