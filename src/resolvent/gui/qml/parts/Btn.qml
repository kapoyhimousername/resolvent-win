// A button. accent: filled with the accent color (one per screen). Buttons start with a verb.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

AbstractButton {
    id: b
    property string glyph: ""
    property bool accent: false
    property string tip: ""
    implicitHeight: Math.max(32, Math.ceil(natural.height) + 14)
    // The natural width comes from the text's own size, not from the row inside, because the row's text
    // is limited by the button's width (using it here would make the width depend on itself).
    TextMetrics { id: natural; text: b.text; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold }
    readonly property real glyphRoom: glyph !== "" ? icon_.implicitWidth + 8 : 0
    implicitWidth: Math.ceil(Math.max(natural.advanceWidth, natural.boundingRect.width)) + 26 + glyphRoom
    // In a wrapping row the button never gets wider than the row itself.
    // In a layout (a column of a card) the limit is the room a card has in the narrowest case: the window
    // minus the compact sidebar (64), the page margins (48) and the card's padding (40). It cannot use the
    // layout's own width, because the layout takes its width from the button (a loop that never shrinks).
    // When there is no room the text ends in an ellipsis, with the whole text in the tooltip.
    width: parent && parent.width > 0 ? Math.min(implicitWidth, parent.width) : implicitWidth
    Layout.maximumWidth: b.Window.window ? Math.max(96, b.Window.window.width - 160) : implicitWidth
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus
    ToolTip.visible: (tip !== "" || label.truncated) && hovered
    ToolTip.delay: 500
    ToolTip.text: tip !== "" ? tip : text
    Accessible.name: text
    background: Rectangle {
        radius: 4
        color: b.accent ? (b.down ? Qt.darker(theme.c.acc, 1.15) : b.hovered ? Qt.lighter(theme.c.acc, 1.08) : theme.c.acc)
                        : (b.down ? theme.c.track : b.hovered ? theme.c.card : theme.c.card2)
        border.color: b.accent ? "transparent" : theme.c.stroke2
        border.width: 1
        opacity: b.enabled ? 1 : 0.45
        Rectangle {
            anchors.fill: parent; anchors.margins: -3; radius: 6; color: "transparent"
            border.color: theme.c.acc; border.width: 2; visible: b.visualFocus
        }
    }
    contentItem: Item {
        RowLayout {
            id: row
            anchors.centerIn: parent
            spacing: 8
            Glyph { id: icon_; visible: b.glyph !== ""; code: b.glyph; size: 14; color: b.accent ? theme.c.accTx : theme.c.tx }
            Text {
                id: label
                text: b.text; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold
                elide: Text.ElideRight
                Layout.maximumWidth: Math.max(0, b.width - 24 - b.glyphRoom)
                color: b.accent ? theme.c.accTx : theme.c.tx
            }
        }
    }
}
