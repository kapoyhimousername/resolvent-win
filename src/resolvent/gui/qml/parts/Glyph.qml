// One icon from icons.js, by name. Every icon takes a square of its size, so rows of icons and text line up.
import QtQuick
import QtQuick.Shapes
import "icons.js" as Icons

Item {
    id: g
    property string code: ""        // a name in icons.js
    property int size: 16
    property color color: theme.c.tx
    property real line: 1.8         // width of the line on the 24 by 24 grid
    implicitWidth: size; implicitHeight: size
    Accessible.ignored: true
    Shape {
        width: 24; height: 24
        scale: g.width / 24; transformOrigin: Item.TopLeft
        preferredRendererType: Shape.CurveRenderer
        visible: g.code !== ""
        ShapePath {
            strokeColor: g.color
            // small icons get a slightly wider line, so they stay as dark as the text beside them
            strokeWidth: g.size < 14 ? Math.max(g.line, 2.2) : g.line
            fillColor: Icons.solid[g.code] ? g.color : "transparent"
            capStyle: ShapePath.RoundCap; joinStyle: ShapePath.RoundJoin
            PathSvg { path: Icons.d[g.code] || "" }
        }
    }
}
