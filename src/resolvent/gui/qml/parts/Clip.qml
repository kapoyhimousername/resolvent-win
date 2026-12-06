// One line of text that ends in an ellipsis when there is no room, and shows the whole text in a tooltip
// on hover. Used for resolver names and addresses in narrow lists.
import QtQuick
import QtQuick.Controls

Text {
    id: t
    elide: Text.ElideRight
    HoverHandler { id: hover }
    ToolTip.visible: hover.hovered && t.truncated
    ToolTip.delay: 400
    ToolTip.text: t.text
}
