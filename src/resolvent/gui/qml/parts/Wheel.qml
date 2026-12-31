// The mouse wheel for one scrolling area. Every wheel step adds to a target, and the content glides there. Qt's own
// handling restarts at each step and forgets what was left of the one before (QTBUG-129948), so fast turns
// lost distance. A touchpad moves the content directly, because the system already smooths it.
import QtQuick

WheelHandler {
    id: w
    required property Flickable view
    property real step: 96                  // px for one notch of the wheel
    readonly property real top: view.originY
    readonly property real bottom: view.originY + Math.max(0, view.contentHeight - view.height)
    property real goal: 0
    target: null
    orientation: Qt.Vertical
    acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
    function clamp(y) { return Math.max(top, Math.min(bottom, y)) }
    function by(px, glide) {                // positive: down the page
        if (bottom <= top) return
        view.cancelFlick()
        goal = clamp((run.running ? goal : view.contentY) + px)
        run.stop()
        if (!glide || !motion.on) { view.contentY = goal; return }
        run.from = view.contentY; run.to = goal
        run.start()
    }
    onWheel: function (ev) {
        if (ev.pixelDelta.y !== 0) by(-ev.pixelDelta.y, false)
        else by(-ev.angleDelta.y / 120 * step, Math.abs(ev.angleDelta.y) >= 60)
    }
    property NumberAnimation run: NumberAnimation { target: w.view; property: "contentY"; duration: 280; easing.type: Easing.OutQuad }
}
