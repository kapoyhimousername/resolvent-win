// A ring that fills toward a goal, split into one segment per needed item (tests at peak, days), like an
// activity ring. It sweeps to its value on a new revealKey, and a full ring plays one echo. The count and
// the goal are said in words beside it; the ring itself is not the only carrier of the number.
import QtQuick
import QtQuick.Shapes

Item {
    id: pr
    property int have: 0
    property int need: 2
    property color tint: theme.c.acc
    property color doneTint: theme.c.grn
    property real stroke: 5
    property var revealKey: undefined
    property real shown: 1
    readonly property bool done: have >= need
    readonly property int segs: Math.max(1, need)
    readonly property real frac: Math.min(1, have / segs)
    implicitWidth: 40; implicitHeight: 40
    Accessible.ignored: true
    onRevealKeyChanged: if (motion.on && visible) sweepIn.restart(); else { shown = 1; if (done) echo.play() }
    NumberAnimation { id: sweepIn; target: pr; property: "shown"; from: 0; to: 1; duration: motion.reveal
                      easing.type: Easing.BezierSpline; easing.bezierCurve: motion.decel
                      onFinished: if (pr.done) echo.play() }
    readonly property real r: Math.min(width, height) / 2 - stroke / 2 - 1
    readonly property real gap: segs > 1 ? 10 : 0     // degrees between segments
    Shape {
        anchors.fill: parent
        preferredRendererType: Shape.CurveRenderer
        ShapePath {                                  // the track
            strokeWidth: pr.stroke; strokeColor: theme.c.track; fillColor: "transparent"; capStyle: ShapePath.RoundCap
            PathAngleArc { centerX: pr.width / 2; centerY: pr.height / 2; radiusX: pr.r; radiusY: pr.r; startAngle: -90; sweepAngle: 360 }
        }
    }
    Repeater {                                       // one arc per segment that is filled
        model: pr.segs
        delegate: Shape {
            id: seg
            required property int index
            anchors.fill: parent
            preferredRendererType: Shape.CurveRenderer
            visible: seg.index < pr.have && pr.shown > seg.index / pr.segs
            readonly property real span: 360 / pr.segs - pr.gap
            readonly property real fill: Math.min(1, Math.max(0, pr.shown * pr.segs - seg.index))
            ShapePath {
                strokeWidth: pr.stroke; fillColor: "transparent"; capStyle: ShapePath.RoundCap
                strokeColor: pr.done ? pr.doneTint : pr.tint
                PathAngleArc { centerX: pr.width / 2; centerY: pr.height / 2; radiusX: pr.r; radiusY: pr.r
                               startAngle: -90 + pr.gap / 2 + seg.index * 360 / pr.segs; sweepAngle: Math.max(0.5, seg.span * seg.fill) }
            }
        }
    }
    DecoEcho { id: echo; x: pr.width / 2; y: pr.height / 2; tint: pr.doneTint; reach: pr.width * 0.9 }
}
