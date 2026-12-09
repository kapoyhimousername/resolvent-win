// A glass card. level 2 is a standard card, level 3 the one feature card of a screen (stronger rim, accent
// wash, larger padding). Children stack in a column. Motifs go in `deco`, behind the content.
// Entrance: when the page shows new data it sets `revealKey` (for example the test's id) and numbers its
// cards with `order`; the card then fades in and rises 12 px, 40 ms after the one before. Sorting, filtering
// and page switches keep the key, so they never replay the entrance.
import QtQuick
import QtQuick.Layouts

Rectangle {                         // a Rectangle on purpose: the layout check measures content against it
    id: card
    default property alias content: body.data
    property alias deco: decoLayer.data
    property int level: 2
    property int pad: level >= 3 ? 24 : 20
    property int gap: 12
    property color tint: "transparent"
    // fill: the column takes the card's whole height, so a child with Layout.fillHeight (a list) grows
    // with the card. Otherwise the column keeps its own height at the top of the card.
    property bool fill: false
    property int order: -1          // place in the page's entrance, or -1 for none
    property var revealKey: undefined
    color: "transparent"
    radius: surface.r
    Layout.fillWidth: true
    readonly property real contentHeight: body.implicitHeight + 2 * pad
    implicitHeight: contentHeight
    transform: Translate { id: shift }

    GlassSurface { id: surface; anchors.fill: parent; level: card.level; tint: card.tint }
    Item { id: decoLayer; anchors.fill: parent; clip: true }   // motifs also clip to the rounded outline themselves
    ColumnLayout {
        id: body
        spacing: card.gap
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: card.pad }
        anchors.bottom: card.fill ? parent.bottom : undefined
    }

    function enter() { if (order >= 0 && motion.on && visible) entrance.restart() }
    onRevealKeyChanged: enter()
    onVisibleChanged: if (!visible && entrance.running) entrance.complete()   // never leave a card half shown
    SequentialAnimation {
        id: entrance
        PropertyAction { target: card; property: "opacity"; value: 0 }
        PropertyAction { target: shift; property: "y"; value: motion.travel }
        PauseAnimation { duration: Math.min(Math.max(0, card.order), 6) * motion.stagger }
        ParallelAnimation {
            NumberAnimation { target: card; property: "opacity"; to: 1; duration: motion.normal }
            NumberAnimation { target: shift; property: "y"; to: 0; duration: motion.slow
                              easing.type: Easing.BezierSpline; easing.bezierCurve: motion.decelMax }
        }
    }
}
