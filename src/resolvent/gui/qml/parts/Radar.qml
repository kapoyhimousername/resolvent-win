// The radar scope behind the hero card, the decision cards, the running gauge and the opening panel: rings
// and spokes like a target, optional tick marks around the edge, a progress arc, and blips (servers placed
// by speed: nearer the center is faster; the recommended one in ember). Drawn on a canvas, so it stays sharp
// at every scale.
// Motion: on a new revealKey the rings fade in and the blips appear from the center outward, then an echo
// spreads from the pick. With sweep set, a light wedge turns once every 4 seconds (listening). Loops run only
// while `motion.ambient` is true and the window is active. clipRect and clipRadius keep the drawing inside
// a card's rounded outline when the scope reaches past its corner.
import QtQuick
import QtQuick.Shapes

Item {
    id: rd
    property color tint: theme.c.acc
    property real strength: 1.0       // 1: as in the hero card; lower for a quieter background
    property int rings: 5
    property int spokes: 12
    property int ticks: 0             // marks around the edge (the gauge uses 60, a longer one every 5th)
    property real progress: -1        // 0 to 1 draws the arc; below 0 none
    property color arcColor: theme.c.acc
    property var blips: []            // [{a: 0..1 around, r: 0..1 out, good: bool, pick: bool}]
    property real lineWidth: 1
    property bool sweep: false
    property var revealKey: undefined
    property rect clipRect: Qt.rect(0, 0, 0, 0)
    property real clipRadius: 0
    property real appear: 1           // 0 to 1 during the entrance
    Accessible.ignored: true
    readonly property real radius: Math.min(width, height) / 2 - (ticks > 0 ? 2 : 1) - (progress >= 0 ? 6 : 0)
    onRevealKeyChanged: if (motion.on && visible) { appearAnim.restart() } else { appear = 1; echoAtPick() }
    NumberAnimation { id: appearAnim; target: rd; property: "appear"; from: 0; to: 1; duration: Math.max(1, motion.reveal) * 1.4
                      easing.type: Easing.BezierSpline; easing.bezierCurve: motion.decel
                      onFinished: rd.echoAtPick() }
    function echoAtPick() {
        for (var b = 0; b < blips.length; ++b) if (blips[b].pick) {
            var p = blipPos(blips[b]); echo.x = p.x; echo.y = p.y; echo.play(); return
        }
    }
    function blipPos(bp) {
        var ba = 2 * Math.PI * bp.a - Math.PI / 2, br = rd.radius * Math.max(0.08, Math.min(1, bp.r))
        return Qt.point(width / 2 + Math.cos(ba) * br, height / 2 + Math.sin(ba) * br)
    }

    Canvas {
        id: cv
        anchors.fill: parent
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        Connections { target: theme; function onChanged() { cv.requestPaint() } }
        Connections {
            target: rd
            function onTintChanged() { cv.requestPaint() }
            function onProgressChanged() { cv.requestPaint() }
            function onBlipsChanged() { cv.requestPaint() }
            function onStrengthChanged() { cv.requestPaint() }
            function onAppearChanged() { cv.requestPaint() }
            function onClipRectChanged() { cv.requestPaint() }
        }
        function rgba(c, a) { return Qt.alpha(c, a) }      // c: a color or a "#rrggbb" string
        onPaint: {
            var ctx = getContext("2d")
            ctx.reset()
            var w = width, h = height
            var cx = w / 2, cy = h / 2
            var r = rd.radius
            if (r <= 4) return
            if (rd.clipRect.width > 0) {
                ctx.beginPath()
                ctx.roundedRect(rd.clipRect.x, rd.clipRect.y, rd.clipRect.width, rd.clipRect.height, rd.clipRadius, rd.clipRadius)
                ctx.clip()
            }
            var k = rd.strength * (0.35 + 0.65 * rd.appear)
            var tint = rd.tint
            // a soft glow in the middle
            var g = ctx.createRadialGradient(cx, cy, 0, cx, cy, r)
            g.addColorStop(0, rgba(tint, 0.18 * k))
            g.addColorStop(0.6, rgba(tint, 0.05 * k))
            g.addColorStop(1, rgba(tint, 0))
            ctx.fillStyle = g
            ctx.beginPath(); ctx.arc(cx, cy, r, 0, 2 * Math.PI); ctx.fill()
            ctx.lineWidth = rd.lineWidth
            // rings, brighter toward the edge, spreading out during the entrance
            for (var i = 1; i <= rd.rings; ++i) {
                ctx.strokeStyle = rgba(tint, (0.12 + 0.14 * i / rd.rings) * k)
                ctx.beginPath(); ctx.arc(cx, cy, r * i / rd.rings * (0.6 + 0.4 * rd.appear), 0, 2 * Math.PI); ctx.stroke()
            }
            // spokes
            ctx.strokeStyle = rgba(tint, 0.13 * k)
            for (var s = 0; s < rd.spokes; ++s) {
                var a = 2 * Math.PI * s / rd.spokes - Math.PI / 2
                ctx.beginPath(); ctx.moveTo(cx + Math.cos(a) * r * 0.12, cy + Math.sin(a) * r * 0.12)
                ctx.lineTo(cx + Math.cos(a) * r, cy + Math.sin(a) * r); ctx.stroke()
            }
            // tick marks around the edge
            for (var t = 0; t < rd.ticks; ++t) {
                var ta = 2 * Math.PI * t / rd.ticks - Math.PI / 2
                var long_ = t % 5 === 0
                var done = rd.progress >= 0 && t / rd.ticks <= rd.progress
                ctx.strokeStyle = done ? rgba(rd.arcColor, long_ ? 0.95 : 0.7) : rgba(tint, (long_ ? 0.45 : 0.22) * k)
                ctx.lineWidth = long_ ? 2 : 1
                var r1 = r + (rd.progress >= 0 ? 6 : 0) - (long_ ? 9 : 5), r2 = r + (rd.progress >= 0 ? 6 : 0)
                ctx.beginPath(); ctx.moveTo(cx + Math.cos(ta) * r1, cy + Math.sin(ta) * r1)
                ctx.lineTo(cx + Math.cos(ta) * r2, cy + Math.sin(ta) * r2); ctx.stroke()
            }
            // the progress arc
            if (rd.progress >= 0) {
                ctx.lineWidth = 4
                ctx.lineCap = "round"
                ctx.strokeStyle = rgba(tint, 0.14)
                ctx.beginPath(); ctx.arc(cx, cy, r - 8, 0, 2 * Math.PI); ctx.stroke()
                if (rd.progress > 0) {
                    var arc = ctx.createLinearGradient(cx - r, cy - r, cx + r, cy + r)
                    arc.addColorStop(0, rd.arcColor); arc.addColorStop(1, rgba(theme.c.cy, 1))
                    ctx.strokeStyle = arc
                    ctx.beginPath(); ctx.arc(cx, cy, r - 8, -Math.PI / 2, -Math.PI / 2 + 2 * Math.PI * Math.min(1, rd.progress)); ctx.stroke()
                }
            }
            // blips, from the center outward during the entrance; the pick last and brightest
            for (var b = 0; b < rd.blips.length; ++b) {
                var bp = rd.blips[b]
                if (rd.appear < 1 && Math.min(1, bp.r) > rd.appear * 1.15) continue
                var ba = 2 * Math.PI * bp.a - Math.PI / 2, br = r * Math.max(0.08, Math.min(1, bp.r))
                var bx = cx + Math.cos(ba) * br, by = cy + Math.sin(ba) * br
                var col = bp.pick ? theme.c.ember : bp.good ? theme.c.grn : tint
                var halo = bp.pick ? 13 : 9
                var bg = ctx.createRadialGradient(bx, by, 0, bx, by, halo)
                bg.addColorStop(0, rgba(col, bp.pick ? 0.7 : 0.55)); bg.addColorStop(1, rgba(col, 0))
                ctx.fillStyle = bg; ctx.beginPath(); ctx.arc(bx, by, halo, 0, 2 * Math.PI); ctx.fill()
                ctx.fillStyle = col; ctx.beginPath(); ctx.arc(bx, by, bp.pick ? 3.4 : 2.6, 0, 2 * Math.PI); ctx.fill()
            }
        }
    }
    // the sweep: a light wedge turning around the center while something is being measured
    Shape {
        id: wedge
        anchors.fill: parent
        visible: rd.sweep && motion.ambient && rd.radius > 8
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            strokeWidth: -1
            fillGradient: ConicalGradient {
                centerX: wedge.width / 2; centerY: wedge.height / 2; angle: 90
                GradientStop { position: 0.00; color: Qt.alpha(rd.tint, 0.26 * rd.strength) }
                GradientStop { position: 0.11; color: Qt.alpha(rd.tint, 0.0) }
                GradientStop { position: 1.00; color: Qt.alpha(rd.tint, 0.0) }
            }
            PathAngleArc { centerX: wedge.width / 2; centerY: wedge.height / 2; radiusX: rd.radius; radiusY: rd.radius
                           startAngle: 0; sweepAngle: 360 }
        }
        RotationAnimator on rotation {
            from: 360; to: 0; duration: 4000; loops: Animation.Infinite
            running: wedge.visible && Qt.application.state === Qt.ApplicationActive
        }
    }
    DecoEcho { id: echo; tint: theme.c.ember; reach: Math.max(24, rd.radius * 0.35) }
}
