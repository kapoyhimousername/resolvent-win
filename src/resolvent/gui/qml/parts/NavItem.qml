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
        radius: 6
        color: !n.current && n.hovered ? theme.c.track : "transparent"
        Behavior on color { enabled: motion.on; ColorAnimation { duration: motion.fast } }
        FocusRing { control: n; round: 6 }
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
