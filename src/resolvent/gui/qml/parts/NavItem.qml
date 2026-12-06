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
    background: Rectangle {
        radius: 4
        color: n.current ? theme.c.accBg : n.hovered ? theme.c.track : "transparent"
        Rectangle { visible: n.current; width: 3; height: 16; radius: 2; color: theme.c.acc
                    anchors.left: parent.left; anchors.verticalCenter: parent.verticalCenter }
        FocusRing { control: n; round: 4 }
    }
    contentItem: RowLayout {
        spacing: 12
        Item { Layout.preferredWidth: n.compact ? 0 : 4 }
        Glyph { code: n.glyph; size: 16; color: n.current ? theme.c.acc : theme.c.tx2
                Layout.alignment: n.compact ? Qt.AlignHCenter : Qt.AlignLeft; Layout.fillWidth: n.compact }
        Text { visible: !n.compact; text: n.text; color: theme.c.tx; font.pixelSize: Math.round(14 * theme.text)
               font.weight: n.current ? Font.DemiBold : Font.Normal; elide: Text.ElideRight; Layout.fillWidth: true }
    }
}
