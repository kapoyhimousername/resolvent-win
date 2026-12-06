// Text that wraps to up to four lines when there is no room on one (lines: 1 keeps it to one line), then ends
// in an ellipsis and shows the whole text in a tooltip on hover. Used for names and addresses in lists.
import QtQuick
import QtQuick.Controls

Text {
    id: t
    property int lines: 4
    wrapMode: lines > 1 ? Text.Wrap : Text.NoWrap
    maximumLineCount: lines
    elide: Text.ElideRight
    HoverHandler { id: hover }
    ToolTip.visible: hover.hovered && t.truncated
    ToolTip.delay: 400
    ToolTip.text: t.text
}
