// The four safety confirmations before every test. Each one must be ticked on its own.
// Antivirus web protection comes first and is shown in red, because it changes encrypted results the most.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "parts"

Item {
    id: sc
    objectName: "safetyChecks"
    property var app: null
    property int step: 0
    property var report: null
    property var intercept: null
    property bool checking: false
    property string profile: ""
    property var choices: ({})
    property string scope: "main"
    property string error: ""
    anchors.fill: parent

    readonly property var steps: [
        {cat: "antivirus", red: true, glyph: "shield", title: "Turn off antivirus web protection",
         body: "Web protection in antivirus apps can open encrypted connections to inspect them. This delays encrypted DNS and can change which servers look fastest. Turn it off during the test. Turn it back on afterward.",
         confirm: "Web protection is off or not present", button: backend.windows ? "Open Windows Security" : "", page: "security",
         buttonTip: "Opens Windows Security to show which antivirus is active. Turn off web protection in that antivirus app."},
        {cat: "vpn", red: false, glyph: "vpn", title: "Disconnect from any VPN",
         body: "A VPN sends DNS and all other traffic through another network. The results would then measure the VPN's network instead of this one.",
         confirm: "No VPN is connected", button: "Open VPN settings", page: "vpn",
         buttonTip: (backend.windows ? "Opens Settings > Network & internet > VPN." : "Opens the network settings.") + " VPN apps can also have their own switch."},
        {cat: "adblock", red: false, glyph: "block", title: "Pause ad blockers and network filters",
         body: "Ad blockers and filters that work on the whole PC can answer or block DNS lookups before they reach a server. Browser extensions do not affect the test.",
         confirm: "No ad blocker or filter is running on this PC", button: backend.windows ? "Open Installed apps" : "Open the system monitor", page: backend.windows ? "apps" : "tasks",
         buttonTip: (backend.windows ? "Opens the list of installed apps." : "Shows what is running.") + " Pause a filtering app in the app itself."},
        {cat: "dnsapp", red: false, glyph: "network", title: "Close DNS apps",
         body: "A DNS app or a DNS server on this PC can answer lookups in place of the servers being tested.",
         confirm: "No DNS app is running", button: backend.windows ? "Open Installed apps" : "Open the system monitor", page: backend.windows ? "apps" : "tasks",
         buttonTip: (backend.windows ? "Opens the list of installed apps." : "Shows what is running.") + " Close a DNS app or local DNS server during the test."}
    ]
    readonly property var cur: steps[step]
    readonly property var found: report && report.by_category ? (report.by_category[cur.cat] || []) : []
    readonly property bool intercepted: intercept != null && intercept.verdict === "intercepted"

    function begin(prof, ch, sco) {
        profile = prof; choices = ch; scope = sco || "main"; step = 0; error = ""; confirmBox.on = false
        pop.open(); recheck()
    }
    // Used by the layout check to show a step without starting a test.
    function preview(n) { step = n; pop.open() }
    function dismiss() { pop.close() }
    function recheck() {
        checking = true
        app.call("safety", {}, function (ok, d) {
            checking = false
            if (ok) { report = d.report; intercept = d.intercept } else error = d
        })
    }
    function next() {
        if (step < steps.length - 1) { step += 1; confirmBox.on = false; bodyScroll.contentY = 0; return }
        checking = true
        app.call("start", {profile: profile, choices: choices, scope: scope, safety: {report: report, intercept: intercept}}, function (ok, d) {
            checking = false
            if (ok) { pop.close(); app.runStarted(d) } else error = d
        })
    }

    readonly property bool shown: pop.visible       // the window blurs behind it (Main.qml)
    Popup {
        id: pop
        modal: true
        anchors.centerIn: parent
        width: Math.min(560, sc.width - 32)
        // Never taller than the window: the explanation scrolls and the buttons stay in view.
        height: Math.min(implicitHeight, sc.height - 32)
        padding: 20
        closePolicy: Popup.CloseOnEscape
        Overlay.modal: Rectangle { color: theme.c.scrim }
        background: DialogSurface {
            radius: 12
            Rectangle { visible: sc.cur.red; anchors.fill: parent; radius: 12; color: theme.c.redBg
                        border.width: 2; border.color: theme.c.redLine }
        }
        // opens with the scrim fading and the dialog fading in from 97%; closes with a short fade
        enter: Transition {
            NumberAnimation { property: "opacity"; from: 0; to: 1; duration: motion.slow; easing.type: Easing.BezierSpline; easing.bezierCurve: motion.decel }
            NumberAnimation { property: "scale"; from: motion.on ? 0.97 : 1; to: 1; duration: motion.slow; easing.type: Easing.BezierSpline; easing.bezierCurve: motion.decel }
        }
        exit: Transition { NumberAnimation { property: "opacity"; from: 1; to: 0; duration: motion.fast } }

        contentItem: ColumnLayout {
          objectName: "safetyDialog"     // for the UI test: the dialog's own buttons, not the page's behind it
          spacing: 12
          Flickable {
            id: bodyScroll
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.preferredHeight: body.implicitHeight
            contentHeight: body.implicitHeight
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            // The body always leaves a gutter for the scroll bar, so the text never rewraps when it appears.
            ScrollBar.vertical: ScrollBar { policy: bodyScroll.contentHeight > bodyScroll.height + 1 ? ScrollBar.AlwaysOn : ScrollBar.AlwaysOff }
          ColumnLayout {
            id: body
            width: bodyScroll.width - 14
            spacing: 14
            RowLayout {
                spacing: 12
                Rectangle {
                    width: 40; height: 40; radius: 8
                    color: sc.cur.red ? theme.c.redBg : theme.c.accBg
                    Glyph { anchors.centerIn: parent; code: sc.cur.glyph; size: 20; color: sc.cur.red ? theme.c.red : theme.c.acc }
                }
                ColumnLayout {
                    spacing: 2
                    Layout.fillWidth: true
                    Text { text: "Safety check " + (sc.step + 1) + " of 4"; color: sc.cur.red ? theme.c.red : theme.c.tx3
                           font.pixelSize: Math.round(11 * theme.text); font.weight: Font.DemiBold }
                    Text { text: sc.cur.title; color: theme.c.tx; font.pixelSize: Math.round(18 * theme.text); font.weight: Font.DemiBold
                           wrapMode: Text.Wrap; Layout.fillWidth: true }
                }
            }
            Para { text: sc.cur.body }
            Rectangle {
                Layout.fillWidth: true
                implicitHeight: foundText.implicitHeight + 20
                radius: 6
                color: sc.found.length ? theme.c.ambBg : theme.c.track
                Para {
                    id: foundText
                    anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 10 }
                    text: sc.checking && sc.report == null ? "Checking this PC…"
                          : sc.found.length ? "Running on this PC: " + sc.found.join(", ") + "."
                          : "None found. Resolvent cannot detect every app. Check this yourself too."
                }
            }
            Rectangle {
                visible: sc.step === 0 && sc.intercepted
                Layout.fillWidth: true
                implicitHeight: icptText.implicitHeight + 20
                radius: 6; color: theme.c.redBg; border.color: theme.c.redLine
                Para {
                    id: icptText
                    anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 10 }
                    color: theme.c.red
                    text: "HTTPS connections are being decrypted on this PC or network. The certificate comes from "
                          + (sc.intercept && sc.intercept.issuer ? sc.intercept.issuer : "an unknown authority")
                          + ". Turn off HTTPS scanning in your antivirus, or leave the VPN or work network that does this. Then select Check again. The Continue button stays off until the check passes."
                }
            }
            BtnRow {
                Btn { visible: sc.cur.button !== ""; text: sc.cur.button; glyph: "settings"; tip: sc.cur.buttonTip; onClicked: backend.openSettings(sc.cur.page) }
                Btn { visible: sc.step === 0; text: "Check again"; glyph: "refresh"; tip: "Looks again for running security apps and HTTPS decryption"; enabled: !sc.checking; onClicked: sc.recheck() }
            }
            CheckChip {
                id: confirmBox
                Layout.fillWidth: true
                title: sc.cur.confirm
                tip: "Continue stays off until this box is selected"
                onFlip: on = !on
            }
            Para { visible: sc.error !== ""; text: sc.error; color: theme.c.red }
          }
          }
          BtnRow {
              end: true
              Btn {
                  text: sc.step < 3 ? "Continue" : sc.checking ? "Starting…" : "Start test"; accent: true
                  tip: sc.step === 0 && sc.intercepted ? "Unavailable while HTTPS connections are being decrypted" : sc.step < 3 ? "Shows check " + (sc.step + 2) + " of 4" : ""
                  enabled: confirmBox.on && !sc.checking && sc.report != null && !(sc.step === 0 && sc.intercepted)
                  onClicked: sc.next()
              }
              Btn { text: "Cancel"; tip: "Closes the checks without starting the test"; onClicked: pop.close() }
          }
        }
    }
}
