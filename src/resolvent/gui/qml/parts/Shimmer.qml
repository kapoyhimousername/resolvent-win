// A line of text over which a band of light runs from time to time while `run` is on.
import QtQuick
import QtQuick.Effects

Item {
    id: sh
    property string text: ""
    property color color: theme.c.tx3
    property int size: 12
    property int weight: Font.Normal
    property bool run: false
    property int rest: 4000                 // ms between two sweeps
    implicitWidth: label.implicitWidth; implicitHeight: label.implicitHeight
    property real at: -0.5
    readonly property bool lit: sweep.running && at > -0.5 && at < 1.5 && GraphicsInfo.api !== GraphicsInfo.Software
    readonly property bool sweeping: run && motion.on && visible
    onSweepingChanged: if (sweeping) sweep.restart(); else { sweep.stop(); at = -0.5 }
    Component.onCompleted: if (sweeping) sweep.restart()
    SequentialAnimation {
        id: sweep
        loops: Animation.Infinite
        PauseAnimation { duration: 700 }
        NumberAnimation { target: sh; property: "at"; from: -0.5; to: 1.5; duration: 1700; easing.type: Easing.InOutSine }
        PauseAnimation { duration: sh.rest }
    }
    Text { id: label; width: parent.width; text: sh.text; color: sh.color; font.pixelSize: Math.round(sh.size * theme.text); font.weight: sh.weight; wrapMode: Text.Wrap }
    Loader {
        // room around the letters for their glow
        anchors { fill: parent; margins: -10 }
        active: sh.lit
        sourceComponent: Item {
            Item {
                id: band
                anchors.fill: parent; visible: false; layer.enabled: true
                Rectangle {
                    width: Math.max(56, label.contentWidth * 0.75); height: parent.height
                    x: 10 + sh.at * label.contentWidth - width / 2
                    gradient: Gradient {
                        orientation: Gradient.Horizontal
                        GradientStop { position: 0; color: Qt.alpha(theme.c.accVivid, 0) }
                        GradientStop { position: 0.3; color: theme.c.accVivid }
                        GradientStop { position: 0.5; color: theme.dark ? "#ffffff" : theme.c.cyVivid }
                        GradientStop { position: 0.7; color: theme.c.cyVivid }
                        GradientStop { position: 1; color: Qt.alpha(theme.c.cyVivid, 0) }
                    }
                }
            }
            Item {
                id: shape
                anchors.fill: parent; visible: false; layer.enabled: true
                Text { x: 10; y: 10; width: label.width; text: label.text; font: label.font; wrapMode: label.wrapMode; color: "#ffffff" }
            }
            // the letters in light, over a soft glow of the same shape
            MultiEffect {
                id: letters
                anchors.fill: parent
                source: band; autoPaddingEnabled: false
                maskEnabled: true; maskSource: shape; maskThresholdMin: 0.5; maskSpreadAtMin: 1.0
                layer.enabled: true; opacity: 1
            }
            MultiEffect { anchors.fill: parent; z: -1; source: letters; autoPaddingEnabled: false; blurEnabled: true; blur: 1; blurMax: 12; brightness: 0.2; opacity: theme.dark ? 0.9 : 0.6 }
        }
    }
}
