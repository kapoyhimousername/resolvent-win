// Bearing ticks: a short ruler of hairlines that fades to the right, with a taller tick every fourth. Used
// under feature-card eyebrows and between Settings sections. Decorative only.
import QtQuick

Row {
    id: tk
    property int count: 9
    property color tint: theme.c.acc
    spacing: 7
    height: 6
    Accessible.ignored: true
    Repeater {
        model: tk.count
        delegate: Rectangle {
            required property int index
            width: 1; height: index % 4 === 0 ? 6 : 3
            anchors.bottom: parent.bottom
            color: tk.tint
            opacity: 0.55 * (1 - index / tk.count)
        }
    }
}
