// The glass of a card or a raised control, back to front: shadow (a sibling, never clipped), the fill, a
// radial wash under the feature card's motif, the light entering through the top edge, a rim that is lit on
// the top-left edge and shaded on the bottom-right one (this gives the panel its thickness), and a hairline
// edge. `raise` goes from -1 (pressed) through 0 to 1 (hover), so shadow, rim and lift always agree.
// Only standard Qt Quick items are used (no custom shaders). The software renderer draws no shadow, and
// with transparency effects off the fill is the level's solid color.
// Living glass: `light` is where the pointer is. A soft highlight follows it across the face and the lit
// part of the rim turns toward it, as a real pane catches a lamp. The feature card (level 3) has an
// expressive outline: two opposite corners more rounded than the other two, so the one card that matters
// on a screen has a shape of its own. `stack` draws up to 2 sheets peeking out under the card, for a card
// that stands for several things (for example the tests behind a result).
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
    property real round: -1                 // corner radius, or -1 for the level's
    property bool leaf: level === 3         // two opposite corners rounder (the feature card's outline)
    property int stack: 0                   // sheets peeking out underneath (0 to 2)
    property point light: Qt.point(width * 0.3, 0)
    property bool lightOn: false
    property real lightAmt: lightOn && motion.on ? 1 : 0
    Behavior on lightAmt { NumberAnimation { duration: motion.normal; easing.type: Easing.OutCubic } }
    readonly property var s: theme.surface["L" + Math.max(2, Math.min(4, level))]
    readonly property bool rich: GraphicsInfo.api !== GraphicsInfo.Software
    readonly property real dpr: Window.window ? Window.window.devicePixelRatio : Screen.devicePixelRatio
    readonly property real px: 1 / Math.max(1, dpr)                    // one device pixel
    readonly property real r: round >= 0 ? round : s.radius
    readonly property real rBig: leaf ? Math.round(r * 1.9) : r     // top-left and bottom-right
    property real raise: pressed ? -1 : hovered ? 1 : 0
    Behavior on raise {
        enabled: motion.on
        SpringAnimation { spring: 12.8; damping: 0.54; epsilon: 0.01 }   // "snappy"
    }
    readonly property real up: Math.max(0, raise)
    readonly property real down: Math.max(0, -raise)
    readonly property color rimLitC: selected ? theme.c.acc : tint.a > 0 ? tint : s.rimLit
    readonly property color edgeC: selected ? Qt.alpha(theme.c.acc, 0.6) : tint.a > 0 ? Qt.alpha(tint, 0.45) : s.edge

    Repeater {                                 // stacked sheets, the farther one smaller and fainter
        model: Math.max(0, Math.min(2, gs.stack))
        delegate: Rectangle {
            required property int index
            readonly property int k: gs.stack - index          // 2 then 1: the farther one first
            x: 10 * k; width: gs.width - 20 * k
            y: 7 * k; height: gs.height
            radius: gs.r
            color: theme.mica ? gs.s.fill : gs.s.solid
            opacity: 0.85 - 0.25 * k
            border.width: gs.px; border.color: gs.edgeC
        }
    }
    RectangularShadow {                        // accent under-glow, feature cards only
        anchors.fill: parent
        visible: gs.rich && gs.level === 3 && !!gs.s.under
        radius: (gs.r + gs.rBig) / 2; offset: Qt.vector2d(0, 8); blur: 30; spread: -12
        color: gs.s.under || "transparent"
    }
    RectangularShadow {                        // the key shadow, offset down (light from above)
        anchors.fill: parent
        visible: gs.rich
        radius: (gs.r + gs.rBig) / 2
        offset: Qt.vector2d(0, gs.s.y * (1 + 0.5 * gs.up - 0.5 * gs.down))
        blur: gs.s.blur * (1 + 0.45 * gs.up - 0.3 * gs.down)
        spread: gs.selected ? 0 : gs.s.spread
        color: gs.selected ? theme.c.glowAcc : gs.s.shadow
    }
    Rectangle {                                // the face: fill and hairline edge
        id: face
        anchors.fill: parent
        radius: gs.r
        topLeftRadius: gs.rBig; bottomRightRadius: gs.rBig
        color: theme.mica ? gs.s.fill : gs.s.solid
        border.width: gs.px
        border.color: gs.edgeC
    }
    Rectangle {                                // pressed: a slightly darker face
        anchors.fill: parent
        radius: gs.r
        topLeftRadius: gs.rBig; bottomRightRadius: gs.rBig
        color: theme.dark ? Qt.rgba(0, 0, 0, 0.10) : Qt.rgba(0.06, 0.14, 0.28, 0.04)
        opacity: gs.down
        visible: opacity > 0
    }
    Rectangle {                                // selected: the accent tint
        anchors.fill: parent
        radius: gs.r
        topLeftRadius: gs.rBig; bottomRightRadius: gs.rBig
        color: theme.c.accBg
        visible: gs.selected
    }
    Rectangle {                                // light entering through the top edge, fading downward
        anchors { fill: parent; margins: gs.px }
        radius: Math.max(0, gs.r - gs.px)
        topLeftRadius: Math.max(0, gs.rBig - gs.px)
        gradient: Gradient {
            GradientStop { position: 0; color: gs.s.glow }
            GradientStop { position: Math.min(1, gs.s.glowPx / Math.max(1, gs.height)); color: "transparent" }
        }
    }
    Loader {                                   // feature cards: a radial tint under the motif (top right)
        anchors.fill: parent
        active: gs.level === 3
        sourceComponent: Shape {
            preferredRendererType: Shape.CurveRenderer
            ShapePath {
                strokeWidth: -1
                fillGradient: RadialGradient {
                    centerX: gs.width * 0.82; centerY: gs.height * 0.30; focalX: centerX; focalY: centerY
                    centerRadius: Math.max(gs.width, gs.height) * 0.7
                    GradientStop { position: 0; color: gs.s.wash }
                    GradientStop { position: 1; color: "transparent" }
                }
                PathRectangle { x: 0; y: 0; width: gs.width; height: gs.height; radius: gs.r
                                topLeftRadius: gs.rBig; bottomRightRadius: gs.rBig }
            }
        }
    }
    Loader {                                   // the pointer's highlight on the face, only while it shows
        anchors.fill: parent
        active: gs.lightAmt > 0
        sourceComponent: Shape {
            preferredRendererType: Shape.CurveRenderer
            opacity: gs.lightAmt
            ShapePath {
                strokeWidth: -1
                fillGradient: RadialGradient {
                    centerX: gs.light.x; centerY: gs.light.y; focalX: centerX; focalY: centerY
                    centerRadius: Math.max(140, Math.min(gs.width, gs.height) * 0.9)
                    GradientStop { position: 0; color: Qt.rgba(1, 1, 1, theme.dark ? 0.075 : 0.45) }
                    GradientStop { position: 1; color: "transparent" }
                }
                PathRectangle { x: 0; y: 0; width: gs.width; height: gs.height; radius: gs.r
                                topLeftRadius: gs.rBig; bottomRightRadius: gs.rBig }
            }
        }
    }
    Shape {                                    // the rim, antialiased at any scaling
        anchors.fill: parent
        preferredRendererType: Shape.CurveRenderer
        ShapePath {                            // the rim: lit where the edge faces the light, shaded opposite
            // It is the area between two rounded rectangles, because a line with a gradient needs Qt 6.12 and Fedora 44
            // has 6.11.
            id: rim
            readonly property real sw: gs.px * (gs.dpr >= 1.75 ? 2 : 1)
            readonly property real o: gs.px * 1.5 - sw / 2      // the outer edge
            readonly property real i: gs.px * 1.5 + sw / 2      // the inner edge
            strokeWidth: -1
            fillRule: ShapePath.OddEvenFill
            fillGradient: LinearGradient {      // from the light (the pointer, or the top left) across
                x1: gs.width * 0.25 + (gs.light.x - gs.width * 0.25) * gs.lightAmt; y1: gs.light.y * gs.lightAmt
                x2: gs.width - x1; y2: gs.height - y1
                GradientStop { position: 0; color: Qt.rgba(gs.rimLitC.r, gs.rimLitC.g, gs.rimLitC.b, Math.min(1, gs.rimLitC.a * (1 + 0.4 * gs.up))) }
                GradientStop { position: 0.55; color: gs.s.rimShade }
                GradientStop { position: 1; color: gs.s.rimShade }
            }
            PathRectangle { x: rim.o; y: rim.o; width: gs.width - 2 * rim.o; height: gs.height - 2 * rim.o; radius: Math.max(0, gs.r - rim.o)
                            topLeftRadius: Math.max(0, gs.rBig - rim.o); bottomRightRadius: Math.max(0, gs.rBig - rim.o) }
            PathRectangle { x: rim.i; y: rim.i; width: gs.width - 2 * rim.i; height: gs.height - 2 * rim.i; radius: Math.max(0, gs.r - rim.i)
                            topLeftRadius: Math.max(0, gs.rBig - rim.i); bottomRightRadius: Math.max(0, gs.rBig - rim.i) }
        }
    }
}
