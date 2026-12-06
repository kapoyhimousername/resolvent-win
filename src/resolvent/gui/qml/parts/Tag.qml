// A small label chip. tone: acc, cy, ok, warn, bad, mute. Never wider than the row it sits in: a long
// label (an internet provider's full name, say) wraps to a second line, and past that ends in an
// ellipsis and shows in full on hover.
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
    implicitHeight: Math.max(24, Math.ceil(Math.max(natural.height, label.contentHeight)) + 10)
    // From the label's own one-line width (TextMetrics can measure a fraction of a pixel less, which would
    // make the label wrap for no reason).
    implicitWidth: Math.ceil(label.implicitWidth) + 16 + glyphRoom
    width: parent && parent.width > 0 ? Math.min(implicitWidth, parent.width) : implicitWidth
    Layout.maximumWidth: tag.Window.window ? Math.max(48, tag.Window.window.width - 160) : implicitWidth
    HoverHandler { id: hover }
    ToolTip.visible: hover.hovered && (label.truncated || tip !== "")
    ToolTip.text: tip !== "" ? (label.truncated ? tag.text + "\n" : "") + tip : tag.text
    ToolTip.delay: 400
    // A plain Row, not a RowLayout: a label that wraps changes its own height, which a layout would answer
    // by laying the row out again (Qt warns "recursive rearrange").
    Row {
        id: row
        anchors.centerIn: parent
        spacing: 6
        Glyph { visible: tag.glyph !== ""; code: tag.glyph; size: 12; color: tag.fg; anchors.verticalCenter: parent.verticalCenter }
        Text { id: label; text: tag.text; color: tag.fg; font.pixelSize: Math.round(12 * theme.text); font.weight: Font.DemiBold
               width: Math.min(implicitWidth, Math.max(0, tag.width - 16 - tag.glyphRoom))
               wrapMode: Text.Wrap; maximumLineCount: 2; elide: Text.ElideRight
               anchors.verticalCenter: parent.verticalCenter }
    }
}
