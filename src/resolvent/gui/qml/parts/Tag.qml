// A small label chip. tone: acc, cy, ok, warn, bad, mute. Never wider than the row it sits in: a long
// label (an internet provider's full name, say) ends in an ellipsis and shows in full on hover.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

Rectangle {
    id: tag
    property string text: ""
    property string glyph: ""
    property string tone: "mute"
    property string tip: ""
    readonly property var fg: ({acc: theme.c.acc, cy: theme.c.cy, ok: theme.c.grn, warn: theme.c.amb, bad: theme.c.red, mute: theme.c.tx2})[tone]
    readonly property var bg: ({acc: theme.c.accBg, cy: theme.c.cyBg, ok: theme.c.grnBg, warn: theme.c.ambBg, bad: theme.c.redBg, mute: theme.c.track})[tone]
    readonly property real glyphRoom: glyph !== "" ? 12 + 6 : 0
    TextMetrics { id: natural; text: tag.text; font.pixelSize: Math.round(12 * theme.text); font.weight: Font.DemiBold }
    radius: 4
    color: bg
    implicitHeight: Math.max(24, Math.ceil(natural.height) + 10)
    implicitWidth: Math.ceil(natural.advanceWidth) + 16 + glyphRoom
    width: parent && parent.width > 0 ? Math.min(implicitWidth, parent.width) : implicitWidth
    Layout.maximumWidth: tag.Window.window ? Math.max(48, tag.Window.window.width - 160) : implicitWidth
    HoverHandler { id: hover }
    ToolTip.visible: hover.hovered && (label.truncated || tip !== "")
    ToolTip.text: tip !== "" ? (label.truncated ? tag.text + "\n" : "") + tip : tag.text
    ToolTip.delay: 400
    RowLayout {
        id: row
        anchors.centerIn: parent
        width: Math.min(implicitWidth, tag.width - 16)
        spacing: 6
        Glyph { visible: tag.glyph !== ""; code: tag.glyph; size: 12; color: tag.fg }
        Text { id: label; text: tag.text; color: tag.fg; font.pixelSize: Math.round(12 * theme.text); font.weight: Font.DemiBold
               elide: Text.ElideRight; Layout.fillWidth: true; Layout.maximumWidth: Math.max(0, tag.width - 16 - tag.glyphRoom) }
    }
}
