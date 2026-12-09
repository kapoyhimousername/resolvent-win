// A row of buttons that wraps onto more lines when the window is narrow, so no button is ever pushed
// out of its card. end: true lines the buttons up on the right (put the main button first).
import QtQuick
import QtQuick.Layouts

Flow {
    property bool end: false
    Layout.fillWidth: true
    spacing: 8
    layoutDirection: end ? Qt.RightToLeft : Qt.LeftToRight
}
