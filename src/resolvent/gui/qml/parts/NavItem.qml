// One entry in the sidebar. With compact set, only the icon shows and the name moves to a tooltip.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

AbstractButton {
    id: n
    property string glyph: ""
    property bool current: false
    property bool compact: false
    implicitHeight: Math.max(40, contentItem.implicitHeight + 16)
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus     // reachable with Tab, activated with Space
    Accessible.name: text
    ToolTip.visible: compact && hovered
    ToolTip.text: text
    background: Rectangle {             // the sidebar draws the selection pill; this is the hover only
        radius: height / 2
        color: !n.current && n.hovered ? theme.c.track : "transparent"
        Behavior on color { enabled: motion.on; ColorAnimation { duration: motion.fast } }
        FocusRing { control: n; round: n.height / 2 }
    }
    // the icon gives a small wiggle when the pointer arrives, and a hop when the page is chosen
    onHoveredChanged: if (hovered && motion.on && !wiggle.running) wiggle.restart()
    onClicked: if (motion.on) hop.restart()
    SequentialAnimation {
        id: wiggle
        NumberAnimation { target: ic; property: "rotation"; to: -12; duration: 70; easing.type: Easing.OutQuad }
        NumberAnimation { target: ic; property: "rotation"; to: 9; duration: 90; easing.type: Easing.InOutQuad }
        NumberAnimation { target: ic; property: "rotation"; to: -5; duration: 80; easing.type: Easing.InOutQuad }
        NumberAnimation { target: ic; property: "rotation"; to: 0; duration: 110; easing.type: Easing.OutQuad }
    }
    SequentialAnimation {
        id: hop
        NumberAnimation { target: ic; property: "scale"; to: 1.3; duration: motion.tap; easing.type: Easing.OutQuad }
        NumberAnimation { target: ic; property: "scale"; to: 1; duration: motion.slow; easing.type: Easing.OutBack; easing.overshoot: 3 }
    }
    contentItem: RowLayout {
        spacing: n.compact ? 0 : 12
        Item { Layout.preferredWidth: 4; Layout.fillWidth: n.compact }
        Glyph { id: ic; code: n.glyph; size: n.compact ? 20 : Math.round(16 * Math.min(1.5, theme.text)); color: n.current ? theme.c.acc : theme.c.tx2
                Layout.preferredWidth: size; Layout.preferredHeight: size }
        Item { visible: n.compact; Layout.preferredWidth: 4; Layout.fillWidth: true }
        Text { visible: !n.compact; text: n.text; color: theme.c.tx; font.pixelSize: Math.round(14 * theme.text)
               font.weight: n.current ? Font.DemiBold : Font.Normal; elide: Text.ElideRight; Layout.fillWidth: true }
    }
}
