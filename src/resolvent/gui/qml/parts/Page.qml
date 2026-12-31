// A page that scrolls: one wheel handler (Wheel.qml), a slim scroll bar, and no bounce at the ends.
import QtQuick
import QtQuick.Controls

Flickable {
    id: f
    readonly property real availableWidth: width
    property real below: 0                  // room at the end for a bar that floats over the page
    contentWidth: width
    contentHeight: contentItem.childrenRect.height + below
    boundsBehavior: Flickable.StopAtBounds
    clip: true
    // Content that got shorter (a closed fold) must not leave the page scrolled past its end.
    onContentHeightChanged: if (!moving && contentY > Math.max(0, contentHeight - height)) contentY = Math.max(0, contentHeight - height)
    ScrollBar.vertical: Bar {}
    Wheel { view: f }
}
