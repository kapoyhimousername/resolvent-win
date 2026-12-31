// A line for the next 24 hours: the planned test from now, and the times at which a test waits.
import QtQuick
import QtQuick.Layouts
import "../../parts"

Item {
    id: ds
    property var events: []         // [{label, kind, from, to}] in seconds since 1970
    property real length: 0         // seconds of the planned test
    property real now: Date.now() / 1000
    Timer { interval: 30000; running: ds.visible; repeat: true; onTriggered: ds.now = Date.now() / 1000 }
    readonly property real day: 86400
    readonly property var hit: events.filter(function (e) { return e.from < now + length && e.to > now })
    function pos(t) { return Math.max(0, Math.min(1, (t - now) / day)) * bar.width }
    function time(t) { return new Date(t * 1000).toLocaleTimeString(Qt.locale(), "HH:mm") }
    implicitHeight: col.implicitHeight
    ColumnLayout {
        id: col
        width: parent.width
        spacing: 4
        Item {
            id: bar
            Layout.fillWidth: true; Layout.preferredHeight: 26
            Rectangle { anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter } height: 10; radius: 5; color: theme.c.track }
            Rectangle {                     // the planned test
                visible: ds.length > 0
                anchors.verticalCenter: parent.verticalCenter
                height: 10; radius: 5; width: Math.max(8, ds.pos(ds.now + ds.length))
                gradient: Gradient { orientation: Gradient.Horizontal
                                     GradientStop { position: 0; color: theme.c.acc } GradientStop { position: 1; color: theme.c.cyVivid } }
                Behavior on width { enabled: motion.on; NumberAnimation { duration: motion.reveal; easing.type: Easing.OutCubic } }
            }
            Repeater {
                model: ds.events
                delegate: Rectangle {
                    required property var modelData
                    x: Math.min(ds.pos(modelData.from), bar.width - width); width: Math.max(6, ds.pos(modelData.to) - ds.pos(modelData.from))
                    anchors.verticalCenter: parent.verticalCenter
                    height: 22; radius: 3
                    color: modelData.kind === "speed" ? theme.c.amb : theme.c.red
                    HoverHandler { id: hv }
                    Tip { anchors.fill: parent; shown: hv.hovered; text: modelData.label + ", " + ds.time(modelData.from) + " to " + ds.time(modelData.to) }
                }
            }
        }
        Item {
            Layout.fillWidth: true; Layout.preferredHeight: Math.ceil(15 * theme.text)
            Repeater {
                model: bar.width > 420 * theme.text ? [0, 6, 12, 18, 24] : [0, 12, 24]
                delegate: Text {
                    required property int modelData
                    text: modelData === 0 ? "Now" : ds.time(ds.now + modelData * 3600)
                    color: theme.c.tx3; font.pixelSize: Math.round(12 * theme.text)
                    x: Math.max(0, Math.min(bar.width - width, bar.width * modelData / 24 - width / 2))
                }
            }
        }
        Text { Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: Math.round(12 * theme.text)
               color: ds.hit.length ? theme.c.amb : theme.c.tx3
               text: ds.hit.length ? "This test would wait at " + ds.hit.map(function (e) { return ds.time(e.from) + " (" + e.label.charAt(0).toLowerCase() + e.label.slice(1) + ")" }).join(", ") + " and then go on."
                     : ds.length > 0 ? "The planned test fits before the next pause." : "Amber marks a change of the speed limit, red a restart or a power cut." }
    }
}
