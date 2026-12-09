// Add a resolver of your own, change one you added, or start from a copy of a built-in one.
// Servers are written one per line, the way AdGuard Home and most DNS tools take them. Every line is
// explained as you type, or refused with the reason, and Save stays off until every line can be tested.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "parts"

Popup {
    id: ed
    objectName: "resolverEditor"
    property var app: null
    property string error: ""
    property string editingId: ""
    property string filtering: "none"
    property var original: []         // the endpoints before this edit, to keep their 'optional' marks
    property var checked: ({lines: [], pins: [], errors: 0, servers: 0, protocols: []})
    property var probe: null          // the reply of server_check
    property bool probing: false
    property bool showExamples: false
    signal saved()
    modal: true
    anchors.centerIn: parent
    width: Math.min(720 * theme.text, parent.width - 32)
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

    readonly property var protoNames: ({udp: "UDP", tcp: "TCP", dot: "DoT", doh: "DoH", doh3: "DoH3", doq: "DoQ"})
    readonly property var examples: [
        {line: "94.140.14.140", words: "Unencrypted DNS over UDP and TCP on port 53. Every unencrypted DNS server must support both (RFC 7766), so an address alone tests both."},
        {line: "2a10:50c0::1:ff", words: "The same, for an IPv6 address."},
        {line: "94.140.14.140:5353", words: "Unencrypted DNS on another port."},
        {line: "[2a10:50c0::1:ff]:5353", words: "An IPv6 address with a port goes in square brackets."},
        {line: "udp://94.140.14.140", words: "Unencrypted DNS over UDP only. Write tcp:// for TCP only."},
        {line: "tls://dns.adguard-dns.com", words: "DNS over TLS (DoT) on port 853. Encrypted DNS needs the server's hostname, because the server's certificate is checked against it."},
        {line: "https://dns.adguard-dns.com/dns-query", words: "DNS over HTTPS (DoH) on port 443. Copy the full URL, including the path, exactly as the DNS provider publishes it."},
        {line: "h3://dns.adguard-dns.com/dns-query", words: "DNS over HTTPS on HTTP/3 only (DoH3)."},
        {line: "quic://dns.adguard-dns.com", words: "DNS over QUIC (DoQ) on port 853."},
        {line: "sdns://...", words: "A DNS stamp for unencrypted DNS, DoT, DoH or DoQ, as used in dnscrypt-proxy lists. DNSCrypt stamps cannot be tested."},
        {line: "# a note", words: "A line that starts with # is a note. Blank lines are ignored too."}
    ]

    function slug(t) { return t.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 40) || "my-resolver" }
    // r: a resolver to change (mine), or to copy (copy: true), or null for a new one.
    function begin(r, copy) {
        error = ""; probe = null; probing = false; showExamples = false
        editingId = r && !copy ? r.id : ""
        nameField.text = r ? (copy ? r.name + " (my copy)" : r.name) : ""
        operatorField.text = r ? r.operator : ""
        filtering = r ? r.filtering : "none"
        original = r ? (r.endpoint || []) : []
        var t = r ? backend.fromEndpoints(original) : {lines: "", pins: ""}
        linesBox.text = t.lines; pinsBox.text = t.pins
        recheck()
        open(); nameField.forceActiveFocus()
    }
    function recheck() { checked = backend.checkAddresses(linesBox.text, pinsBox.text) }
    function lineRows() {
        return checked.lines.filter(function (l) { return l.kind === "server" }).map(function (l) {
            return {number: l.number, text: l.text, ok: l.error === "", words: l.error || l.explain, note: ""}
        })
    }
    function pinRows() {
        return checked.pins.filter(function (p) { return p.host !== "" || p.error !== "" }).map(function (p) {
            return {number: p.number, text: p.text, ok: p.error === "", note: p.note,
                    words: p.error || ("Connects to " + p.ips.join(", ") + " for " + p.host + " without looking up the hostname first.")}
        })
    }
    function addLine(t) {
        var cur = linesBox.text.replace(/\s+$/, "")
        linesBox.text = (cur ? cur + "\n" : "") + t
    }
    // After a server check: add a line for each protocol that answered and is not in the box yet.
    function addAnswered() {
        if (!probe) return
        var have = checked.protocols
        var host = probe.host, ip = probe.ip, path = probe.path || "/dns-query"
        probe.results.forEach(function (r) {
            if (!r.ok || have.indexOf(r.protocol) >= 0) return
            var hp = ip.indexOf(":") >= 0 ? "[" + ip + "]" : ip
            var line = {udp: "udp://" + hp, tcp: "tcp://" + hp, dot: "tls://" + host, doh: "https://" + host + path,
                        doh3: "h3://" + host + path, doq: "quic://" + host}[r.protocol]
            addLine(line)
        })
    }
    function check() {
        probing = true; probe = null
        app.call("server_check", {text: linesBox.text + "\n", family: "ipv4"}, function (ok, d) {
            ed.probing = false
            if (ok) ed.probe = d; else ed.error = d
        })
    }
    function build() {
        return {id: editingId || slug(nameField.text), name: nameField.text.trim(),
                operator: operatorField.text.trim() || nameField.text.trim(),
                kind: "public", filtering: filtering, "default": false,
                endpoint: backend.toEndpoints(linesBox.text, pinsBox.text, original)}
    }
    function save() {
        error = ""
        app.call("resolver_save", {resolver: build(), "new": editingId === ""}, function (ok, d) {
            if (!ok) { ed.error = d; return }
            ed.app.catalog = d
            ed.saved()
            ed.close()
        })
    }
    readonly property bool canSave: nameField.text.trim() !== "" && checked.errors === 0 && checked.servers > 0

    component Label: Text { color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold
                            Layout.fillWidth: true; wrapMode: Text.Wrap }
    component Field: TextField {
        Layout.fillWidth: true
        font.pixelSize: Math.round(13 * theme.text)
        color: theme.c.tx
        placeholderTextColor: theme.c.tx3
        selectByMouse: true
        background: Rectangle { radius: 4; color: theme.c.card2; border.color: parent.activeFocus ? theme.c.acc : theme.c.stroke2; border.width: parent.activeFocus ? 2 : 1 }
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
                spacing: 10
                Heading { eyebrow: "Resolver"; title: ed.editingId ? "Edit resolver" : "Add resolver"
                          helpTitle: "How do I write a server?"
                          helpBody: "Write each server on its own line. Unencrypted DNS needs an IP address. DNS over TLS, HTTPS, HTTP/3 and QUIC need the server's hostname, because its certificate is checked against that name. Select Check supported protocols to see which protocols a server answers. Added resolvers are tested like the built-in ones." }
                Label { text: "Name" }
                Field { id: nameField; maximumLength: 60; placeholderText: "PLDT DNS"; Accessible.name: "Resolver name" }
                Label { text: "DNS provider" }
                Field { id: operatorField; maximumLength: 60; placeholderText: "PLDT"; Accessible.name: "DNS provider" }
                Para { small: true; text: "Give resolvers from the same DNS provider the same name here. Resolvent checks their servers together to detect a shared cache." }

                RowLayout {
                    Layout.fillWidth: true
                    Label { text: "Servers, one per line" }
                    Btn { text: ed.showExamples ? "Hide examples" : "Show examples"; glyph: "\uE946"
                          tip: ed.showExamples ? "" : "Every accepted format, with what each one tests"; onClicked: ed.showExamples = !ed.showExamples }
                }
                Rectangle {
                    visible: ed.showExamples
                    Layout.fillWidth: true
                    implicitHeight: exCol.implicitHeight + 24
                    radius: 6; color: theme.c.card2; border.color: theme.c.stroke
                    ColumnLayout {
                        id: exCol
                        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 12 }
                        spacing: 8
                        Para { small: true; text: "Select an example to add it to the list below, then replace the address with your server's." }
                        Repeater {
                            model: ed.examples
                            delegate: AbstractButton {
                                id: ex
                                required property var modelData
                                Layout.fillWidth: true
                                implicitHeight: exText.implicitHeight + 8
                                hoverEnabled: true
                                focusPolicy: Qt.StrongFocus
                                Accessible.name: "Add example " + modelData.line
                                ToolTip.visible: hovered; ToolTip.delay: 500; ToolTip.text: "Adds this line to the server list"
                                enabled: modelData.line !== "sdns://..."
                                onClicked: ed.addLine(modelData.line)
                                background: Rectangle { radius: 4; color: ex.hovered ? theme.c.accBg : "transparent"; FocusRing { control: ex; round: 4 } }
                                contentItem: Text {
                                    id: exText
                                    textFormat: Text.StyledText
                                    wrapMode: Text.Wrap
                                    color: theme.c.tx2
                                    font.pixelSize: Math.round(12 * theme.text)
                                    text: "<font face='Consolas' color='" + theme.c.acc + "'>" + ex.modelData.line.replace(/&/g, "&amp;").replace(/</g, "&lt;")
                                          + "</font>&nbsp;&nbsp;" + ex.modelData.words.replace(/&/g, "&amp;").replace(/</g, "&lt;")
                                }
                            }
                        }
                    }
                }
                TextBox {
                    id: linesBox
                    label: "Servers, one per line"
                    rows: 5
                    placeholder: "94.140.14.140\ntls://dns.adguard-dns.com\nhttps://dns.adguard-dns.com/dns-query"
                    bad: ed.checked.lines.some(function (l) { return l.error !== "" })
                    onEdited: { ed.recheck(); ed.probe = null }
                }
                LineChecks { rows: ed.lineRows() }
                Para { visible: ed.checked.servers > 0; small: true
                       text: "Protocols to test: " + ed.checked.protocols.map(function (p) { return ed.protoNames[p] }).join(", ") + "." }

                Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: guide.implicitHeight + 24
                    radius: 6; color: theme.c.accBg; border.color: theme.c.stroke
                    ColumnLayout {
                        id: guide
                        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 12 }
                        spacing: 6
                        Text { text: "Which protocols should I add?"; color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text)
                               font.weight: Font.DemiBold; Layout.fillWidth: true; wrapMode: Text.Wrap }
                        Para { small: true; text: "Only the protocols the server supports, and the address alone does not show which those are. 1.1.1.1 answers all 6, while many servers answer only unencrypted DNS. The DNS provider's website usually lists its DoT, DoH and DoQ addresses. If it does not, write the address or hostname and select Check supported protocols." }
                        BtnRow {
                            Btn { text: ed.probing ? "Checking 6 protocols…" : "Check supported protocols"; glyph: "\uE721"
                                  enabled: !ed.probing && ed.checked.servers > 0 && ed.checked.errors === 0
                                  tip: "Sends 1 lookup over UDP, TCP, DoT, DoH, DoH3 and DoQ to the first server in the list. Takes up to 10 seconds."
                                  onClicked: ed.check() }
                            Btn { visible: !!ed.probe && ed.probe.results.some(function (r) { return r.ok && ed.checked.protocols.indexOf(r.protocol) < 0 })
                                  text: "Add protocols that answered"; glyph: "\uE710"; tip: "Adds a line for each protocol that answered and is not in the list yet"
                                  onClicked: ed.addAnswered() }
                        }
                        BusyIndicator { visible: ed.probing; running: visible; Layout.preferredHeight: 28; Layout.preferredWidth: 28 }
                        Repeater {
                            model: ed.probe ? ed.probe.results : []
                            delegate: RowLayout {
                                required property var modelData
                                Layout.fillWidth: true
                                spacing: 8
                                Glyph { code: modelData.ok ? "\uE73E" : modelData.skipped ? "\uE946" : "\uE711"; size: 12
                                        color: modelData.ok ? theme.c.grn : modelData.skipped ? theme.c.tx3 : theme.c.red
                                        Layout.alignment: Qt.AlignTop; Layout.topMargin: 3 }
                                Text { Layout.fillWidth: true; wrapMode: Text.Wrap; color: theme.c.tx2; font.pixelSize: Math.round(12 * theme.text)
                                       text: ed.protoNames[modelData.protocol] + ": " + (modelData.ok ? "Answered in " + Math.round(modelData.ms) + " ms"
                                             : (modelData.skipped ? "Not checked. " : "Not available. ") + modelData.detail) }
                            }
                        }
                        Repeater {
                            model: ed.probe ? ed.probe.notes : []
                            delegate: Para { required property var modelData; small: true; text: modelData }
                        }
                    }
                }

                Label { text: "Bootstrap addresses (optional)" }
                Para { small: true; text: "IP addresses to use for an encrypted server's hostname, so the test does not depend on another DNS lookup first. Write the hostname, then its addresses, as the built-in resolvers do. For example: dns.quad9.net 9.9.9.9 149.112.112.112" }
                TextBox {
                    id: pinsBox
                    label: "Bootstrap addresses"
                    rows: 2
                    placeholder: "dns.adguard-dns.com 94.140.14.14 94.140.15.15"
                    bad: ed.checked.pins.some(function (p) { return p.error !== "" })
                    onEdited: ed.recheck()
                }
                LineChecks { rows: ed.pinRows() }

                Label { text: "Filtering" }
                Flow {
                    Layout.fillWidth: true
                    spacing: 8
                    Repeater {
                        model: [{id: "none", name: "None", tip: "Answers every domain as it is"}, {id: "security", name: "Blocks malware", tip: "Blocks domains of known malware and phishing sites"},
                                {id: "family", name: "Family filter", tip: "Also blocks adult sites"}, {id: "ads", name: "Blocks ads", tip: "Blocks domains of ad and tracking servers"}]
                        delegate: CheckChip {
                            required property var modelData
                            title: modelData.name
                            tip: modelData.tip
                            on: ed.filtering === modelData.id
                            onFlip: ed.filtering = modelData.id
                        }
                    }
                }
                Para { visible: ed.error !== ""; text: ed.error; color: theme.c.red }
            }
        }
        Para { visible: !ed.canSave; small: true; color: theme.c.tx3
               text: nameField.text.trim() === "" ? "Enter a name to save the resolver."
                     : ed.checked.errors > 0 ? ed.checked.errors + (ed.checked.errors === 1 ? " line needs" : " lines need") + " a fix before saving. They are marked in red."
                     : "Add at least 1 server to save the resolver." }
        BtnRow {
            end: true
            Btn { text: ed.editingId ? "Save" : "Add resolver"; accent: true
                  enabled: ed.canSave
                  onClicked: ed.save() }
            Btn { text: "Cancel"; onClicked: ed.close() }
        }
    }
}
