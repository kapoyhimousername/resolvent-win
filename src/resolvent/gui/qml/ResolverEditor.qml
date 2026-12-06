// Add a resolver of your own, or change one you added. Each protocol is optional; plain DNS (UDP and TCP)
// needs addresses, and the encrypted ones also need the server's name (the name on its certificate).
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "parts"

Popup {
    id: ed
    property var app: null
    property string error: ""
    property string editingId: ""
    property string filtering: "none"
    property var protos: ({udp: true, tcp: true, dot: false, doh: false, doh3: false, doq: false})
    signal saved()
    modal: true
    anchors.centerIn: parent
    width: Math.min(600 * theme.text, parent.width - 32)
    height: Math.min(implicitHeight, parent.height - 32)
    padding: 20
    closePolicy: Popup.CloseOnEscape
    Overlay.modal: Rectangle { color: theme.c.scrim }
    background: Rectangle { radius: 8; color: theme.c.solid; border.color: theme.c.stroke2 }

    function slug(t) { return t.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 40) || "my-resolver" }
    function splitIps(t) { return t.split(/[\s,;]+/).filter(function (x) { return x !== "" }) }
    function begin(r) {
        error = ""
        editingId = r ? r.id : ""
        nameField.text = r ? r.name : ""; operatorField.text = r ? r.operator : ""
        filtering = r ? r.filtering : "none"
        var eps = r ? r.endpoint : []
        var p = {udp: false, tcp: false, dot: false, doh: false, doh3: false, doq: false}
        var ips = [], host = "", path = "/dns-query"
        eps.forEach(function (e) {
            p[e.protocol] = true
            ;(e.ips || []).forEach(function (ip) { if (ips.indexOf(ip) < 0) ips.push(ip) })
            if (e.host) host = e.host
            if (e.path) path = e.path
        })
        if (!r) { p.udp = true; p.tcp = true }
        protos = p
        ipsField.text = ips.join(", "); hostField.text = host; pathField.text = path
        open(); nameField.forceActiveFocus()
    }
    function build() {
        var ips = splitIps(ipsField.text)
        var eps = []
        ;["udp", "tcp", "dot", "doh", "doh3", "doq"].forEach(function (pr) {
            if (!ed.protos[pr]) return
            var e = {protocol: pr, ips: ips}
            if (pr !== "udp" && pr !== "tcp") e.host = hostField.text.trim()
            if (pr === "doh" || pr === "doh3") e.path = pathField.text.trim() || "/dns-query"
            eps.push(e)
        })
        return {id: editingId || slug(nameField.text), name: nameField.text.trim(), operator: operatorField.text.trim() || nameField.text.trim(),
                kind: "public", filtering: filtering, "default": false, endpoint: eps}
    }
    function save() {
        error = ""
        app.call("resolver_save", {resolver: build()}, function (ok, d) {
            if (!ok) { ed.error = d; return }
            ed.app.catalog = d
            ed.saved()
            ed.close()
        })
    }
    readonly property bool encrypted: protos.dot || protos.doh || protos.doh3 || protos.doq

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
                          helpBody: "Resolvent tests your resolver like the built-in ones. Plain DNS over UDP and TCP needs its addresses. DoT, DoH, DoH3, and DoQ also need the server's name, the one on its certificate, for example dns.example.net." }
                Label { text: "Name" }
                Field { id: nameField; maximumLength: 60; placeholderText: "For example: My ISP's DNS"; Accessible.name: "Resolver name" }
                Label { text: "Company or operator" }
                Field { id: operatorField; maximumLength: 60; placeholderText: "For example: PLDT"; Accessible.name: "Operator" }
                Label { text: "Addresses" }
                Field { id: ipsField; placeholderText: "For example: 192.0.2.53, 2001:db8::53"; Accessible.name: "Addresses" }
                Para { small: true; text: "IPv4 and IPv6 addresses, separated by commas. Every protocol below uses them. For a resolver that has only DoT, DoH, DoH3, or DoQ, the addresses can stay empty: Resolvent then looks up the server name." }
                Label { text: "Protocols" }
                Flow {
                    Layout.fillWidth: true
                    spacing: 8
                    Repeater {
                        model: [{id: "udp", name: "UDP", tip: "Plain DNS on UDP port 53"}, {id: "tcp", name: "TCP", tip: "Plain DNS on TCP port 53"},
                                {id: "dot", name: "DoT", tip: "DNS over TLS on port 853"}, {id: "doh", name: "DoH", tip: "DNS over HTTPS on port 443"},
                                {id: "doh3", name: "DoH3", tip: "DNS over HTTP/3 on UDP port 443"}, {id: "doq", name: "DoQ", tip: "DNS over QUIC on UDP port 853"}]
                        delegate: CheckChip {
                            required property var modelData
                            title: modelData.name
                            tip: modelData.tip
                            on: !!ed.protos[modelData.id]
                            onFlip: { var p = Object.assign({}, ed.protos); p[modelData.id] = !p[modelData.id]; ed.protos = p }
                        }
                    }
                }
                Label { visible: ed.encrypted; text: "Server name (for DoT, DoH, DoH3, and DoQ)" }
                Field { id: hostField; visible: ed.encrypted; placeholderText: "For example: dns.example.net"; Accessible.name: "Server name" }
                Label { visible: ed.protos.doh || ed.protos.doh3; text: "DoH path" }
                Field { id: pathField; visible: ed.protos.doh || ed.protos.doh3; placeholderText: "/dns-query"; Accessible.name: "DoH path" }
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
        BtnRow {
            end: true
            Btn { text: ed.editingId ? "Save" : "Add"; accent: true; tip: "Check the entries and save the resolver"
                  // Plain DNS needs addresses. Encrypted protocols can work from the server name alone.
                  enabled: nameField.text.trim() !== "" && (ed.protos.udp || ed.protos.tcp || ed.encrypted)
                           && (!(ed.protos.udp || ed.protos.tcp) || ed.splitIps(ipsField.text).length > 0)
                           && (!ed.encrypted || hostField.text.trim() !== "")
                  onClicked: ed.save() }
            Btn { text: "Cancel"; tip: "Close without saving"; onClicked: ed.close() }
        }
    }
}
