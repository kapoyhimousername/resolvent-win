// A tooltip for an item that is not a control.
import QtQuick
import QtQuick.Controls

Item {
    property bool shown: false
    property string text: ""
    ToolTip.visible: shown && text !== ""
    ToolTip.text: text
    ToolTip.delay: 400
}
