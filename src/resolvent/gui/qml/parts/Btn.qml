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
    implicitHeight: Math.max(32, Math.ceil(Math.max(natural.height, label.contentHeight)) + 14)
    // The natural width comes from the label's own one-line width (a Text's implicitWidth does not depend
    // on the width it is given), not from the row, whose width depends on the button's. TextMetrics can
    // measure a fraction of a pixel less than the label, which would make the label wrap for no reason.
    TextMetrics { id: natural; text: b.text; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold }
    readonly property real glyphRoom: glyph !== "" ? icon_.implicitWidth + 8 : 0
    implicitWidth: Math.ceil(label.implicitWidth) + 26 + glyphRoom
    // In a wrapping row the button never gets wider than the row itself.
    // In a layout (a column of a card) the limit is the room a card has in the narrowest case: the window
    // minus the compact sidebar (64), the page margins (48) and the card's padding (40). It cannot use the
    // layout's own width, because the layout takes its width from the button (a loop that never shrinks).
    // When there is no room the text wraps to a second line, and past that ends in an ellipsis, with the
    // whole text in the tooltip.
    width: parent && parent.width > 0 ? Math.min(implicitWidth, parent.width) : implicitWidth
    Layout.maximumWidth: b.Window.window ? Math.max(96, b.Window.window.width - 160) : implicitWidth
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus
    ToolTip.visible: (tip !== "" || label.truncated) && hovered
    ToolTip.delay: 500
    ToolTip.text: tip !== "" ? (label.truncated ? text + "\n" : "") + tip : text
    Accessible.name: text
    background: Rectangle {
        radius: 4
        color: b.accent ? (b.down ? Qt.darker(theme.c.acc, 1.15) : b.hovered ? Qt.lighter(theme.c.acc, 1.08) : theme.c.acc)
                        : (b.down ? theme.c.track : b.hovered ? theme.c.card : theme.c.card2)
        border.color: b.accent ? "transparent" : theme.c.stroke2
        border.width: 1
        opacity: b.enabled ? 1 : 0.45
        FocusRing { control: b; round: 4 }
    }
    contentItem: Item {
        // A plain Row, not a RowLayout: a label that wraps changes its own height, which a layout would
        // answer by laying the row out again (Qt warns "recursive rearrange").
        Row {
            id: row
            anchors.centerIn: parent
            spacing: 8
            opacity: b.enabled ? 1 : 0.5     // a button that cannot be used now looks it
            Glyph { id: icon_; visible: b.glyph !== ""; code: b.glyph; size: 14; color: b.accent ? theme.c.accTx : theme.c.tx
                    anchors.verticalCenter: parent.verticalCenter }
            Text {
                id: label
                text: b.text; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold
                width: Math.min(implicitWidth, Math.max(0, b.width - 24 - b.glyphRoom))
                wrapMode: Text.Wrap; maximumLineCount: 2; elide: Text.ElideRight
                horizontalAlignment: Text.AlignHCenter
                anchors.verticalCenter: parent.verticalCenter
                color: b.accent ? theme.c.accTx : theme.c.tx
            }
        }
    }
}
