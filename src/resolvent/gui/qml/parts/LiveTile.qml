// A live tile, after the tiles of Windows Phone and Windows 8 to 10: a small inset panel with a label, a
// big number and a line under it, that now and then flips over (around its horizontal middle) to show a
// second face with a related number, and later flips back. Each tile waits its own 6 to 10 s, so the row
// never flips in step. It holds still while the pointer is on it (so it can be read), with reduced motion
// or Battery Saver, and while the window is in the background. Every face is measured, and the tile takes
// the tallest, so a flip never moves the layout.
//
// faces: [{k: label, v: value, s: line under it, tone: "" or "warn"}, ...]. The first face is the main one.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: lt
    property var faces: []
    property string tip: ""
    property int face: 0
    readonly property bool live: faces.length > 1 && motion.ambient && visible && !hov.hovered
                                 && Qt.application.state === Qt.ApplicationActive
    Layout.fillWidth: true
    Layout.fillHeight: true             // one height per row, when one tile's text wraps
    implicitHeight: stack.implicitHeight + 20
    radius: 10; color: theme.c.well; border.color: theme.c.stroke
    HoverHandler { id: hov }
    ToolTip.visible: hov.hovered && tip !== ""; ToolTip.delay: 500; ToolTip.text: tip
    onLiveChanged: if (!live && face !== 0 && !flip.running) face = 0      // back to the main face at once
    onFacesChanged: if (face >= faces.length) face = 0

    Timer {
        id: wait
        interval: 6000 + Math.floor(Math.random() * 4000)
        running: lt.live && !flip.running
        onTriggered: { interval = 6000 + Math.floor(Math.random() * 4000); flip.restart() }
    }
    SequentialAnimation {
        id: flip
        NumberAnimation { target: turn; property: "angle"; from: 0; to: 90; duration: motion.tile / 2; easing.type: Easing.InCubic }
        ScriptAction { script: lt.face = (lt.face + 1) % Math.max(1, lt.faces.length) }
        NumberAnimation { target: turn; property: "angle"; from: -90; to: 0; duration: motion.tile / 2; easing.type: Easing.OutBack; easing.overshoot: 1.4 }
    }

    StackLayout {                       // sized to its tallest face
        id: stack
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 12; topMargin: 10 }
        height: implicitHeight
        currentIndex: lt.face
        transform: Rotation { id: turn; axis.x: 1; axis.y: 0; axis.z: 0; origin.y: stack.height / 2; angle: 0 }
        Repeater {
            id: reps
            model: lt.faces
            delegate: ColumnLayout {
                required property var modelData
                required property int index
                spacing: 1
                Text { text: modelData.k; color: theme.c.tx3Hi; font.pixelSize: Math.round(11 * theme.text)
                       font.weight: Font.DemiBold; font.letterSpacing: 0.8; font.capitalization: Font.AllUppercase
                       Layout.fillWidth: true; wrapMode: Text.Wrap }
                Text { text: modelData.v; color: modelData.tone === "warn" ? theme.c.amb : modelData.tone === "good" ? theme.c.grn : theme.c.tx
                       font.pixelSize: Math.round(22 * theme.text); font.weight: Font.DemiBold; font.features: { "tnum": 1 }
                       Layout.fillWidth: true; wrapMode: Text.Wrap }
                Text { visible: (modelData.s || "") !== ""; text: modelData.s || ""; color: theme.c.tx3; font.pixelSize: Math.round(11 * theme.text)
                       Layout.fillWidth: true; wrapMode: Text.Wrap }
            }
        }
    }
    // a dot per face in the corner, the shown one lit, so a flipped tile says it has more than one face
    Row {
        visible: lt.faces.length > 1 && motion.ambient
        anchors { right: parent.right; top: parent.top; margins: 8 }
        spacing: 3
        Repeater {
            model: lt.faces.length
            delegate: Rectangle { required property int index; width: 4; height: 4; radius: 2
                                  color: index === lt.face ? theme.c.acc : theme.c.stroke2 }
        }
    }
}
