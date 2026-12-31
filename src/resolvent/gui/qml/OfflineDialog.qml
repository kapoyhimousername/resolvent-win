// After 10 minutes without internet during a test: a red pane of glass over the blurred window. It only informs. The
// test waits by itself and goes on by itself, whether this dialog is open or closed. It leaves when the internet is back.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "parts"

GlassDialog {
    id: od
    property var app: null
    property var waiting: null              // {kind, s} from the running test, or null
    property bool dismissed: false
    // A planned pause (the router's schedule, a service that restarted) is no reason for alarm.
    readonly property bool due: !!waiting && ["internet", "link", "router"].indexOf(waiting.kind) >= 0 && waiting.s >= 600
    onDueChanged: { if (due) { if (!dismissed) open() } else { close(); dismissed = false } }
    onClosed: if (due) dismissed = true
    modal: true
    tint: theme.dark ? "#4a1518" : "#ffe3e0"
    cover: 0.70
    function minutes(s) { var m = Math.floor(s / 60); return m < 60 ? m + " minutes" : Math.floor(m / 60) + (m < 120 ? " hour " : " hours ") + (m % 60 ? (m % 60) + " minutes" : "") }
    contentItem: Page {              // scrolls when large text has no room
        implicitHeight: body.implicitHeight
        ColumnLayout {
            id: body
            width: parent.width
            spacing: 14
            Item {
                visible: !od.parent || od.parent.height >= 390 * theme.text
                Layout.alignment: Qt.AlignHCenter
                Layout.preferredWidth: 72; Layout.preferredHeight: 72
                Rectangle { id: halo; anchors.centerIn: parent; width: 60; height: 60; radius: 30; color: Qt.alpha(theme.c.red, 0.18)
                            SequentialAnimation on scale { running: od.visible && motion.ambient; loops: Animation.Infinite
                                NumberAnimation { to: 1.18; duration: 1300; easing.type: Easing.InOutSine } NumberAnimation { to: 1; duration: 1300; easing.type: Easing.InOutSine } } }
                Glyph { anchors.centerIn: parent; code: "offline"; size: 28; color: theme.c.red }
            }
            Text { text: "No internet for " + (od.waiting ? od.minutes(od.waiting.s) : ""); color: theme.c.tx; font.family: theme.display
                   font.pixelSize: Math.round(21 * theme.text); font.weight: Font.Bold; Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap }
            Text { text: "The test is paused and goes on by itself when the connection is stable again. Lookups that were lost are asked again. After 4 hours the test ends and keeps what it has measured."
                   color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text); lineHeight: 1.35; Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap }
            Btn { text: "Close"; tip: "The test keeps waiting"; Layout.alignment: Qt.AlignHCenter; onClicked: od.close() }
        }
    }
}
