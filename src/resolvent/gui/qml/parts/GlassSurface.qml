// The glass of a card or a raised control, back to front: shadow (a sibling, never clipped), the fill, a
// radial wash under the feature card's motif, the light entering through the top edge, a rim that is lit on
// the top-left edge and shaded on the bottom-right one (this gives the panel its thickness), and a hairline
// edge. `raise` goes from -1 (pressed) through 0 to 1 (hover), so shadow, rim and lift always agree.
// Only standard Qt Quick items are used (no custom shaders). The software renderer draws no shadow, and
// with transparency effects off the fill is the level's solid color.
import QtQuick
import QtQuick.Effects
import QtQuick.Shapes
import QtQuick.Window

Item {
    id: gs
    property int level: 2
    property bool hovered: false
    property bool pressed: false
    property bool selected: false
    property color tint: "transparent"      // a status rim (for example green on a "Change" verdict)
    readonly property var s: theme.surface["L" + Math.max(2, Math.min(4, level))]
    readonly property bool rich: GraphicsInfo.api !== GraphicsInfo.Software
    readonly property real dpr: Window.window ? Window.window.devicePixelRatio : Screen.devicePixelRatio
    readonly property real px: 1 / Math.max(1, dpr)                    // one device pixel
    readonly property real r: s.radius
    property real raise: pressed ? -1 : hovered ? 1 : 0
    Behavior on raise {
        enabled: motion.on
        SpringAnimation { spring: 12.8; damping: 0.54; epsilon: 0.01 }   // "snappy"
    }
    readonly property real up: Math.max(0, raise)
    readonly property real down: Math.max(0, -raise)
    readonly property color rimLitC: selected ? theme.c.acc : tint.a > 0 ? tint : s.rimLit
    readonly property color edgeC: selected ? Qt.alpha(theme.c.acc, 0.6) : tint.a > 0 ? Qt.alpha(tint, 0.45) : s.edge

    RectangularShadow {                        // accent under-glow, feature cards only
        anchors.fill: parent
        visible: gs.rich && gs.level === 3 && !!gs.s.under
        radius: gs.r; offset: Qt.vector2d(0, 8); blur: 30; spread: -12
        color: gs.s.under || "transparent"
    }
    RectangularShadow {                        // the key shadow, offset down (light from above)
        anchors.fill: parent
        visible: gs.rich
        radius: gs.r
        offset: Qt.vector2d(0, gs.s.y * (1 + 0.5 * gs.up - 0.5 * gs.down))
        blur: gs.s.blur * (1 + 0.45 * gs.up - 0.3 * gs.down)
        spread: gs.selected ? 0 : gs.s.spread
        color: gs.selected ? theme.c.glowAcc : gs.s.shadow
    }
    Rectangle {                                // the face: fill and hairline edge
        id: face
        anchors.fill: parent
        radius: gs.r
        color: theme.mica ? gs.s.fill : gs.s.solid
        border.width: gs.px
        border.color: gs.edgeC
    }
    Rectangle {                                // pressed: a slightly darker face
        anchors.fill: parent
        radius: gs.r
        color: theme.dark ? Qt.rgba(0, 0, 0, 0.10) : Qt.rgba(0.06, 0.14, 0.28, 0.04)
        opacity: gs.down
        visible: opacity > 0
    }
    Rectangle {                                // selected: the accent tint
        anchors.fill: parent
        radius: gs.r
        color: theme.c.accBg
        visible: gs.selected
    }
    Rectangle {                                // light entering through the top edge, fading downward
        anchors { fill: parent; margins: gs.px }
        radius: Math.max(0, gs.r - gs.px)
        gradient: Gradient {
            GradientStop { position: 0; color: gs.s.glow }
            GradientStop { position: Math.min(1, gs.s.glowPx / Math.max(1, gs.height)); color: "transparent" }
        }
    }
    Shape {                                    // the wash and the rim, antialiased at any scaling
        anchors.fill: parent
        preferredRendererType: Shape.CurveRenderer
        ShapePath {                            // feature cards: a radial tint under the motif (top right)
            strokeWidth: -1
            fillGradient: RadialGradient {
                centerX: gs.width * 0.82; centerY: gs.height * 0.30; focalX: centerX; focalY: centerY
                centerRadius: Math.max(gs.width, gs.height) * 0.7
                GradientStop { position: 0; color: gs.level === 3 ? gs.s.wash : "transparent" }
                GradientStop { position: 1; color: "transparent" }
            }
            PathRectangle { x: 0; y: 0; width: gs.width; height: gs.height; radius: gs.r }
        }
        ShapePath {                            // the rim: lit where the edge faces the light, shaded opposite
            fillColor: "transparent"
            strokeWidth: gs.px * (gs.dpr >= 1.75 ? 2 : 1)
            strokeGradient: LinearGradient {
                x1: gs.width * 0.25; y1: 0; x2: gs.width * 0.75; y2: gs.height
                GradientStop { position: 0; color: Qt.rgba(gs.rimLitC.r, gs.rimLitC.g, gs.rimLitC.b, Math.min(1, gs.rimLitC.a * (1 + 0.4 * gs.up))) }
                GradientStop { position: 0.55; color: gs.s.rimShade }
                GradientStop { position: 1; color: gs.s.rimShade }
            }
            PathRectangle {
                x: gs.px * 1.5; y: gs.px * 1.5; width: gs.width - gs.px * 3; height: gs.height - gs.px * 3
                radius: Math.max(0, gs.r - gs.px * 1.5)
            }
        }
    }
}
