// The PIN for the hidden section. Six drops fill as the digits come in. A wrong PIN shakes them.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "parts"

GlassDialog {
    id: ud
    property var app: null
    property string error: ""
    property bool busy: false
    // Presses on the version number can still go on when the dialog opens. They must not reach Cancel.
    property bool settled: false
    Timer { interval: 900; running: ud.opened; onTriggered: ud.settled = true }
    onClosed: settled = false
    function begin() { pin.text = ""; error = ""; busy = false; open(); pin.forceActiveFocus() }
    onOpened: pin.forceActiveFocus()
    function typeIn(digits) { pin.text = digits }    // for the window test
    function send() {
        if (busy || pin.text.length !== 6) return
        busy = true; error = ""
        app.call("router_unlock", {pin: pin.text}, function (ok, d) {
            ud.busy = false
            pin.text = ""
            if (ok) { ud.close(); ud.app.setRouter(d); if (d.set_up) ud.app.checkRouter() }
            else { ud.error = String(d).replace(/^\w+: /, ""); if (motion.on) shake.restart(); pin.forceActiveFocus() }
        })
    }
    contentItem: ColumnLayout {
        spacing: 16
        Rectangle {
            Layout.alignment: Qt.AlignHCenter
            Layout.preferredWidth: 56; Layout.preferredHeight: 56; radius: 28
            color: Qt.alpha(theme.c.acc, theme.dark ? 0.24 : 0.12)
            border.width: 1; border.color: Qt.alpha(theme.c.acc, 0.4)
            Glyph { anchors.centerIn: parent; code: "lock"; size: 24; color: theme.c.acc }
        }
        Text { text: "Enter the PIN"; color: theme.c.tx; font.family: theme.display; font.pixelSize: Math.round(22 * theme.text); font.weight: Font.Bold
               Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap }
        Item {
            Layout.alignment: Qt.AlignHCenter
            implicitWidth: cells.width; implicitHeight: cells.height
            Accessible.role: Accessible.Grouping; Accessible.name: "PIN with 6 digits"       // Qt gives a password field no name
            transform: Translate { id: off }
            SequentialAnimation {
                id: shake
                NumberAnimation { target: off; property: "x"; to: -10; duration: 50 }
                NumberAnimation { target: off; property: "x"; to: 9; duration: 80 }
                NumberAnimation { target: off; property: "x"; to: -6; duration: 80 }
                NumberAnimation { target: off; property: "x"; to: 0; duration: 120; easing.type: Easing.OutBack }
            }
            // The digits go into this field. The drops above it only show how many there are. It is see-through instead of
            // having no opacity, because a screen reader does not find an item without opacity.
            TextInput {
                id: pin
                anchors.fill: parent
                color: "transparent"; selectionColor: "transparent"; selectedTextColor: "transparent"
                cursorDelegate: Item {}
                maximumLength: 6
                echoMode: TextInput.Password
                inputMethodHints: Qt.ImhDigitsOnly | Qt.ImhSensitiveData
                validator: RegularExpressionValidator { regularExpression: /[0-9]*/ }
                enabled: !ud.busy
                Accessible.name: "PIN with 6 digits"
                Accessible.passwordEdit: true
                onTextChanged: if (text.length === 6) ud.send()
            }
            Row {
                id: cells
                spacing: 10
                Repeater {
                    model: 6
                    delegate: Rectangle {
                        id: cell
                        required property int index
                        readonly property bool full: ud.busy || pin.text.length > index
                        width: 38; height: 48; radius: 14
                        color: theme.c.well
                        border.width: pin.activeFocus && pin.text.length === index ? 2 : 1
                        border.color: ud.error !== "" ? theme.c.redLine : pin.activeFocus && pin.text.length === index ? theme.c.acc : theme.c.stroke2
                        Rectangle {
                            anchors.centerIn: parent
                            width: 14; height: 14; radius: 7; color: theme.c.acc
                            scale: cell.full ? 1 : 0
                            opacity: ud.busy ? 0.5 : 1
                            Behavior on scale { enabled: motion.on; SpringAnimation { spring: 6; damping: 0.32; epsilon: 0.01 } }
                        }
                    }
                }
            }
            TapHandler { onTapped: pin.forceActiveFocus() }
        }
        Text { visible: text !== ""; text: ud.busy ? "Checking…" : ud.error; color: ud.error !== "" ? theme.c.red : theme.c.tx2
               font.pixelSize: Math.round(13 * theme.text); Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap }
        Btn { text: "Cancel"; Layout.alignment: Qt.AlignHCenter; onClicked: { if (ud.settled) ud.close(); else pin.forceActiveFocus() } }
    }
}
