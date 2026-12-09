// A drop-down list in the window's style. The chevron is an icon from the icon font, so it stays sharp at
// every display scaling (the built-in one is a 40 px picture that blurs when enlarged).
import QtQuick
import QtQuick.Controls

ComboBox {
    id: cb
    font.pixelSize: Math.round(13 * theme.text)
    // a long server name wraps onto a second line instead of being shortened, so the box grows with it
    implicitHeight: Math.max(32, Math.ceil(19 * theme.text) + 14, contentItem.implicitHeight + 12)
    hoverEnabled: true
    property string tip: ""
    ToolTip.visible: tip !== "" && hovered && !popup.visible; ToolTip.delay: 500; ToolTip.text: tip
    indicator: Glyph {
        x: cb.width - width - 10; y: (cb.height - height) / 2
        code: "\uE70D"; size: 12; color: theme.c.tx2
    }
    contentItem: Text {
        leftPadding: 10; rightPadding: 30
        text: cb.displayText; font: cb.font; color: theme.c.tx
        verticalAlignment: Text.AlignVCenter; wrapMode: Text.Wrap; maximumLineCount: 3; elide: Text.ElideRight
    }
    background: Rectangle {
        radius: 4; color: cb.hovered ? theme.c.card : theme.c.card2
        border.color: cb.activeFocus ? theme.c.acc : theme.c.stroke2; border.width: cb.activeFocus ? 2 : 1
    }
    delegate: ItemDelegate {
        required property var modelData
        required property int index
        width: ListView.view ? ListView.view.width : implicitWidth
        highlighted: cb.highlightedIndex === index
        contentItem: Text { text: cb.textRole ? modelData[cb.textRole] : modelData; font: cb.font; color: theme.c.tx
                            wrapMode: Text.Wrap; verticalAlignment: Text.AlignVCenter }
        background: Rectangle { color: parent.highlighted ? theme.c.accBg : "transparent" }
    }
    popup.background: Rectangle { radius: 6; color: theme.c.solid; border.color: theme.c.stroke2 }
}
