// A glass card. level 2 is a standard card, level 3 the one feature card of a screen (stronger rim, accent
// wash, larger padding, an outline of its own). Children stack in a column. Motifs go in `deco`, behind
// the content.
//
// Motion (none with reduced motion, and none when motion is off for the layout check):
// - Entrance. When a page or section comes into view (motion.epoch) its cards rise into place from the
//   top down, each from a little deeper than the one above. A card below the fold waits and enters when it
//   is scrolled into view. When a page shows new data it sets `revealKey` and numbers its cards with
//   `order`, and they enter again in that order.
// - Parallax. The motifs in `deco` drift against the scroll, so they seem to lie deeper than the content.
// - Light. The glass catches a highlight where the pointer is (GlassSurface.light).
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
    property int stack: 0           // sheets peeking out underneath (GlassSurface.stack)
    // fill: the column takes the card's whole height, so a child with Layout.fillHeight (a list) grows
    // with the card. Otherwise the column keeps its own height at the top of the card.
    property bool fill: false
    property int order: -1          // place in the page's entrance by data, or -1 for its place on screen
    property var revealKey: undefined
    color: "transparent"
    radius: surface.r
    Layout.fillWidth: true
    readonly property real contentHeight: body.implicitHeight + 2 * pad
    implicitHeight: contentHeight
    transform: [Translate { id: shift }, Scale { id: grow; origin.x: card.width / 2; origin.y: card.height / 2 }]

    GlassSurface {
        id: surface; anchors.fill: parent; level: card.level; tint: card.tint; stack: card.stack
        light: hover.point.position; lightOn: hover.hovered
    }
    HoverHandler { id: hover }      // only watches: clicks and hover still reach the controls on the card
    Item {
        id: decoLayer; anchors.fill: parent; clip: true    // motifs also clip to the rounded outline themselves
        transform: Translate { y: card.parallax }
    }
    ColumnLayout {
        id: body
        spacing: card.gap
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: card.pad }
        anchors.bottom: card.fill ? parent.bottom : undefined
    }

    // ---- where the card is in its scrolling page
    property Item view: null                        // the page's Flickable, found once
    property real parallax: 0
    property bool waiting: false                    // below the fold, waiting to be scrolled into view
    function findView() {
        for (var p = card.parent; p; p = p.parent)
            if (p.contentY !== undefined && p.contentItem !== undefined && p.flicking !== undefined) return p
        return null
    }
    function place() {                              // y of the card's top inside the visible part of the view
        if (!view || !view.contentItem) return 0
        return card.mapToItem(view, 0, 0).y
    }
    function inView() { var y = place(); return !view || (y < view.height - 24 && y + height > 0) }
    function track() {
        if (!view) return
        if (decoLayer.children.length > 0 && motion.on) {
            var mid = place() + height / 2 - view.height / 2
            parallax = Math.max(-18, Math.min(18, -mid * 0.06))
        } else if (parallax !== 0) parallax = 0
        if (waiting && inView()) { waiting = false; play(Math.max(0, Math.min(3, Math.floor(place() / 140)))) }
    }
    Connections {
        target: card.view
        enabled: card.view !== null && card.visible && (card.waiting || decoLayer.children.length > 0)
        function onContentYChanged() { card.track() }
        function onHeightChanged() { card.track() }
    }
    Timer {                                         // a waiting card that came into view without a scroll
        interval: 300; repeat: true                 // (a section above it closed, the window grew)
        running: card.waiting && card.visible
        onTriggered: card.track()
    }

    // ---- entrance
    function play(slot) {
        entrance.stop()
        delay.duration = Math.min(Math.max(0, slot), 6) * motion.stagger * 1.5
        rise.from = motion.travel * (1.6 + 0.35 * Math.min(Math.max(0, slot), 4))
        entrance.start()
    }
    function enter() {                              // new data: in the page's order
        if (order < 0 || !motion.on || !visible) return
        play(order)
    }
    function epochEnter() {                         // the page or section came into view
        if (!motion.on || !visible) return
        if (!view) view = findView()
        if (!inView()) { waiting = true; opacity = 0; return }
        play(order >= 0 ? order : Math.floor(Math.max(0, place()) / 140))
    }
    Connections { target: motion; function onEpochChanged() { card.epochEnter() } }
    Component.onCompleted: { view = findView(); track() }
    onRevealKeyChanged: enter()
    onVisibleChanged: if (!visible) { entrance.complete(); waiting = false; opacity = 1 }   // never left half shown
    SequentialAnimation {
        id: entrance
        PropertyAction { target: card; property: "opacity"; value: 0 }
        PropertyAction { target: grow; property: "xScale"; value: 0.965 }
        PropertyAction { target: grow; property: "yScale"; value: 0.965 }
        PauseAnimation { id: delay; duration: 0 }
        ParallelAnimation {
            NumberAnimation { target: card; property: "opacity"; to: 1; duration: motion.normal; easing.type: Easing.OutCubic }
            NumberAnimation { id: rise; target: shift; property: "y"; to: 0; duration: motion.swap
                              easing.type: Easing.OutBack; easing.overshoot: 1.1 }
            NumberAnimation { target: grow; property: "xScale"; to: 1; duration: motion.swap; easing.type: Easing.OutBack; easing.overshoot: 1.2 }
            NumberAnimation { target: grow; property: "yScale"; to: 1; duration: motion.swap; easing.type: Easing.OutBack; easing.overshoot: 1.2 }
        }
    }
}
