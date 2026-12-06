// The Resolvent logo, decoded at the exact physical size for this screen's scaling, so it stays sharp at
// any scaling. kind "icon": the app icon (sidebar). kind "complete": the complete logo (opening screen).
import QtQuick
import QtQuick.Window

Image {
    id: logo
    property string kind: "icon"
    property real size: 40
    readonly property real px: size * Screen.devicePixelRatio
    readonly property int file: [40, 48, 64, 96, 256, 512].find(function (s) { return s >= px - 0.5 }) || 512
    source: kind === "complete" ? "qrc:/brand/complete-512.png" : "qrc:/icons/resolvent-" + file + ".png"
    sourceSize.width: Math.ceil(px); sourceSize.height: Math.ceil(px)
    width: size; height: size
    smooth: true; mipmap: true
    fillMode: Image.PreserveAspectFit
    Accessible.name: "Resolvent"
}
