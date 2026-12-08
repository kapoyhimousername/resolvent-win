// Segments in a row: filled for each test that counts, hollow for the rest (evidence and wins).
import QtQuick
import QtQuick.Layouts

Row {
    id: sd
    property int total: 4
    property int filled: 0
    property color on: theme.c.grn
    spacing: 4
    Layout.fillWidth: true
    Accessible.role: Accessible.Indicator
    Accessible.name: filled + " of " + total
    Repeater {
        model: sd.total
        delegate: Rectangle {
            required property int index
            width: Math.max(10, (sd.width - (sd.total - 1) * sd.spacing) / Math.max(1, sd.total)); height: 8; radius: 4
            color: index < sd.filled ? sd.on : "transparent"
            border.color: index < sd.filled ? sd.on : theme.c.stroke2; border.width: 1
        }
    }
}
