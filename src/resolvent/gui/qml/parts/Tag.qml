// A small label chip. tone: acc, cy, ok, warn, bad, mute.
import QtQuick
import QtQuick.Layouts

Rectangle {
    id: tag
    property string text: ""
    property string glyph: ""
    property string tone: "mute"
    readonly property var fg: ({acc: theme.c.acc, cy: theme.c.cy, ok: theme.c.grn, warn: theme.c.amb, bad: theme.c.red, mute: theme.c.tx2})[tone]
    readonly property var bg: ({acc: theme.c.accBg, cy: theme.c.cyBg, ok: theme.c.grnBg, warn: theme.c.ambBg, bad: theme.c.redBg, mute: theme.c.track})[tone]
    radius: 4
    color: bg
    implicitHeight: Math.max(24, row.implicitHeight + 8)
    implicitWidth: row.implicitWidth + 16
    RowLayout {
        id: row
        anchors.centerIn: parent
        spacing: 6
        Glyph { visible: tag.glyph !== ""; code: tag.glyph; size: 12; color: tag.fg }
        Text { text: tag.text; color: tag.fg; font.pixelSize: Math.round(12 * theme.text); font.weight: Font.DemiBold }
    }
}
