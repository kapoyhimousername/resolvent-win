// A choice chip: a title, an optional second line, and a check mark when chosen. A small pane of glass that
// lifts under the pointer; when it is chosen its box fills and the check mark pops in with a bounce, and a
// press squeezes the chip a little before it springs back.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

AbstractButton {
    id: c
    property string title: ""
    property string sub: ""
    property string tip: ""
    property bool on: false
    signal flip()
    onClicked: flip()
    // The natural width comes from the text's own size (the wrapped column's width depends on the chip).
    TextMetrics { id: tm1; text: c.title; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold }
    TextMetrics { id: tm2; text: c.sub; font.pixelSize: Math.round(11 * theme.text) }
    implicitWidth: Math.max(120, Math.ceil(Math.max(tm1.advanceWidth, c.sub !== "" ? tm2.advanceWidth : 0)) + 50)
    // In a wrapping row a chip is never wider than the row; its text wraps instead.
    width: parent && parent.width > 0 ? Math.min(implicitWidth, parent.width) : implicitWidth
    implicitHeight: Math.max(sub !== "" ? 52 : 36, col.implicitHeight + 16)
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus     // reachable with Tab, activated with Space
    Accessible.role: Accessible.CheckBox
    Accessible.name: title
    Accessible.checked: on
    ToolTip.visible: tip !== "" && hovered; ToolTip.delay: 500; ToolTip.text: tip
    scale: c.down && motion.on ? 0.96 : 1
    Behavior on scale { enabled: motion.on; SpringAnimation { spring: c.down ? 9 : 4.2; damping: c.down ? 0.8 : 0.25; epsilon: 0.002 } }
    onOnChanged: if (on && motion.on) tick.restart()
    background: Item {
        opacity: c.enabled ? 1 : 0.5
        GlassSurface {
            anchors.fill: parent
            level: 2; round: 9; leaf: false
            hovered: c.hovered && c.enabled; pressed: c.down; selected: c.on
            light: chipHover.point.position; lightOn: c.hovered
        }
        HoverHandler { id: chipHover }
        FocusRing { control: c; round: 9 }
    }
    contentItem: RowLayout {
        spacing: 10
        Rectangle {
            Layout.leftMargin: 11
            Layout.preferredWidth: 16; Layout.preferredHeight: 16; radius: 3
            color: c.on ? theme.c.acc : "transparent"
            border.color: c.on ? theme.c.acc : theme.c.stroke2
            Behavior on color { enabled: motion.on; ColorAnimation { duration: motion.fast } }
            Glyph { id: mark; anchors.centerIn: parent; visible: c.on; code: "check"; size: 11; color: theme.c.accTx }
            SequentialAnimation {
                id: tick
                NumberAnimation { target: mark; property: "scale"; from: 0.2; to: 1.35; duration: motion.fast; easing.type: Easing.OutCubic }
                NumberAnimation { target: mark; property: "scale"; to: 1; duration: motion.normal; easing.type: Easing.OutBack; easing.overshoot: 2.5 }
            }
        }
        ColumnLayout {
            id: col
            spacing: 0
            Layout.fillWidth: true
            Layout.rightMargin: 10
            Text { text: c.title; color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold
                   Layout.fillWidth: true; wrapMode: Text.Wrap }
            Text { visible: c.sub !== ""; text: c.sub; color: theme.c.tx3; font.pixelSize: Math.round(11 * theme.text)
                   Layout.fillWidth: true; wrapMode: Text.Wrap }
        }
    }
}
