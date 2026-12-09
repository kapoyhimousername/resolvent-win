// The transition when a page, a section or a view changes. Give it the item that holds them (`target`)
// and the index of the one shown. The new one slides in from the side it lies on (later in the order: from
// below or the right, earlier: from above or the left), grows from 98% and comes into focus from a light
// blur, with a slight overshoot at the end. The cards on it then enter from the top down (motion.bump).
// With reduced motion only a short fade is left. The blur is drawn only while the transition runs, so text
// is never shown through a texture when it is still.
import QtQuick
import QtQuick.Effects

Item {                                  // an Item only so it can ask which renderer draws the window
    id: sw
    visible: false                      // takes no place in a layout
    property Item target: null
    property int index: -1
    property bool vertical: true        // pages: up and down, like the sidebar. Sections and views: sideways.
    property real blurAmount: 0
    property int last: -1
    readonly property Translate shift: Translate {}
    readonly property Component effect: Component {
        MultiEffect { blurEnabled: true; blur: sw.blurAmount; blurMax: 24; autoPaddingEnabled: false }
    }
    property bool ready: false

    function start() {
        if (!target) return
        var dir = last < 0 ? 0 : index > last ? 1 : index < last ? -1 : 0
        last = index
        if (dir === 0) return
        motion.bump()
        anim.stop(); fade.stop()
        if (!motion.on) {                       // reduced: a fade only
            if (motion.fast > 0) fade.restart()
            return
        }
        var d = motion.depth * dir
        shift.x = vertical ? 0 : d
        shift.y = vertical ? d : 0
        // the blur needs the graphics card: the software renderer leaves it out
        if (GraphicsInfo.api !== GraphicsInfo.Software) {
            target.layer.effect = effect
            target.layer.enabled = true
            blurAmount = 0.55
        }
        target.opacity = 0
        target.scale = 0.98
        anim.restart()
    }
    function settle() {
        target.layer.enabled = false
        blurAmount = 0
        shift.x = 0; shift.y = 0
        target.opacity = 1; target.scale = 1
    }
    onIndexChanged: if (ready) start()
    Component.onCompleted: {
        if (target) { target.transform = [shift]; target.transformOrigin = Item.Top }
        last = index
        ready = true
    }

    readonly property ParallelAnimation anim: ParallelAnimation {
        onStopped: sw.settle()
        NumberAnimation { target: sw.target; property: "opacity"; to: 1; duration: motion.swap * 0.55; easing.type: Easing.OutCubic }
        NumberAnimation { target: sw.shift; property: sw.vertical ? "y" : "x"; to: 0; duration: motion.swap
                          easing.type: Easing.OutBack; easing.overshoot: 0.9 }
        NumberAnimation { target: sw.target; property: "scale"; to: 1; duration: motion.swap; easing.type: Easing.OutCubic }
        NumberAnimation { target: sw; property: "blurAmount"; to: 0; duration: motion.swap * 0.7; easing.type: Easing.OutCubic }
    }
    readonly property NumberAnimation fade: NumberAnimation {
        target: sw.target; property: "opacity"; from: 0; to: 1; duration: motion.fast
    }
}
