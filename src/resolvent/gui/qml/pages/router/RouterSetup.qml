// The setup in two steps. First the key of the device that answers at the address, compared by the owner. Only then the
// passwords, which go to a device with exactly that key.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../parts"

Card {
    id: rs
    required property var page
    readonly property var st: page.st
    property var keys: []
    property bool confirmed: false
    property bool busy: false
    property bool keep: true
    property string error: ""
    function say(d) { return String(d).replace(/^\w+: /, "") }
    function readKey() {
        busy = true; error = ""; keys = []; confirmed = false
        page.app.call("router_key", {host: host.text}, function (ok, d) { rs.busy = false; if (ok) rs.keys = d.fingerprints; else rs.error = rs.say(d) })
    }
    function save() {
        busy = true; error = ""
        page.app.call("router_setup", {host: host.text, fingerprints: keys, confirmed: confirmed, user: user.text, ssh_password: pw.text,
                                       adguard_user: aghUser.text, adguard_password: aghPw.text, keep: keep}, function (ok, d) {
            rs.busy = false
            if (!ok) { rs.error = rs.say(d); return }
            pw.text = ""; aghPw.text = ""
            rs.page.renew = false
            rs.page.app.setRouter(d)
        })
    }
    level: 3
    gap: 16
    component Label: Text { color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold; Layout.fillWidth: true; wrapMode: Text.Wrap }
    Heading {
        level: 3
        eyebrow: "My router"; title: rs.page.setUp ? "Enter the passwords again" : "Set up the router"
        helpTitle: "What does Resolvent do on the router?"
        helpBody: "It only reads: the SmartDNS servers, the schedule, the state of the services, and AdGuard Home's query log after a test. It changes nothing. The passwords are sent to your router only."
    }
    Label { text: "1. Router address" }
    RowLayout {
        Layout.fillWidth: true
        spacing: 8
        Field { id: host; label: "Router address"; named: false; text: rs.st.host || ""; mono: true; onAccepted: rs.readKey() }
        Btn { text: "Read the key"; glyph: "key"; enabled: !rs.busy && host.text !== ""; tip: "Asks the device at this address for its SSH key. No password is sent."; onClicked: rs.readKey() }
    }
    ColumnLayout {
        visible: rs.keys.length > 0
        Layout.fillWidth: true
        spacing: 8
        Label { text: "2. Compare the fingerprint" }
        Para { text: "This device answers at " + host.text + ". Continue only if the fingerprints are the ones of your router. Another router can use the same address." }
        Repeater {
            model: rs.keys
            delegate: Text { required property string modelData; text: modelData; font.family: theme.mono; color: theme.c.acc; font.pixelSize: Math.round(12 * theme.text)
                             Layout.fillWidth: true; wrapMode: Text.WrapAnywhere }
        }
        Para { small: true; visible: rs.keys.length > 0; text: "To see them on the router, run:" }
        TextEdit { text: "for k in /etc/dropbear/dropbear_*_host_key; do dropbearkey -y -f $k | grep Fingerprint; done"
                   readOnly: true; selectByMouse: true; font.family: theme.mono; color: theme.c.tx2; font.pixelSize: Math.round(12 * theme.text); Layout.fillWidth: true; wrapMode: TextEdit.WrapAnywhere }
        CheckChip { title: "These are the fingerprints of my router"; on: rs.confirmed; onFlip: rs.confirmed = !rs.confirmed }
    }
    ColumnLayout {
        visible: rs.confirmed
        Layout.fillWidth: true
        spacing: 8
        Label { text: "3. Passwords" }
        GridLayout {
            Layout.fillWidth: true
            columns: width > 460 * theme.text ? 2 : 1
            columnSpacing: 12; rowSpacing: 8
            Field { id: user; label: "SSH user"; text: rs.st.user || "root" }
            Field { id: pw; label: "SSH password"; secret: true }
            Field { id: aghUser; label: "AdGuard Home user"; text: rs.st.adguard_user || "admin" }
            Field { id: aghPw; label: "AdGuard Home password"; secret: true; onAccepted: rs.save() }
        }
        CheckChip { title: "Remember the passwords"; sub: backend.windows ? "In Windows Credential Manager" : "In the keyring of this desktop"; on: rs.keep; onFlip: rs.keep = !rs.keep
                    tip: "Without this, Resolvent asks for them each time you open the section after a restart" }
    }
    Notice { visible: rs.error !== ""; tone: "bad"; text: rs.error }
    BtnRow {
        Btn { visible: rs.confirmed; text: rs.busy ? "Connecting…" : "Save and connect"; glyph: "check"; accent: true
              enabled: !rs.busy && (rs.page.setUp || pw.text !== "" && aghPw.text !== ""); onClicked: rs.save() }
        Btn { visible: rs.page.renew; text: "Cancel"; onClicked: rs.page.renew = false }
    }
}
