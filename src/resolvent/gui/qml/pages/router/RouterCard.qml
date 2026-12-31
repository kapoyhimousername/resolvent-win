// The router's state above its test: is it ready, which servers SmartDNS uses, and what its schedule holds for the next
// 24 hours, with the planned test drawn on the same line.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../parts"

Card {
    id: rc
    required property var page
    readonly property var st: page.st
    readonly property var facts: st.facts
    readonly property var tones: ({ok: theme.c.grn, info: theme.c.acc, stop: theme.c.red})
    property string modemError: ""
    property bool forget: false
    gap: 14
    Heading {
        eyebrow: "My router"; title: rc.facts ? rc.facts.model.replace("GL.iNet ", "") : "Router"
        helpTitle: "How is the router tested?"
        helpBody: "Resolvent measures AdGuard Home on port 53, SmartDNS on its own port, and each server that SmartDNS uses. It then works out how fast SmartDNS is with these servers together, with one replaced, with one more and with one fewer. Only IPv4 lookups are sent, because the router answers the others itself. Domains that AdGuard Home blocks count neither as failures nor toward speed."
    }
    Flow {
        Layout.fillWidth: true; spacing: 8
        Tag { visible: !!rc.facts; tone: "mute"; text: rc.facts ? rc.facts.system : "" }
        Tag { visible: !!rc.facts && rc.facts.adguard !== ""; tone: "mute"; text: rc.facts ? "AdGuard Home " + rc.facts.adguard : "" }
        Tag { visible: !!rc.facts && rc.facts.smartdns !== ""; tone: "mute"; text: rc.facts ? "SmartDNS " + rc.facts.smartdns : "" }
        Tag { visible: !!rc.facts && Number(rc.facts.download) > 0; tone: "mute"; text: rc.facts ? "Limit " + Math.round(rc.facts.download / 1000) + " / " + Math.round(rc.facts.upload / 1000) + " Mbps" : "" }
    }
    ColumnLayout {
        Layout.fillWidth: true; spacing: 6
        RowLayout {
            visible: rc.page.checking; spacing: 10
            BusyIndicator { implicitWidth: 22; implicitHeight: 22; running: visible }
            Text { text: "Checking the router…"; color: theme.c.tx2; font.pixelSize: Math.round(13 * theme.text) }
        }
        Repeater {
            model: rc.page.checking ? [] : rc.st.findings || []
            delegate: RowLayout {
                required property var modelData
                Layout.fillWidth: true; spacing: 10
                Glyph { code: modelData.level === "ok" ? "check" : modelData.level === "stop" ? "warn" : "info"; size: 16; color: rc.tones[modelData.level]; Layout.alignment: Qt.AlignTop }
                Text { text: modelData.text; color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text); Layout.fillWidth: true; wrapMode: Text.Wrap }
            }
        }
        Text { visible: rc.page.error !== ""; text: rc.page.error; color: theme.c.red; font.pixelSize: Math.round(13 * theme.text); Layout.fillWidth: true; wrapMode: Text.Wrap }
        Para { visible: !!rc.st.note; small: true; text: rc.st.note || "" }
    }
    // ---------------------------------------------------------------- the next 24 hours
    ColumnLayout {
        Layout.fillWidth: true; spacing: 6
        Text { text: "Next 24 hours"; color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold }
        DayStrip {
            Layout.fillWidth: true
            events: rc.st.schedule || []
            length: rc.testPage.est ? rc.testPage.est.total_s : 0
        }
    }
    property var testPage: ({est: null})
    Component.onCompleted: { for (var p = rc.parent; p; p = p.parent) if (p.objectName === "routerTestPage") { rc.testPage = p; break } }
    ColumnLayout {
        Layout.fillWidth: true; spacing: 0
        Fold {
            first: true
            glyph: "server"; title: "SmartDNS servers"
            now: rc.facts ? rc.facts.upstreams.length + " in use" : ""
            Repeater {
                model: rc.facts ? rc.facts.upstreams : []
                delegate: RowLayout {
                    required property var modelData
                    Layout.fillWidth: true; spacing: 12
                    Text { text: modelData.name.replace(/_/g, " "); color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold; Layout.preferredWidth: 150 * theme.text; elide: Text.ElideRight }
                    Text { text: modelData.ip + "  " + modelData.host; color: theme.c.tx2; font.family: theme.mono; font.pixelSize: Math.round(12 * theme.text); Layout.fillWidth: true; wrapMode: Text.WrapAnywhere }
                }
            }
        }
        Fold {
            glyph: "power"; title: "Modem power cut"
            now: rc.st.modem && rc.st.modem[0] ? rc.st.modem[0] + " to " + rc.st.modem[1] + ", every day" : "None"
            helpTitle: "Why is this needed?"
            helpBody: "A smart plug cuts the power of the modem, and the router's schedule does not show it. A test waits during this time. When the internet needs longer to come back, the test keeps waiting."
            RowLayout {
                Layout.fillWidth: true; spacing: 8
                Field { id: from; label: "From"; text: rc.st.modem ? rc.st.modem[0] : ""; mono: true; Layout.maximumWidth: 110 * theme.text }
                Field { id: to; label: "To"; text: rc.st.modem ? rc.st.modem[1] : ""; mono: true; Layout.maximumWidth: 110 * theme.text }
                Btn { text: "Save"; glyph: "save"; Layout.alignment: Qt.AlignBottom
                      onClicked: rc.page.app.call("router_modem", {window: [from.text, to.text]}, function (ok, d) { rc.modemError = ok ? "" : String(d).replace(/^\w+: /, ""); if (ok) rc.page.app.setRouter(d) }) }
            }
            Text { visible: rc.modemError !== ""; text: rc.modemError; color: theme.c.red; font.pixelSize: Math.round(12 * theme.text); Layout.fillWidth: true; wrapMode: Text.Wrap }
            Para { small: true; text: "Write times on the 24-hour clock, for example 4:28. Leave both empty when there is no power cut." }
        }
        Fold {
            glyph: "key"; title: "Access"
            now: rc.st.ask_password ? "A password was refused" : rc.st.kept ? "Passwords remembered" : "Passwords until Resolvent closes"
            warn: !!rc.st.ask_password
            Para { small: true; text: "Key of the router: " + (rc.st.fingerprints || []).join(", ") }
            BtnRow {
                Btn { text: "Enter passwords again"; glyph: "key"; onClicked: rc.page.renew = true }
                Btn { text: rc.forget ? "Yes, lock and forget" : "Lock and forget"; glyph: "lock"
                      tip: "Closes this section and deletes the passwords, the key and the setup. Your lists and choices for this network stay on this PC."
                      onClicked: { if (!rc.forget) { rc.forget = true; return }
                                   rc.forget = false; rc.page.app.call("router_forget", {}, function (ok, d) { if (ok) rc.page.app.setRouter(d) }) } }
                Btn { visible: rc.forget; text: "Keep"; onClicked: rc.forget = false }
            }
        }
    }
    BtnRow { Btn { text: "Check again"; glyph: "refresh"; enabled: !rc.page.checking; tip: "Reads the router's settings and state again"; onClicked: rc.page.check() } }
}
