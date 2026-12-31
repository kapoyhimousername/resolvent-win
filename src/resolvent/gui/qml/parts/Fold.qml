// One line of a settings list: an icon, a title, what is chosen now, and a chevron. A press opens the choices
// under the line. The lines of a card share its surface and have a hairline between them, so there is no box inside
// the box. The choices fade in and settle. Their height changes at once, so the page is laid out only once.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: fd
    default property alias content: body.data
    property string glyph: ""
    property string title: ""
    property string now: ""                 // what is chosen, in a few words
    property bool warn: false               // the choice needs attention
    property bool open: false
    property bool first: false
    property string helpTitle: ""
    property string helpBody: ""
    signal opened()
    objectName: "fold"
    Layout.fillWidth: true
    spacing: 0
    Rectangle { visible: !fd.first; Layout.fillWidth: true; Layout.preferredHeight: 1; color: theme.c.stroke }
    AbstractButton {
        id: head
        Layout.fillWidth: true
        implicitHeight: Math.max(48, line.implicitHeight + 16)
        hoverEnabled: true
        focusPolicy: Qt.StrongFocus
        Accessible.name: fd.title + (fd.now !== "" ? ", " + fd.now : "")
        Accessible.role: Accessible.Button
        Accessible.checkable: true; Accessible.checked: fd.open
        onClicked: { fd.open = !fd.open; if (fd.open) { fd.opened(); if (motion.on) enter.restart() } }
        background: Rectangle {
            radius: 10
            color: head.down ? theme.c.track : head.hovered ? theme.c.well : "transparent"
            Behavior on color { enabled: motion.on; ColorAnimation { duration: motion.fast } }
            FocusRing { control: head; round: 10 }
        }
        contentItem: Item {
            implicitHeight: line.implicitHeight
            RowLayout {
                id: line
                anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; leftMargin: 8; rightMargin: 8 }
                spacing: 12
                Glyph { code: fd.glyph; size: 18; color: fd.open ? theme.c.acc : theme.c.tx2 }
                // The value stands at the right when both fit on one line, and under the title otherwise.
                GridLayout {
                    id: words
                    Layout.fillWidth: true
                    columns: tt.implicitWidth + nw.implicitWidth + 24 <= line.width - 90 ? 2 : 1
                    columnSpacing: 16; rowSpacing: 1
                    Text { id: tt; text: fd.title; color: theme.c.tx; font.pixelSize: Math.round(14 * theme.text); font.weight: Font.DemiBold
                           Layout.fillWidth: words.columns === 1; wrapMode: Text.Wrap }
                    Text { id: nw; visible: fd.now !== ""; text: fd.now; color: fd.warn ? theme.c.amb : theme.c.tx3; font.pixelSize: Math.round(13 * theme.text)
                           Layout.fillWidth: true; wrapMode: Text.Wrap; horizontalAlignment: words.columns === 2 ? Text.AlignRight : Text.AlignLeft }
                }
                Help { visible: fd.helpBody !== ""; title: fd.helpTitle || fd.title; body: fd.helpBody }
                Glyph { code: "down"; size: 14; color: theme.c.tx3; rotation: fd.open ? 180 : 0
                        Behavior on rotation { enabled: motion.on; NumberAnimation { duration: motion.normal; easing.type: Easing.OutBack } } }
            }
        }
    }
    ColumnLayout {
        id: body
        visible: fd.open
        Layout.fillWidth: true
        Layout.leftMargin: 8; Layout.rightMargin: 8; Layout.topMargin: 6; Layout.bottomMargin: 16
        spacing: 12
        transform: Translate { id: slide }
        ParallelAnimation {
            id: enter
            NumberAnimation { target: body; property: "opacity"; from: 0; to: 1; duration: motion.normal; easing.type: Easing.OutCubic }
            NumberAnimation { target: slide; property: "y"; from: -motion.travel; to: 0; duration: motion.swap; easing.type: Easing.OutCubic }
        }
    }
}
