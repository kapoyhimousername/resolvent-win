// The light behind the glass: a few large, soft pools of the brand colors on the content sheet. Glass only
// reads as glass when something shows through it, and these pools are that something. They drift slowly
// (a full cycle takes about a minute), lean away from the pointer a little (parallax: they seem to lie
// deeper than the cards), and move to a new spot for each page, so changing pages feels like turning a
// camera rather than swapping a picture. With reduced motion or Battery Saver they hold still.
// The field is painted at a third of its size and stretched: it holds nothing sharper than a gradient, and the
// rest of the window is then not sorted again when a pool moves. The drift is about 5 pixels a second, so 15
// steps a second look the same as 60 and let the window rest in between.
import QtQuick
import QtQuick.Shapes

Item {
    id: lf
    property int pageIndex: 0
    property point pointer: Qt.point(width / 2, height / 2)
    property bool pointerIn: false
    clip: true
    layer.enabled: width > 0 && height > 0
    layer.smooth: true
    layer.textureSize: Qt.size(Math.ceil(width / 3), Math.ceil(height / 3))

    // each pool: color, size (share of the larger side), home position (share of width and height)
    readonly property var pools: [
        {c: theme.c.acc, a: theme.dark ? 0.28 : 0.26, s: 0.62, x: 0.18, y: 0.10},
        {c: theme.c.cy, a: theme.dark ? 0.20 : 0.22, s: 0.55, x: 0.86, y: 0.32},
        {c: theme.c.ember, a: theme.dark ? 0.12 : 0.14, s: 0.42, x: 0.40, y: 0.92},
        {c: theme.c.acc2, a: theme.dark ? 0.16 : 0.16, s: 0.48, x: 0.95, y: 0.95}
    ]
    // the camera: one offset per page, eased when the page changes
    readonly property var cams: [Qt.point(0, 0), Qt.point(-0.06, 0.05), Qt.point(0.05, -0.04), Qt.point(-0.04, -0.07), Qt.point(0.07, 0.06)]
    property real camX: cams[Math.max(0, Math.min(4, pageIndex))].x
    property real camY: cams[Math.max(0, Math.min(4, pageIndex))].y
    Behavior on camX { enabled: motion.on; NumberAnimation { duration: 900; easing.type: Easing.OutCubic } }
    Behavior on camY { enabled: motion.on; NumberAnimation { duration: 900; easing.type: Easing.OutCubic } }
    // the pointer's pull: up to 2% of the size, opposite to the pointer
    property real leanX: motion.on && pointerIn ? -(pointer.x / Math.max(1, width) - 0.5) * 0.04 : 0
    property real leanY: motion.on && pointerIn ? -(pointer.y / Math.max(1, height) - 0.5) * 0.04 : 0
    Behavior on leanX { enabled: motion.on; NumberAnimation { duration: 1200; easing.type: Easing.OutCubic } }
    Behavior on leanY { enabled: motion.on; NumberAnimation { duration: 1200; easing.type: Easing.OutCubic } }
    // the drift: a slow loop of a phase from 0 to 2 pi
    property real phase: 0
    property double last: 0
    Timer {
        interval: 66; repeat: true
        onRunningChanged: lf.last = 0
        onTriggered: {
            var now = Date.now()
            if (lf.last > 0) lf.phase = (lf.phase + Math.min(200, now - lf.last) / 64000 * 2 * Math.PI) % (2 * Math.PI)
            lf.last = now
        }
        running: motion.ambient && lf.visible && Qt.application.state === Qt.ApplicationActive
    }

    Repeater {
        model: lf.pools
        delegate: Shape {
            required property var modelData
            required property int index
            readonly property real big: Math.max(lf.width, lf.height)
            readonly property real d: big * modelData.s
            readonly property real cx: lf.width * (modelData.x + lf.camX * (1 + index * 0.4) + lf.leanX * (1 + index * 0.5))
                                       + Math.cos(lf.phase + index * 1.7) * big * 0.04
            readonly property real cy: lf.height * (modelData.y + lf.camY * (1 + index * 0.4) + lf.leanY * (1 + index * 0.5))
                                       + Math.sin(lf.phase * (index % 2 ? 1 : -1) + index) * big * 0.035
            x: cx - d / 2; y: cy - d / 2; width: d; height: d
            preferredRendererType: Shape.CurveRenderer
            ShapePath {
                strokeWidth: -1
                fillGradient: RadialGradient {
                    centerX: d / 2; centerY: d / 2; focalX: centerX; focalY: centerY; centerRadius: d / 2
                    GradientStop { position: 0; color: Qt.alpha(modelData.c, modelData.a) }
                    GradientStop { position: 0.55; color: Qt.alpha(modelData.c, modelData.a * 0.35) }
                    GradientStop { position: 1; color: "transparent" }
                }
                PathRectangle { x: 0; y: 0; width: d; height: d; radius: d / 2 }
            }
        }
    }
}
