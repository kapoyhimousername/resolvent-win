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
    implicitWidth: label.implicitWidth; implicitHeight: label.implicitHeight
    property real at: -0.4
    readonly property bool lit: sweep.running && GraphicsInfo.api !== GraphicsInfo.Software
    onRunChanged: if (run && motion.on) sweep.restart(); else sweep.stop()
    SequentialAnimation {
        id: sweep
        loops: 3
        NumberAnimation { target: sh; property: "at"; from: -0.4; to: 1.4; duration: 1500; easing.type: Easing.InOutSine }
        PauseAnimation { duration: 600 }
    }
    Text { id: label; width: parent.width; text: sh.text; color: sh.color; font.pixelSize: Math.round(sh.size * theme.text); font.weight: sh.weight; wrapMode: Text.Wrap }
    Loader {
        anchors.fill: parent
        active: sh.lit
        sourceComponent: Item {
            Item {
                id: band
                anchors.fill: parent; visible: false; layer.enabled: true
                Rectangle {
                    width: Math.max(40, label.contentWidth * 0.5); height: parent.height
                    x: sh.at * label.contentWidth - width / 2
                    gradient: Gradient {
                        orientation: Gradient.Horizontal
                        GradientStop { position: 0; color: "transparent" }
                        GradientStop { position: 0.5; color: theme.dark ? "#ffffff" : theme.c.accVivid }
                        GradientStop { position: 1; color: "transparent" }
                    }
                }
            }
            Text { id: shape; anchors.fill: parent; visible: false; layer.enabled: true; text: label.text; font: label.font; wrapMode: label.wrapMode; color: "#ffffff" }
            MultiEffect { anchors.fill: parent; source: band; maskEnabled: true; maskSource: shape; autoPaddingEnabled: false }
        }
    }
}
