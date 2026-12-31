// A one-line field with its name above it.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: fl
    property string label: ""
    property alias text: tf.text
    property bool secret: false
    property bool mono: false
    signal accepted()
    Layout.fillWidth: true
    spacing: 4
    property bool named: true       // false: the text above it already says what it is
    Accessible.role: fl.secret ? Accessible.Grouping : Accessible.NoRole; Accessible.name: fl.label    // Qt gives a password field no name
    Text { visible: fl.named; text: fl.label; color: theme.c.tx3; font.pixelSize: Math.round(12 * theme.text); Layout.fillWidth: true; wrapMode: Text.Wrap }
    TextField {
        id: tf
        Layout.fillWidth: true
        implicitHeight: Math.max(34, Math.ceil(19 * theme.text) + 14)
        font.pixelSize: Math.round(13 * theme.text)
        font.family: fl.mono ? theme.mono : theme.sans
        color: theme.c.tx
        echoMode: fl.secret ? TextInput.Password : TextInput.Normal
        inputMethodHints: fl.secret ? Qt.ImhSensitiveData | Qt.ImhNoPredictiveText : Qt.ImhNone
        selectByMouse: true
        Accessible.name: fl.label
        Accessible.passwordEdit: fl.secret
        onAccepted: fl.accepted()
        background: Rectangle { radius: 10; color: theme.c.well; border.width: tf.activeFocus ? 2 : 1; border.color: tf.activeFocus ? theme.c.acc : theme.c.stroke2 }
    }
}
