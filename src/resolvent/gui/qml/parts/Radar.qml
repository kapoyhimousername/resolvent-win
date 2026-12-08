// The translucent radar web behind the hero cards, the decision card, and the running gauge: rings and
// spokes like a target, with optional tick marks around the edge, a progress arc, and blips (resolvers
// placed by speed: nearer the center is faster). Drawn on a canvas, so it stays sharp at every scale.
import QtQuick

Canvas {
    id: rd
    property color tint: theme.c.acc
    property real strength: 1.0       // 1: as in the hero card; lower for a quieter background
    property int rings: 5
    property int spokes: 12
    property int ticks: 0             // marks around the edge (the gauge uses 60, a longer one every 5th)
    property real progress: -1        // 0 to 1 draws the arc; below 0 none
    property color arcColor: theme.c.acc
    property var blips: []            // [{a: 0..1 around, r: 0..1 out, good: bool}]
    property real lineWidth: 1
    Accessible.ignored: true
    onTintChanged: requestPaint()
    onProgressChanged: requestPaint()
    onBlipsChanged: requestPaint()
    onWidthChanged: requestPaint()
    onHeightChanged: requestPaint()
    onStrengthChanged: requestPaint()
    Connections { target: theme; function onChanged() { rd.requestPaint() } }
    function rgba(c, a) { return Qt.rgba(c.r, c.g, c.b, a) }
    onPaint: {
        var ctx = getContext("2d")
        ctx.reset()
        var w = width, h = height
        var cx = w / 2, cy = h / 2
        var r = Math.min(w, h) / 2 - (ticks > 0 ? 2 : 1) - (progress >= 0 ? 6 : 0)
        if (r <= 4) return
        var k = strength
        // a soft glow in the middle
        var g = ctx.createRadialGradient(cx, cy, 0, cx, cy, r)
        g.addColorStop(0, rgba(tint, 0.16 * k))
        g.addColorStop(0.6, rgba(tint, 0.05 * k))
        g.addColorStop(1, rgba(tint, 0))
        ctx.fillStyle = g
        ctx.beginPath(); ctx.arc(cx, cy, r, 0, 2 * Math.PI); ctx.fill()
        ctx.lineWidth = lineWidth
        // rings, brighter toward the edge
        for (var i = 1; i <= rings; ++i) {
            ctx.strokeStyle = rgba(tint, (0.10 + 0.12 * i / rings) * k)
            ctx.beginPath(); ctx.arc(cx, cy, r * i / rings, 0, 2 * Math.PI); ctx.stroke()
        }
        // spokes
        ctx.strokeStyle = rgba(tint, 0.12 * k)
        for (var s = 0; s < spokes; ++s) {
            var a = 2 * Math.PI * s / spokes - Math.PI / 2
            ctx.beginPath(); ctx.moveTo(cx + Math.cos(a) * r * 0.12, cy + Math.sin(a) * r * 0.12)
            ctx.lineTo(cx + Math.cos(a) * r, cy + Math.sin(a) * r); ctx.stroke()
        }
        // tick marks around the edge
        for (var t = 0; t < ticks; ++t) {
            var ta = 2 * Math.PI * t / ticks - Math.PI / 2
            var long_ = t % 5 === 0
            var done = progress >= 0 && t / ticks <= progress
            ctx.strokeStyle = done ? rgba(arcColor, long_ ? 0.95 : 0.7) : rgba(tint, (long_ ? 0.45 : 0.22) * k)
            ctx.lineWidth = long_ ? 2 : 1
            var r1 = r + (progress >= 0 ? 6 : 0) - (long_ ? 9 : 5), r2 = r + (progress >= 0 ? 6 : 0)
            ctx.beginPath(); ctx.moveTo(cx + Math.cos(ta) * r1, cy + Math.sin(ta) * r1)
            ctx.lineTo(cx + Math.cos(ta) * r2, cy + Math.sin(ta) * r2); ctx.stroke()
        }
        // the progress arc
        if (progress >= 0) {
            ctx.lineWidth = 4
            ctx.lineCap = "round"
            ctx.strokeStyle = rgba(tint, 0.14)
            ctx.beginPath(); ctx.arc(cx, cy, r - 8, 0, 2 * Math.PI); ctx.stroke()
            if (progress > 0) {
                ctx.strokeStyle = arcColor
                ctx.beginPath(); ctx.arc(cx, cy, r - 8, -Math.PI / 2, -Math.PI / 2 + 2 * Math.PI * Math.min(1, progress)); ctx.stroke()
            }
        }
        // blips
        for (var b = 0; b < blips.length; ++b) {
            var bp = blips[b], ba = 2 * Math.PI * bp.a - Math.PI / 2, br = r * Math.max(0.08, Math.min(1, bp.r))
            var bx = cx + Math.cos(ba) * br, by = cy + Math.sin(ba) * br
            var col = bp.good ? theme.c.grn : tint
            var bg = ctx.createRadialGradient(bx, by, 0, bx, by, 9)
            bg.addColorStop(0, rgba(col, 0.55)); bg.addColorStop(1, rgba(col, 0))
            ctx.fillStyle = bg; ctx.beginPath(); ctx.arc(bx, by, 9, 0, 2 * Math.PI); ctx.fill()
            ctx.fillStyle = col; ctx.beginPath(); ctx.arc(bx, by, 2.6, 0, 2 * Math.PI); ctx.fill()
        }
    }
}
