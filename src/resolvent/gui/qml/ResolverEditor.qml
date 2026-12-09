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
    background: Rectangle { radius: 8; color: theme.c.solid; border.color: theme.c.stroke2 }

    readonly property var protoNames: ({udp: "UDP", tcp: "TCP", dot: "DoT", doh: "DoH", doh3: "DoH3", doq: "DoQ"})
    readonly property var examples: [
        {line: "94.140.14.140", words: "Plain DNS over UDP and TCP on port 53. Every plain DNS server takes both (RFC 7766), so an address alone tests both."},
        {line: "2a10:50c0::1:ff", words: "The same for an IPv6 address."},
        {line: "94.140.14.140:5353", words: "Plain DNS on another port."},
        {line: "[2a10:50c0::1:ff]:5353", words: "An IPv6 address with a port goes in square brackets."},
        {line: "udp://94.140.14.140", words: "Plain DNS over UDP only. tcp:// is TCP only."},
        {line: "tls://dns.adguard-dns.com", words: "DNS over TLS (DoT), port 853. Encrypted DNS needs the server's name, the one on its certificate."},
        {line: "https://dns.adguard-dns.com/dns-query", words: "DNS over HTTPS (DoH), port 443. The path after the name is part of the address: copy it as the provider gives it."},
        {line: "h3://dns.adguard-dns.com/dns-query", words: "DNS over HTTPS over HTTP/3 only (DoH3)."},
        {line: "quic://dns.adguard-dns.com", words: "DNS over QUIC (DoQ), port 853."},
        {line: "sdns://...", words: "A DNS stamp for plain DNS, DoT, DoH or DoQ, as dnscrypt-proxy lists use. DNSCrypt stamps are not tested."},
        {line: "# a note", words: "A line starting with # is a note. Blank lines are ignored too."}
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
                    words: p.error || ("Connect to " + p.ips.join(", ") + " for " + p.host + ", without looking the name up first.")}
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
                Heading { eyebrow: "Your resolvers"; title: ed.editingId ? "Change your resolver" : "Add a resolver"
                          helpBody: "Resolvent tests your resolver like the built-in ones. Write each server on its own line. Plain DNS needs an address. DoT, DoH, DoH3 and DoQ need the server's name, the one on its certificate. Use Check what this server supports to see which protocols answer." }
                Label { text: "Name" }
                Field { id: nameField; maximumLength: 60; placeholderText: "For example: My ISP's DNS"; Accessible.name: "Resolver name" }
                Label { text: "Company or operator" }
                Field { id: operatorField; maximumLength: 60; placeholderText: "For example: PLDT"; Accessible.name: "Operator" }
                Para { small: true; text: "Addresses of one operator are checked together for a shared cache, so give your resolvers of one company the same operator name." }

                RowLayout {
                    Layout.fillWidth: true
                    Label { text: "Servers, one per line" }
                    Btn { text: ed.showExamples ? "Hide the examples" : "Show the examples"; glyph: "\uE946"
                          tip: "Every way a server can be written, with what it means"; onClicked: ed.showExamples = !ed.showExamples }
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
                        Para { small: true; text: "Click an example to add it below, then change it to your server." }
                        Repeater {
                            model: ed.examples
                            delegate: AbstractButton {
                                id: ex
                                required property var modelData
                                Layout.fillWidth: true
                                implicitHeight: exText.implicitHeight + 8
                                hoverEnabled: true
                                focusPolicy: Qt.StrongFocus
                                Accessible.name: "Add the example " + modelData.line
                                ToolTip.visible: hovered; ToolTip.delay: 500; ToolTip.text: "Add this line to the servers"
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
                        Para { small: true; text: "Only the ones the server offers. An address cannot tell you: 1.1.1.1 answers all six, many servers answer only plain DNS. Your provider's page usually lists the DoT, DoH or DoQ addresses. If it does not, write the address or the name, then let Resolvent ask each protocol." }
                        BtnRow {
                            Btn { text: ed.probing ? "Checking the six protocols" : "Check what this server supports"; glyph: "\uE721"
                                  enabled: !ed.probing && ed.checked.servers > 0 && ed.checked.errors === 0
                                  tip: "Sends one lookup over UDP, TCP, DoT, DoH, DoH3 and DoQ to the first server above. Takes up to 10 seconds."
                                  onClicked: ed.check() }
                            Btn { visible: !!ed.probe && ed.probe.results.some(function (r) { return r.ok && ed.checked.protocols.indexOf(r.protocol) < 0 })
                                  text: "Add the protocols that answered"; glyph: "\uE710"; tip: "Adds a line for each protocol that answered and is not listed yet"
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
                                       text: ed.protoNames[modelData.protocol] + ": " + (modelData.ok ? "answered in " + Math.round(modelData.ms) + " ms"
                                             : modelData.skipped ? "not asked, " + modelData.detail : "no, " + modelData.detail) }
                            }
                        }
                        Repeater {
                            model: ed.probe ? ed.probe.notes : []
                            delegate: Para { required property var modelData; small: true; text: modelData }
                        }
                    }
                }

                Label { text: "Fixed addresses for server names (optional)" }
                Para { small: true; text: "Without them, a test looks up each encrypted server's name first. Write a name, then its addresses, to connect to those addresses directly, as the built-in resolvers do. For example: dns.quad9.net 9.9.9.9 149.112.112.112" }
                TextBox {
                    id: pinsBox
                    label: "Fixed addresses for server names"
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
                        model: [{id: "none", name: "None", tip: "Answers every name as it is"}, {id: "security", name: "Blocks malware", tip: "Refuses names of known malware and phishing sites"},
                                {id: "family", name: "Family filter", tip: "Also refuses adult sites"}, {id: "ads", name: "Blocks ads", tip: "Refuses names of ad and tracking servers"}]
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
               text: nameField.text.trim() === "" ? "Give the resolver a name to save it."
                     : ed.checked.errors > 0 ? "Fix the lines marked in red to save. " + ed.checked.errors + (ed.checked.errors === 1 ? " line needs" : " lines need") + " a change."
                     : "Add at least one server to save." }
        BtnRow {
            end: true
            Btn { text: ed.editingId ? "Save" : "Add"; accent: true; tip: "Save the resolver. It is tested like the built-in ones."
                  enabled: ed.canSave
                  onClicked: ed.save() }
            Btn { text: "Cancel"; tip: "Close without saving"; onClicked: ed.close() }
        }
    }
}
