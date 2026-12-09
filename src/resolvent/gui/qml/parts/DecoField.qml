// A quiet instrument surface: a dot grid that fades out from a center, and optionally a constellation of
// nodes joined by hairlines (the set of resolvers and networks). Used behind the About logo and in empty
// states, where it carries no data. Drawn once per size or theme change, clipped to a rounded outline.
import QtQuick

Canvas {
    id: df
    property color tint: theme.c.acc
    property real centerX: width * 0.5
    property real centerY: height * 0.5
    property real fade: Math.max(width, height) * 0.6
    property bool constellation: true
    property int nodes: 14
    property int seed: 7
    property real clipRadius: 0
    property real strength: 1
    Accessible.ignored: true
    onWidthChanged: requestPaint()
    onHeightChanged: requestPaint()
    Connections { target: theme; function onChanged() { df.requestPaint() } }
    function rnd(i) { var x = Math.sin(i * 127.1 + df.seed * 311.7) * 43758.5453; return x - Math.floor(x) }
    onPaint: {
        var ctx = getContext("2d")
        ctx.reset()
        if (width < 4 || height < 4) return
        if (clipRadius > 0) { ctx.beginPath(); ctx.roundedRect(0, 0, width, height, clipRadius, clipRadius); ctx.clip() }
        var a0 = (theme.dark ? 0.10 : 0.12) * strength
        var step = 16
        for (var y = step / 2; y < height; y += step) {
            for (var x = step / 2; x < width; x += step) {
                var d = Math.sqrt((x - centerX) * (x - centerX) + (y - centerY) * (y - centerY))
                var a = a0 * Math.max(0, 1 - d / fade)
                if (a <= 0.004) continue
                ctx.fillStyle = Qt.alpha(tint, a)
                ctx.fillRect(Math.round(x), Math.round(y), 1.2, 1.2)
            }
        }
        if (!constellation) return
        var pts = []
        for (var i = 0; i < nodes; ++i) {
            var ang = rnd(i) * 2 * Math.PI, rad = (0.25 + 0.75 * rnd(i + 50)) * fade * 0.9
            pts.push([centerX + Math.cos(ang) * rad, centerY + Math.sin(ang) * rad * 0.7])
        }
        ctx.lineWidth = 1
        for (var p = 0; p < pts.length; ++p) {
            for (var q = p + 1; q < pts.length; ++q) {
                var dx = pts[p][0] - pts[q][0], dy = pts[p][1] - pts[q][1], dist = Math.sqrt(dx * dx + dy * dy)
                if (dist > fade * 0.55) continue
                ctx.strokeStyle = Qt.alpha(tint, (theme.dark ? 0.14 : 0.16) * strength * (1 - dist / (fade * 0.55)))
                ctx.beginPath(); ctx.moveTo(pts[p][0], pts[p][1]); ctx.lineTo(pts[q][0], pts[q][1]); ctx.stroke()
            }
        }
        for (var n = 0; n < pts.length; ++n) {
            ctx.fillStyle = Qt.alpha(n === 0 ? theme.c.ember : tint, (theme.dark ? 0.55 : 0.5) * strength)
            ctx.beginPath(); ctx.arc(pts[n][0], pts[n][1], n === 0 ? 2.6 : 1.8, 0, 2 * Math.PI); ctx.fill()
        }
    }
}
