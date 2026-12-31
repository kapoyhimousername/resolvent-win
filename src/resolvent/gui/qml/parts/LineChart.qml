// A line chart on one axis: up to four series of (seconds from the start, milliseconds), shaded windows for
// excluded time, a soft area under the first series, a crosshair with the values at the pointer, and the
// series named in a legend. On a new revealKey the lines draw in from left to right (a clip over a chart
// drawn once, so the canvas is not painted every frame).
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: lc
    property var series: []           // [{name, color, points: [[x, y]]}]
    property var bands: []            // [[x0, x1]] shaded (set aside)
    property string unit: "ms"
    property var xNames: []           // when given, x is a position (0, 1, 2...) and these name the positions
    property real chartHeight: 180 * theme.text
    property real xMax: {
        var m = 1
        series.forEach(function (s) { s.points.forEach(function (p) { if (p[0] > m) m = p[0] }) })
        return m
    }
    // The value axis runs from 0 in round steps (1, 2 or 5 times a power of ten), at most 4 of them, so the
    // labels read 0, 10, 20, 30, 40 rather than 0, 13, 25, 38, 50.
    // A chart of scores across tests sets fromZero false: the axis then starts at a round step below the
    // lowest value, so differences of a few ms stay visible (a line, unlike a bar, needs no zero baseline).
    property bool fromZero: true
    readonly property real dataMax: {
        var m = 1
        series.forEach(function (s) { s.points.forEach(function (p) { if (p[1] != null && p[1] > m) m = p[1] }) })
        return m
    }
    readonly property real dataMin: {
        var m = Infinity
        series.forEach(function (s) { s.points.forEach(function (p) { if (p[1] != null && p[1] < m) m = p[1] }) })
        return m === Infinity ? 0 : m
    }
    // at most 4 round steps: rounding the start down can add a step, so the step grows until 4 cover the data
    readonly property var axis: {
        var step = niceMax((fromZero ? dataMax : Math.max(dataMax - dataMin, 1)) / 4), lo = 0, n = 1
        for (var tries = 0; tries < 4; ++tries) {
            lo = fromZero ? 0 : Math.max(0, Math.floor(dataMin / step + 1e-9) * step)
            n = Math.max(1, Math.ceil((dataMax - lo) / step - 1e-9))
            if (n <= 4) break
            step = niceMax(step * 1.01 + 1e-9)   // the next round step up
        }
        return {step: step, min: lo, ticks: n}
    }
    readonly property real yStep: axis.step
    readonly property real yMin: axis.min
    readonly property int yTicks: axis.ticks
    property real yMax: yMin + yStep * yTicks
    property real hoverX: -1          // the x under the pointer (a point of the first series), or -1
    property var revealKey: undefined
    property real drawn: 1
    onRevealKeyChanged: if (motion.on && visible) drawIn.restart(); else drawn = 1
    NumberAnimation { id: drawIn; target: lc; property: "drawn"; from: 0; to: 1; duration: motion.draw
                      easing.type: Easing.BezierSpline; easing.bezierCurve: motion.decel }
    // A series' value at x: the point at that x, or none (a series can miss a bucket).
    function at(s, x) { for (var i = 0; i < s.points.length; ++i) if (Math.abs(s.points[i][0] - x) < 0.5) return s.points[i][1]; return null }
    function niceMax(v) { var e = Math.pow(10, Math.floor(Math.log(v) / Math.LN10)); var f = v / e
                          return (f <= 1 ? 1 : f <= 2 ? 2 : f <= 5 ? 5 : 10) * e }
    function mins(x) { return xNames.length ? (xNames[Math.round(x)] || "") : Math.round(x / 60) + " min" }
    spacing: 6
    Layout.fillWidth: true
    Flow {
        visible: lc.series.length > 1
        Layout.fillWidth: true
        spacing: 14
        Repeater {
            model: lc.series
            // A long name wraps instead of running out of a narrow window.
            delegate: Row {
                required property var modelData
                spacing: 6
                Rectangle { width: 14; height: 3; radius: 1.5; color: modelData.color; anchors.verticalCenter: parent.verticalCenter }
                Text { text: modelData.name; color: theme.c.tx2; font.pixelSize: Math.round(11 * theme.text)
                       width: Math.min(implicitWidth, Math.max(40, lc.width - 20)); wrapMode: Text.Wrap }
            }
        }
    }
    Item {
        id: plot
        Layout.fillWidth: true
        Layout.preferredHeight: lc.chartHeight
        readonly property real padL: Math.ceil(44 * theme.text)
        readonly property real padB: Math.ceil(20 * theme.text)
        readonly property real w: Math.max(10, width - padL - 8)
        readonly property real h: Math.max(10, height - padB - 6)
        // x is clamped to the plot, so a bucket or band that starts before the test begins never spills left
        function px(x) { return padL + w * Math.max(0, Math.min(x, lc.xMax)) / lc.xMax }
        function py(y) { return 6 + h - h * (y - lc.yMin) / (lc.yMax - lc.yMin) }
        Item {
            id: revealWindow
            width: lc.drawn >= 1 ? plot.width : plot.padL + plot.w * lc.drawn + 6
            height: plot.height
            clip: lc.drawn < 1
        Canvas {
            id: cvs
            width: plot.width; height: plot.height
            Accessible.ignored: true
            onWidthChanged: requestPaint(); onHeightChanged: requestPaint()
            Connections { target: lc; function onSeriesChanged() { cvs.requestPaint() } function onHoverXChanged() { cvs.requestPaint() } }
            Connections { target: theme; function onChanged() { cvs.requestPaint() } }
            onPaint: {
                var ctx = getContext("2d"); ctx.reset()
                // set-aside windows
                var amb = Qt.color(theme.c.amb)
                ctx.fillStyle = Qt.rgba(amb.r, amb.g, amb.b, 0.16)
                lc.bands.forEach(function (b) { var x0 = plot.px(b[0]), x1 = plot.px(b[1]); ctx.fillRect(x0, 6, Math.max(2, x1 - x0), plot.h) })
                // grid: four lines, recessive
                ctx.strokeStyle = theme.c.stroke; ctx.lineWidth = 1
                for (var g = 0; g <= lc.yTicks; ++g) { var gy = Math.round(plot.py(lc.yMin + lc.yStep * g)) + 0.5
                                               ctx.beginPath(); ctx.moveTo(plot.padL, gy); ctx.lineTo(plot.padL + plot.w, gy); ctx.stroke() }
                // a soft area under the first series, fading toward the axis
                if (lc.series.length && lc.series[0].points.length > 1) {
                    var s0 = lc.series[0], first = null, last = null
                    var area = ctx.createLinearGradient(0, 6, 0, 6 + plot.h)
                    area.addColorStop(0, Qt.alpha(s0.color, theme.dark ? 0.22 : 0.16)); area.addColorStop(1, Qt.alpha(s0.color, 0))
                    ctx.fillStyle = area
                    // one area per unbroken run of points, so the area breaks where the line breaks
                    var close = function () { if (first !== null) { ctx.lineTo(plot.px(last[0]), 6 + plot.h); ctx.lineTo(plot.px(first[0]), 6 + plot.h)
                                                                   ctx.closePath(); ctx.fill() } first = null }
                    s0.points.forEach(function (p) { if (p[1] == null) { close(); return }
                        if (first === null) { first = p; ctx.beginPath(); ctx.moveTo(plot.px(p[0]), plot.py(p[1])) } else ctx.lineTo(plot.px(p[0]), plot.py(p[1]))
                        last = p })
                    close()
                }
                // lines
                ctx.lineWidth = 2; ctx.lineJoin = "round"; ctx.lineCap = "round"
                lc.series.forEach(function (s) {
                    ctx.strokeStyle = s.color; ctx.beginPath()
                    var started = false
                    s.points.forEach(function (p) {
                        if (p[1] == null) { started = false; return }
                        if (!started) { ctx.moveTo(plot.px(p[0]), plot.py(p[1])); started = true } else ctx.lineTo(plot.px(p[0]), plot.py(p[1]))
                    })
                    ctx.stroke()
                    if (lc.xNames.length) s.points.forEach(function (p) { if (p[1] == null) return
                        ctx.fillStyle = s.color; ctx.beginPath(); ctx.arc(plot.px(p[0]), plot.py(p[1]), 4, 0, 2 * Math.PI); ctx.fill() })
                })
                // crosshair
                if (lc.hoverX >= 0) {
                    var hx = Math.round(plot.px(lc.hoverX)) + 0.5
                    ctx.strokeStyle = theme.c.tx3; ctx.lineWidth = 1
                    ctx.beginPath(); ctx.moveTo(hx, 6); ctx.lineTo(hx, 6 + plot.h); ctx.stroke()
                    lc.series.forEach(function (s) { var v = lc.at(s, lc.hoverX); if (v == null) return
                        ctx.fillStyle = theme.c.solid; ctx.beginPath(); ctx.arc(hx, plot.py(v), 5, 0, 2 * Math.PI); ctx.fill()
                        ctx.fillStyle = s.color; ctx.beginPath(); ctx.arc(hx, plot.py(v), 3.5, 0, 2 * Math.PI); ctx.fill() })
                }
            }
        }
        }
        // axis labels
        Repeater {
            model: lc.yTicks + 1
            delegate: Text { required property int index
                             x: 0; width: plot.padL - 6; horizontalAlignment: Text.AlignRight
                             y: plot.py(lc.yMin + lc.yStep * index) - height / 2
                             text: Number((lc.yMin + lc.yStep * index).toPrecision(6)) + (index === lc.yTicks ? " " + lc.unit : "")
                             color: theme.c.tx3; font.pixelSize: Math.round(10 * theme.text) }
        }
        Text { x: plot.padL; y: plot.height - height; text: lc.xNames.length ? lc.xNames[0] : "0"; color: theme.c.tx3; font.pixelSize: Math.round(10 * theme.text) }
        Text { x: plot.padL + plot.w - width; y: plot.height - height; text: lc.mins(lc.xMax); color: theme.c.tx3; font.pixelSize: Math.round(10 * theme.text) }
        MouseArea {
            anchors.fill: parent
            hoverEnabled: true
            onExited: lc.hoverX = -1
            onPositionChanged: function (m) {
                if (!lc.series.length || !lc.series[0].points.length) return
                var pts = lc.series[0].points, best = 0, bd = 1e9
                for (var i = 0; i < pts.length; ++i) { var d = Math.abs(plot.px(pts[i][0]) - m.x); if (d < bd) { bd = d; best = i } }
                lc.hoverX = pts[best][0]
            }
        }
        Rectangle {
            visible: lc.hoverX >= 0
            readonly property real anchorX: visible ? plot.px(lc.hoverX) : 0
            // Beside the point, on the side with room, and never past the chart's edge.
            x: Math.max(0, Math.min(plot.width - width, anchorX + 12 + width > plot.width ? anchorX - 12 - width : anchorX + 12))
            y: 8
            width: tipCol.implicitWidth + 16; height: tipCol.implicitHeight + 12
            radius: 6; color: theme.c.solid; border.color: theme.c.stroke2
            Column {
                id: tipCol
                x: 8; y: 6; spacing: 2
                Text { text: lc.hoverX >= 0 ? (lc.xNames.length ? lc.mins(lc.hoverX) : "At " + lc.mins(lc.hoverX)) : ""
                       color: theme.c.tx3; font.pixelSize: Math.round(11 * theme.text) }
                Repeater {
                    model: lc.series
                    delegate: Row {
                        required property var modelData
                        spacing: 6
                        Rectangle { width: 8; height: 8; radius: 4; color: modelData.color; anchors.verticalCenter: parent.verticalCenter }
                        Text { color: theme.c.tx; font.pixelSize: Math.round(11 * theme.text)
                               text: modelData.name + ": " + (lc.at(modelData, lc.hoverX) != null ? lc.at(modelData, lc.hoverX).toFixed(1) + " " + lc.unit : "no data") }
                    }
                }
            }
        }
    }
}
