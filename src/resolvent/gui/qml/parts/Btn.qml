// A button. accent: the primary action (one per screen), a lit gradient with a bright top rim and a soft
// accent glow. Others are small panes of glass that lift on hover and sink when pressed. A press sends an
// echo out from where it landed (the radar motif), shrinks the button, and lets it spring back with a
// slight bounce on release. flash() confirms a finished action: the icon turns into a check mark that
// pops, and turns back after a moment (for "Copy"). None of the motion happens with reduced motion.
// Buttons start with a verb.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import QtQuick.Effects

AbstractButton {
    id: b
    property string glyph: ""
    property bool accent: false
    property bool big: false            // the main button of a page
    readonly property int ink: Math.round((big ? 15 : 13) * theme.text)
    property string tip: ""
    implicitHeight: Math.max(32, Math.ceil(Math.max(natural.height, label.contentHeight)) + (big ? 24 : 14))
    // The natural width comes from the label's own one-line width (a Text's implicitWidth does not depend
    // on the width it is given), not from the row, whose width depends on the button's. TextMetrics can
    // measure a fraction of a pixel less than the label, which would make the label wrap for no reason.
    TextMetrics { id: natural; text: b.text; font.pixelSize: b.ink; font.weight: Font.DemiBold }
    readonly property real glyphRoom: glyph !== "" ? icon_.implicitWidth + 8 : 0
    implicitWidth: Math.ceil(label.implicitWidth) + (big ? 40 : 26) + glyphRoom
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
    scale: b.down && motion.on ? 0.95 : 1
    Behavior on scale {
        enabled: motion.on
        SpringAnimation { spring: b.down ? 9 : 4.2; damping: b.down ? 0.8 : 0.22; epsilon: 0.002 }   // pressed in fast, released with a bounce
    }
    // ---- confirmation: the icon becomes a check mark for 1.4 s
    property bool done: false
    function flash() { done = true; doneTimer.restart(); if (motion.on) pop.restart() }
    Timer { id: doneTimer; interval: 1400; onTriggered: b.done = false }
    SequentialAnimation {
        id: pop
        NumberAnimation { target: icon_; property: "scale"; from: 0.4; to: 1.25; duration: motion.fast; easing.type: Easing.OutCubic }
        NumberAnimation { target: icon_; property: "scale"; to: 1; duration: motion.normal; easing.type: Easing.OutBack; easing.overshoot: 3 }
    }
    // ---- the echo: a ring that spreads from the press point and fades
    onPressed: if (motion.on) { echo.cx = b.pressX; echo.cy = b.pressY; echoAnim.restart() }
    background: Item {
        opacity: b.enabled ? 1 : 0.45
        readonly property real radius: Math.min(height / 2, b.big ? 22 : 16)   // a capsule, the shape that says "press me"
        GlassSurface {                 // the other buttons: a small pane of glass
            anchors.fill: parent
            visible: !b.accent
            level: 2; round: parent.radius; leaf: false
            hovered: b.hovered && b.enabled; pressed: b.down
            light: hov.point.position; lightOn: b.hovered
        }
        HoverHandler { id: hov }
        RectangularShadow {            // the primary button's soft accent glow
            anchors.fill: parent
            visible: b.accent && b.enabled && GraphicsInfo.api !== GraphicsInfo.Software
            radius: parent.radius; offset: Qt.vector2d(0, b.hovered ? 4 : 2); blur: b.hovered ? 14 : 8; spread: -2
            color: theme.c.glowAcc
        }
        Rectangle {                    // the primary button: a vertical gradient from the accent to a cyan shift
            anchors.fill: parent
            visible: b.accent
            radius: parent.radius
            gradient: Gradient {
                GradientStop { position: 0; color: b.down ? Qt.darker(theme.c.acc2, 1.12) : b.hovered ? Qt.lighter(theme.c.acc2, 1.06) : theme.c.acc2 }
                GradientStop { position: 1; color: b.down ? Qt.darker(theme.c.acc, 1.12) : b.hovered ? Qt.lighter(theme.c.acc, 1.06) : theme.c.acc }
            }
            border.width: 1
            border.color: Qt.alpha(theme.c.acc, 0.9)
            Rectangle {                // the bright top rim that gives the primary button its thickness
                anchors { left: parent.left; right: parent.right; top: parent.top; margins: 1 }
                height: Math.max(1, parent.height * 0.5)
                radius: parent.radius - 1
                gradient: Gradient {
                    GradientStop { position: 0; color: Qt.rgba(1, 1, 1, theme.dark ? 0.28 : 0.22) }
                    GradientStop { position: 0.12; color: Qt.rgba(1, 1, 1, theme.dark ? 0.08 : 0.06) }
                    GradientStop { position: 1; color: Qt.rgba(1, 1, 1, 0) }
                }
            }
        }
        Item {                         // the echo, clipped to the button
            anchors.fill: parent
            clip: true
            Rectangle {
                id: echo
                property real cx: 0
                property real cy: 0
                property real k: 0
                readonly property real reach: Math.hypot(Math.max(cx, b.width - cx), Math.max(cy, b.height - cy)) * 2
                width: reach * k; height: width; radius: width / 2
                x: cx - width / 2; y: cy - height / 2
                color: "transparent"
                border.width: 2
                border.color: b.accent ? Qt.rgba(1, 1, 1, 0.55) : Qt.alpha(theme.c.acc, 0.5)
                opacity: 0
                visible: k > 0
            }
            ParallelAnimation {
                id: echoAnim
                NumberAnimation { target: echo; property: "k"; from: 0.05; to: 1; duration: motion.reveal; easing.type: Easing.OutCubic }
                NumberAnimation { target: echo; property: "opacity"; from: 1; to: 0; duration: motion.reveal; easing.type: Easing.InQuad }
                onStopped: echo.k = 0
            }
        }
        FocusRing { control: b; round: Math.min(b.height / 2, b.big ? 22 : 16) }
    }
    contentItem: Item {
        // A plain Row, not a RowLayout: a label that wraps changes its own height, which a layout would
        // answer by laying the row out again (Qt warns "recursive rearrange").
        Row {
            id: row
            anchors.centerIn: parent
            spacing: 8
            opacity: b.enabled ? 1 : 0.5     // a button that cannot be used now looks it
            Glyph { id: icon_; visible: b.glyph !== ""; code: b.done ? "check" : b.glyph; size: b.big ? 17 : 14
                    color: b.done && !b.accent ? theme.c.grn : b.accent ? theme.c.accTx : theme.c.tx
                    anchors.verticalCenter: parent.verticalCenter }
            Text {
                id: label
                text: b.text; font.pixelSize: b.ink; font.weight: b.big ? Font.Bold : Font.DemiBold
                width: Math.min(implicitWidth, Math.max(0, b.width - 24 - b.glyphRoom))
                wrapMode: Text.Wrap; maximumLineCount: 2; elide: Text.ElideRight
                horizontalAlignment: Text.AlignHCenter
                anchors.verticalCenter: parent.verticalCenter
                color: b.accent ? theme.c.accTx : theme.c.tx
            }
        }
    }
}
