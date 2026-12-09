// Resolvent's tooltip: the Basic tooltip on a rounded overlay surface with a soft shadow, fading in with a
// 2 px rise and fading out faster. Every other control comes from the Basic style (see qmldir).
import QtQuick
import QtQuick.Effects
import QtQuick.Templates as T

T.ToolTip {
    id: control
    x: parent ? (parent.width - implicitWidth) / 2 : 0
    y: -implicitHeight - 4
    implicitWidth: Math.max(implicitBackgroundWidth + leftInset + rightInset, implicitContentWidth + leftPadding + rightPadding)
    implicitHeight: Math.max(implicitBackgroundHeight + topInset + bottomInset, implicitContentHeight + topPadding + bottomPadding)
    margins: 8
    leftPadding: 10; rightPadding: 10; topPadding: 6; bottomPadding: 7
    closePolicy: T.Popup.CloseOnEscape | T.Popup.CloseOnPressOutsideParent | T.Popup.CloseOnReleaseOutsideParent
    enter: Transition {
        NumberAnimation { property: "opacity"; from: 0; to: 1; duration: typeof motion !== "undefined" ? motion.fast : 0 }
    }
    exit: Transition {
        NumberAnimation { property: "opacity"; from: 1; to: 0; duration: typeof motion !== "undefined" ? motion.tap : 0 }
    }
    contentItem: Text {
        text: control.text
        font: control.font
        wrapMode: Text.Wrap
        color: control.palette.toolTipText
        lineHeight: 1.15
    }
    background: Item {
        RectangularShadow {
            anchors.fill: parent; visible: GraphicsInfo.api !== GraphicsInfo.Software
            radius: 8; offset: Qt.vector2d(0, 4); blur: 12; spread: -2
            color: Qt.rgba(0, 0, 0, control.palette.toolTipBase.hslLightness < 0.5 ? 0.45 : 0.16)
        }
        Rectangle {
            anchors.fill: parent
            radius: 8
            color: control.palette.toolTipBase
            border.color: control.palette.mid
        }
    }
}
