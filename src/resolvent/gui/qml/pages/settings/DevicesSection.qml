// The devices the verdicts are written for: what each can use (protocols, how many servers, filtering) and
// the servers it uses now. With the current servers known, a verdict can say "keep what you have" when
// nothing measured is clearly better.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../parts"

ColumnLayout {
    id: sec
    objectName: "devicesSection"
    property var page: null
    property var devices: []
    property int editing: -1
    property bool dirty: false
    Layout.fillWidth: true
    spacing: 16
    readonly property var specs: page && page.st ? page.st.specs : []
    readonly property var specIds: specs.map(function (s) { return s.spec })
    readonly property var protoNames: ({udp: "UDP", tcp: "TCP", dot: "DoT", doh: "DoH", doh3: "DoH3", doq: "DoQ"})
    readonly property var filterNames: ({none: "No filtering", security: "Blocks malware", family: "Family filter", ads: "Blocks ads"})
    function load() {
        if (!page || !page.st) return
        devices = JSON.parse(JSON.stringify(page.st.devices)); dirty = false; editing = -1
    }
    function openFirst() { if (devices.length) editing = 0 }
    Connections { target: sec.page; function onStChanged() { if (!sec.dirty) sec.load() } }
    Component.onCompleted: load()
    function set(k, v) { var a = devices.slice(); a[editing] = Object.assign({}, a[editing]); a[editing][k] = v; devices = a; dirty = true }
    function toggle(k, v) {
        var cur = (devices[editing][k] || []).slice(), i = cur.indexOf(v)
        if (i >= 0) cur.splice(i, 1); else cur.push(v)
        set(k, cur)
    }
    function labelOf(spec) { var s = specs.filter(function (x) { return x.spec === spec })[0]; return s ? s.label : spec }
    readonly property var allProblems: devices.map(function (d) { return backend.checkSetting("device", d, sec.specIds) })
    readonly property bool anyProblem: allProblems.some(function (p) { return p.length > 0 })
    function problemFor(i, f) { return (allProblems[i] || []).filter(function (p) { return p.field === f }).map(function (p) { return p.error }).join(" ") }
    readonly property var d: editing >= 0 && editing < devices.length ? devices[editing] : null

    // The editor sits above the list, so it is in view when it opens.
    Card {
        visible: sec.d !== null
        Layout.fillWidth: true
        Heading { eyebrow: "Edit device"; title: sec.d ? (sec.d.name || "New device") : "" }
        Text { text: "Name"; color: theme.c.tx; font.weight: Font.DemiBold; font.pixelSize: Math.round(13 * theme.text); Layout.fillWidth: true }
        TextField {
            Layout.fillWidth: true
            text: sec.d ? sec.d.name : ""; placeholderText: "Living room router"; maximumLength: 60
            font.pixelSize: Math.round(13 * theme.text); color: theme.c.tx; placeholderTextColor: theme.c.tx3; selectByMouse: true
            Accessible.name: "Device name"
            background: Rectangle { radius: 4; color: theme.c.card2; border.color: parent.activeFocus ? theme.c.acc : theme.c.stroke2 }
            onTextEdited: sec.set("name", text)
        }
        Para { visible: sec.problemFor(sec.editing, "name") !== ""; small: true; color: theme.c.red; text: sec.problemFor(sec.editing, "name") }
        Text { text: "Supported protocols"; color: theme.c.tx; font.weight: Font.DemiBold; font.pixelSize: Math.round(13 * theme.text); Layout.fillWidth: true }
        Flow {
            Layout.fillWidth: true; spacing: 8
            Repeater {
                model: ["udp", "tcp", "dot", "doh", "doh3", "doq"]
                delegate: CheckChip { required property var modelData; title: sec.protoNames[modelData]
                                      on: !!sec.d && sec.d.protocols.indexOf(modelData) >= 0; tip: ({udp: "Unencrypted DNS over UDP, supported by every device", tcp: "Unencrypted DNS over TCP", dot: "DNS over TLS, called Private DNS on Android", doh: "DNS over HTTPS, as in Windows 11, browsers and iOS profiles", doh3: "DNS over HTTPS on HTTP/3", doq: "DNS over QUIC, supported by some apps and routers"})[modelData] || ""
                                      onFlip: sec.toggle("protocols", modelData) }
            }
        }
        Para { visible: sec.problemFor(sec.editing, "protocols") !== ""; small: true; color: theme.c.red; text: sec.problemFor(sec.editing, "protocols") }
        GridLayout {
            Layout.fillWidth: true
            columns: sec.page && sec.page.inner < 560 * theme.text ? 1 : 2
            columnSpacing: 16
            NumField { label: "Number of DNS servers"; from: 1; to: 8; value: sec.d ? sec.d.slots : 2
                       help: "How many DNS server fields the device has. Windows and most routers have 2."
                       error: sec.problemFor(sec.editing, "slots"); onChanged: function (v) { sec.set("slots", v) } }
            NumField { label: "Different DNS providers"; from: 1; to: sec.d ? Math.max(1, sec.d.slots) : 8; value: sec.d ? sec.d.min_operators : 1
                       help: "The smallest number of DNS providers among its servers. 2 keeps DNS working when one DNS provider has an outage."
                       error: sec.problemFor(sec.editing, "min_operators"); onChanged: function (v) { sec.set("min_operators", v) } }
        }
        Text { text: "Server use"; color: theme.c.tx; font.weight: Font.DemiBold; font.pixelSize: Math.round(13 * theme.text); Layout.fillWidth: true }
        Seg { items: [{id: "failover", name: "One at a time", tip: "Asks the first server, and the next only when it fails, as Windows and most phones do"},
                      {id: "race", name: "All at once", tip: "Asks every server and uses the first answer, as AdGuard Home and some routers can"}]
              current: sec.d ? (sec.d.selection || "failover") : "failover"; onPicked: function (id) { sec.set("selection", id) } }
        Text { text: "Allowed filtering"; color: theme.c.tx; font.weight: Font.DemiBold; font.pixelSize: Math.round(13 * theme.text); Layout.fillWidth: true }
        Flow {
            Layout.fillWidth: true; spacing: 8
            Repeater {
                model: ["none", "security", "family", "ads"]
                delegate: CheckChip { required property var modelData; title: sec.filterNames[modelData]
                                      on: !!sec.d && sec.d.filtering.indexOf(modelData) >= 0; tip: "Servers with this filtering can be recommended for this device"
                                      onFlip: sec.toggle("filtering", modelData) }
            }
        }
        Para { visible: sec.problemFor(sec.editing, "filtering") !== ""; small: true; color: theme.c.red; text: sec.problemFor(sec.editing, "filtering") }
        Text { text: "Current DNS servers"; color: theme.c.tx; font.weight: Font.DemiBold; font.pixelSize: Math.round(13 * theme.text); Layout.fillWidth: true }
        Repeater {
            model: sec.d ? (sec.d.current || []) : []
            delegate: RowLayout {
                required property var modelData
                Layout.fillWidth: true
                Clip { text: sec.labelOf(modelData); color: theme.c.tx2; font.pixelSize: Math.round(12 * theme.text); Layout.fillWidth: true }
                Btn { text: "Remove"; onClicked: sec.toggle("current", modelData) }
            }
        }
        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            Choice {
                id: pick
                Layout.fillWidth: true
                model: sec.d ? sec.specs.filter(function (s) { return sec.d.protocols.indexOf(s.protocol) >= 0 && (sec.d.current || []).indexOf(s.spec) < 0 }) : []
                textRole: "label"
                Accessible.name: "Current DNS server to add"
                tip: "Servers from the resolver list that match this device's protocols"
                displayText: currentIndex < 0 ? "Pick a server it uses" : currentText
            }
            Btn { text: "Add"; enabled: pick.currentIndex >= 0 && !!sec.d && (sec.d.current || []).length < sec.d.slots
                  tip: "Adds the selected server as one this device uses now"
                  onClicked: { sec.toggle("current", pick.model[pick.currentIndex].spec); pick.currentIndex = -1 } }
        }
        Para { visible: sec.problemFor(sec.editing, "current") !== ""; small: true; color: theme.c.red; text: sec.problemFor(sec.editing, "current") }
        Para { small: true; text: "Only servers in the resolver list can be selected. To add a server that is not listed, add it in Settings > Resolvers first. With current servers given, a recommendation says whether to keep or change them." }
    }
    Card {
        Layout.fillWidth: true
        Heading { eyebrow: "Devices"; title: "Devices"
                  helpTitle: "Why add devices?"
                  helpBody: "Results recommend DNS servers for each device listed here, chosen from the servers that device can use: its protocols, its number of DNS servers, and how many different DNS providers it needs. Enter the servers a device uses now, and a recommendation says whether to keep them when nothing is clearly faster." }
        Repeater {
            model: sec.devices
            delegate: ColumnLayout {
                id: dr
                required property var modelData
                required property int index
                Layout.fillWidth: true
                spacing: 4
                Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: theme.c.stroke }
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 2
                        Text { text: dr.modelData.name; color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold
                               Layout.fillWidth: true; wrapMode: Text.Wrap }
                        Text { color: sec.allProblems[dr.index] && sec.allProblems[dr.index].length ? theme.c.red : theme.c.tx3
                               font.pixelSize: Math.round(11 * theme.text); Layout.fillWidth: true; wrapMode: Text.Wrap
                               text: dr.modelData.protocols.map(function (p) { return sec.protoNames[p] }).join(", ") + ", "
                                     + dr.modelData.slots + (dr.modelData.slots === 1 ? " server" : " servers") + ", "
                                     + ((dr.modelData.current || []).length ? dr.modelData.current.length + " current" : "current servers not given")
                                     + (sec.allProblems[dr.index] && sec.allProblems[dr.index].length ? ", needs a fix" : "") }
                    }
                    Btn { text: sec.editing === dr.index ? "Close" : "Edit"
                          onClicked: sec.editing = sec.editing === dr.index ? -1 : dr.index }
                    Btn { text: "Remove"; enabled: sec.devices.length > 1; tip: sec.devices.length > 1 ? "" : "At least 1 device is needed"
                          onClicked: { var a = sec.devices.slice(); a.splice(dr.index, 1); sec.devices = a; sec.editing = -1; sec.dirty = true } }
                }
            }
        }
        BtnRow { Btn { text: "Add device"; glyph: "\uE710"; tip: "A device, router or app whose DNS servers you can set"
                       onClicked: { sec.devices = sec.devices.concat([{id: "", name: "", protocols: ["udp"], slots: 2, min_operators: 2, current: [],
                                                                       filtering: ["none", "security"], selection: "failover"}])
                                    sec.editing = sec.devices.length - 1; sec.dirty = true } } }
    }

    BtnRow {
        Btn { text: "Save devices"; accent: true; glyph: "\uE74E"; enabled: sec.dirty && !sec.anyProblem
              tip: "New tests and tests opened again use these devices"
              onClicked: sec.page.apply("devices_save", {devices: sec.devices}, function (ok) { if (ok) { sec.dirty = false; sec.load() } }) }
        Btn { text: "Discard changes"; enabled: sec.dirty; tip: "Returns to the saved devices"; onClicked: sec.load() }
        Btn { visible: !!sec.page && !!sec.page.st && sec.page.st.devices_changed; text: "Restore built-in devices"
              tip: "Replaces your device list with the built-in devices"; onClicked: sec.page.apply("devices_save", {reset: true}, function () { sec.dirty = false; sec.load() }) }
    }
    Para { visible: sec.dirty && sec.anyProblem; small: true; color: theme.c.tx3; text: "Fix the devices marked in red before saving." }
}
