// Edit the current network: its name, whether it is mobile data, and its peak hours.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "parts"

Popup {
    id: ed
    property var app: null
    property var net: null
    property string error: ""
    property string kind: "home"
    property int peakFrom: 19
    property int peakTo: 23
    modal: true
    anchors.centerIn: parent
    width: Math.min(520 * theme.text, parent.width - 32)
    height: Math.min(implicitHeight, parent.height - 32)
    padding: 20
    closePolicy: Popup.CloseOnEscape
    Overlay.modal: Rectangle { color: theme.c.scrim }
    background: DialogSurface { radius: 12 }
    // opens with the scrim fading and the dialog fading in from 97%; closes with a short fade
    enter: Transition {
        NumberAnimation { property: "opacity"; from: 0; to: 1; duration: motion.slow; easing.type: Easing.BezierSpline; easing.bezierCurve: motion.decel }
        NumberAnimation { property: "scale"; from: motion.on ? 0.97 : 1; to: 1; duration: motion.slow; easing.type: Easing.BezierSpline; easing.bezierCurve: motion.decel }
    }
    exit: Transition { NumberAnimation { property: "opacity"; from: 1; to: 0; duration: motion.fast } }

    function hour(h) { h = h % 24; return (h % 12 === 0 ? 12 : h % 12) + (h < 12 ? " AM" : " PM") }
    function edit(n) {
        net = n; error = ""
        nameField.text = n.name; kind = n.kind
        peakFrom = n.peak_hours[0]; peakTo = n.peak_hours[1]
        // Everything selected, so typing replaces the name, with the cursor at the start (select's second
        // argument), so a long name shows its beginning rather than its end.
        open(); nameField.forceActiveFocus(); nameField.select(nameField.length, 0)
    }
    function save() {
        error = ""
        app.call("network_update", {name: nameField.text, kind: kind, peak_hours: [peakFrom, peakTo]}, function (ok, d) {
            if (!ok) { ed.error = d; return }
            var det = ed.app.detected
            ed.app.detected = {snapshot: det.snapshot, network: d, wifi: det.wifi, router: det.router}
            ed.close()
        })
    }

    contentItem: ColumnLayout {
        spacing: 12
        Flickable {
            id: scroller
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.preferredHeight: body.implicitHeight
            contentHeight: body.implicitHeight
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            // The body always leaves a gutter for the scroll bar, so the text never rewraps when it appears.
            ScrollBar.vertical: ScrollBar { policy: scroller.contentHeight > scroller.height + 1 ? ScrollBar.AlwaysOn : ScrollBar.AlwaysOff }
            ColumnLayout {
                id: body
                width: scroller.width - 14
                spacing: 12
                Heading { eyebrow: "Network"; title: "Edit network"
                          helpTitle: "What do these settings change?"
                          helpBody: "The name appears in results and comparisons. Tests on mobile data send fewer lookups per second and show the data they use. Peak hours decide which tests count as peak tests." }
                Text { text: "Name"; color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold }
                TextField {
                    id: nameField
                    Layout.fillWidth: true
                    maximumLength: 60
                    font.pixelSize: Math.round(13 * theme.text)
                    color: theme.c.tx
                    placeholderText: "Home Wi-Fi"
                    placeholderTextColor: theme.c.tx3
                    selectByMouse: true
                    background: Rectangle { radius: 4; color: theme.c.card2; border.color: nameField.activeFocus ? theme.c.acc : theme.c.stroke2; border.width: nameField.activeFocus ? 2 : 1 }
                    Accessible.name: "Network name"
                    onAccepted: ed.save()
                }
                Text { text: "Type"; color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold }
                Flow {
                    Layout.fillWidth: true
                    spacing: 8
                    CheckChip { title: "Home or office"; sub: "Standard lookup speed"; tip: "A home, office or other wired or Wi-Fi network"; on: ed.kind === "home"; onFlip: ed.kind = "home" }
                    CheckChip { title: "Mobile data"; sub: "Slower tests that show their data use"; tip: "A phone hotspot, USB tethering or a built-in mobile modem. These connections often have a data limit."; on: ed.kind === "mobile"; onFlip: ed.kind = "mobile" }
                }
                Text { text: "Peak hours: " + ed.hour(ed.peakFrom) + " to " + ed.hour(ed.peakTo)
                       color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold
                       Layout.fillWidth: true; wrapMode: Text.Wrap }
                Para { small: true; text: "The hours when the internet provider is busiest. For home internet this is usually the evening. A test that runs mostly inside these hours counts as a peak test." }
                GridLayout {
                    Layout.fillWidth: true
                    // Two pairs side by side only when both fit: label, -, hour, +.
                    columns: body.width >= 2 * (Math.ceil(144 * theme.text) + 104) + 16 ? 2 : 1
                    columnSpacing: 16; rowSpacing: 8
                    Repeater {
                        model: [{label: "Starts at", from: true}, {label: "Ends at", from: false}]
                        // Wraps when even one pair does not fit (very large text in a small window).
                        delegate: Flow {
                            required property var modelData
                            Layout.fillWidth: true
                            spacing: 8
                            Text { text: modelData.label; color: theme.c.tx2; font.pixelSize: Math.round(12 * theme.text)
                                   width: Math.ceil(64 * theme.text); height: Math.max(implicitHeight, 32); verticalAlignment: Text.AlignVCenter }
                            Btn { text: "-"; tip: "One hour earlier"
                                  onClicked: modelData.from ? ed.peakFrom = Math.max(0, ed.peakFrom - 1) : ed.peakTo = Math.max(ed.peakFrom + 1, ed.peakTo - 1) }
                            Text { text: ed.hour(modelData.from ? ed.peakFrom : ed.peakTo); color: theme.c.tx
                                   font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold
                                   horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                                   width: Math.ceil(80 * theme.text); height: Math.max(implicitHeight, 32) }
                            Btn { text: "+"; tip: "One hour later"
                                  onClicked: modelData.from ? ed.peakFrom = Math.min(ed.peakTo - 1, ed.peakFrom + 1) : ed.peakTo = Math.min(24, ed.peakTo + 1) }
                        }
                    }
                }
                Para { visible: ed.error !== ""; text: ed.error; color: theme.c.red }
            }
        }
        BtnRow {
            end: true
            Btn { text: "Save"; accent: true; enabled: nameField.text.trim() !== ""; onClicked: ed.save() }
            Btn { text: "Cancel"; onClicked: ed.close() }
        }
    }
}
