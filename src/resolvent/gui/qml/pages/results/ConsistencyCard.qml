// How steady each address was: the middle answer, the slow 10%, and the slowest 1% on one scale. A short
// spread means every lookup feels the same. A long tail means some pages load slowly now and then.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../parts"

Card {
    id: cc
    property var ranked: []
    readonly property var rows: ranked.filter(function (u) { return u.popular_p50 != null }).slice(0, 10)
    readonly property real max: Math.max.apply(null, rows.map(function (u) { return u.popular_p99 || u.popular_p90 || 0 }).concat([1]))
    readonly property bool narrow: width < 640 * theme.text
    Layout.fillWidth: true
    visible: rows.length > 0
    Heading { eyebrow: "Variation"; title: "Consistency"
              helpTitle: "How do I read this chart?"
              helpBody: "Each row shows lookups of common domains on one server. The dot is the median lookup time, the bar reaches the slowest 10%, and the thin line reaches the slowest 1%. A shorter bar and line mean more consistent lookup times." }
    Repeater {
        model: cc.rows
        delegate: GridLayout {
            required property var modelData
            Layout.fillWidth: true
            columns: cc.narrow ? 1 : 3
            columnSpacing: 10; rowSpacing: 2
            Clip { text: modelData.label; color: theme.c.tx; font.pixelSize: Math.round(12 * theme.text)
                   Layout.fillWidth: cc.narrow; Layout.preferredWidth: cc.narrow ? -1 : Math.min(320 * theme.text, cc.width * 0.38) }
            Item {
                id: lane
                Layout.fillWidth: true; Layout.preferredHeight: 16
                HoverHandler { id: lh }
                ToolTip.visible: lh.hovered; ToolTip.delay: 300
                ToolTip.text: "Median " + modelData.popular_p50.toFixed(1) + " ms. Slowest 10% from " + (modelData.popular_p90 || 0).toFixed(1)
                              + " ms, slowest 1% from " + (modelData.popular_p99 || 0).toFixed(1) + " ms."
                Rectangle { anchors.verticalCenter: parent.verticalCenter; width: parent.width; height: 2; color: theme.c.track }
                Rectangle { anchors.verticalCenter: parent.verticalCenter; height: 1; color: theme.c.tx3
                            x: lane.width * modelData.popular_p90 / cc.max; width: Math.max(0, lane.width * ((modelData.popular_p99 || modelData.popular_p90) - modelData.popular_p90) / cc.max) }
                Rectangle { anchors.verticalCenter: parent.verticalCenter; height: 8; radius: 4; color: theme.c.accBg; border.color: theme.c.acc
                            x: lane.width * modelData.popular_p50 / cc.max; width: Math.max(2, lane.width * (modelData.popular_p90 - modelData.popular_p50) / cc.max) }
                Rectangle { anchors.verticalCenter: parent.verticalCenter; width: 10; height: 10; radius: 5; color: theme.c.acc; border.color: theme.c.solid; border.width: 2
                            x: lane.width * modelData.popular_p50 / cc.max - 5 }
            }
            Text { text: modelData.popular_p50.toFixed(0) + " / " + (modelData.popular_p90 || 0).toFixed(0) + " / " + (modelData.popular_p99 || 0).toFixed(0) + " ms"
                   color: theme.c.tx2; font.pixelSize: Math.round(12 * theme.text); Layout.preferredWidth: Math.max(Math.ceil(110 * theme.text), implicitWidth); horizontalAlignment: Text.AlignRight }
        }
    }
}
