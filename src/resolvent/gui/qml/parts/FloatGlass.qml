// A pane of liquid glass that floats over the content: it shows what lies below it, blurred and bent at the edge.
// Only for what floats (the bar of the Test page, dialogs, the reminder bubble). Without a graphics card, with
// transparency off or with reduced motion it is a solid pane. `source` must not contain the pane itself.
import QtQuick
import QtQuick.Effects

Item {
    id: p
    property Item source: null
    property point origin: Qt.point(0, 0)   // the place of this pane inside `source`
    property real radius: 20
    property real cover: 0.72               // how much of the tint covers the picture
    property color tint: theme.dark ? "#16223b" : "#fbfcff"
    property real frost: 28
    readonly property bool real: !!source && theme.mica && motion.on && GraphicsInfo.api !== GraphicsInfo.Software && width > 2 && height > 2
    readonly property real pad: 24
    RectangularShadow { anchors.fill: parent; radius: p.radius; blur: 32; offset.y: 8; spread: -4
                        color: theme.dark ? "#80000000" : Qt.rgba(0.09, 0.16, 0.33, 0.22); visible: GraphicsInfo.api !== GraphicsInfo.Software }
    Rectangle { visible: !p.real; anchors.fill: parent; radius: p.radius; color: p.tint; border.width: 1; border.color: theme.c.stroke2 }
    Loader {
        active: p.real; anchors.fill: parent
        sourceComponent: Item {
            // half the resolution is enough for a picture that gets blurred, and costs a quarter
            ShaderEffectSource {
                id: shot
                x: -p.pad; y: -p.pad; width: p.width + 2 * p.pad; height: p.height + 2 * p.pad
                sourceItem: p.visible ? p.source : null; live: true; visible: false
                sourceRect: Qt.rect(p.origin.x - p.pad, p.origin.y - p.pad, width, height)
                textureSize: Qt.size(Math.ceil(width * 0.5 * Screen.devicePixelRatio), Math.ceil(height * 0.5 * Screen.devicePixelRatio))
            }
            MultiEffect { id: soft; anchors.fill: shot; source: shot; autoPaddingEnabled: false; blurEnabled: true; blur: 1
                          blurMax: Math.round(p.frost); visible: false; layer.enabled: true }
            ShaderEffect {
                anchors.fill: parent
                property var source: soft
                property size size: Qt.size(width, height)
                property color tint: Qt.rgba(p.tint.r, p.tint.g, p.tint.b, 1)
                property real cover: p.cover
                property real radius: Math.min(p.radius, width / 2, height / 2)
                property real pad: p.pad
                property real depth: Math.min(14, height / 3)
                property real dark: theme.dark ? 1 : 0
                fragmentShader: "../shaders/pane.frag.qsb"
            }
        }
    }
}
