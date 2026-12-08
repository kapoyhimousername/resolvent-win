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
        Heading { eyebrow: "Edit the device"; title: sec.d ? (sec.d.name || "A new device") : "" }
        Text { text: "Name"; color: theme.c.tx; font.weight: Font.DemiBold; font.pixelSize: Math.round(13 * theme.text); Layout.fillWidth: true }
        TextField {
            Layout.fillWidth: true
            text: sec.d ? sec.d.name : ""; placeholderText: "For example: Living room router"; maximumLength: 60
            font.pixelSize: Math.round(13 * theme.text); color: theme.c.tx; placeholderTextColor: theme.c.tx3; selectByMouse: true
            Accessible.name: "Device name"
            background: Rectangle { radius: 4; color: theme.c.card2; border.color: parent.activeFocus ? theme.c.acc : theme.c.stroke2 }
            onTextEdited: sec.set("name", text)
        }
        Para { visible: sec.problemFor(sec.editing, "name") !== ""; small: true; color: theme.c.red; text: sec.problemFor(sec.editing, "name") }
        Text { text: "Protocols it can use"; color: theme.c.tx; font.weight: Font.DemiBold; font.pixelSize: Math.round(13 * theme.text); Layout.fillWidth: true }
        Flow {
            Layout.fillWidth: true; spacing: 8
            Repeater {
                model: ["udp", "tcp", "dot", "doh", "doh3", "doq"]
                delegate: CheckChip { required property var modelData; title: sec.protoNames[modelData]
                                      on: !!sec.d && sec.d.protocols.indexOf(modelData) >= 0; tip: "The device can use " + sec.protoNames[modelData]
                                      onFlip: sec.toggle("protocols", modelData) }
            }
        }
        Para { visible: sec.problemFor(sec.editing, "protocols") !== ""; small: true; color: theme.c.red; text: sec.problemFor(sec.editing, "protocols") }
        GridLayout {
            Layout.fillWidth: true
            columns: sec.page && sec.page.inner < 560 * theme.text ? 1 : 2
            columnSpacing: 16
            NumField { label: "Servers it takes"; from: 1; to: 8; value: sec.d ? sec.d.slots : 2
                       error: sec.problemFor(sec.editing, "slots"); onChanged: function (v) { sec.set("slots", v) } }
            NumField { label: "Different companies among them"; from: 1; to: sec.d ? Math.max(1, sec.d.slots) : 8; value: sec.d ? sec.d.min_operators : 1
                       help: "2 means its servers come from two companies, so one outage does not stop it"
                       error: sec.problemFor(sec.editing, "min_operators"); onChanged: function (v) { sec.set("min_operators", v) } }
        }
        Text { text: "How it uses its servers"; color: theme.c.tx; font.weight: Font.DemiBold; font.pixelSize: Math.round(13 * theme.text); Layout.fillWidth: true }
        Seg { items: [{id: "failover", name: "One at a time", tip: "Asks the first server, and the next only when it fails (most routers and phones)"},
                      {id: "race", name: "All at once", tip: "Asks every server and takes the first answer"}]
              current: sec.d ? (sec.d.selection || "failover") : "failover"; onPicked: function (id) { sec.set("selection", id) } }
        Text { text: "Filtering it may get"; color: theme.c.tx; font.weight: Font.DemiBold; font.pixelSize: Math.round(13 * theme.text); Layout.fillWidth: true }
        Flow {
            Layout.fillWidth: true; spacing: 8
            Repeater {
                model: ["none", "security", "family", "ads"]
                delegate: CheckChip { required property var modelData; title: sec.filterNames[modelData]
                                      on: !!sec.d && sec.d.filtering.indexOf(modelData) >= 0; tip: "Servers with this filtering may be picked for the device"
                                      onFlip: sec.toggle("filtering", modelData) }
            }
        }
        Para { visible: sec.problemFor(sec.editing, "filtering") !== ""; small: true; color: theme.c.red; text: sec.problemFor(sec.editing, "filtering") }
        Text { text: "Servers it uses now"; color: theme.c.tx; font.weight: Font.DemiBold; font.pixelSize: Math.round(13 * theme.text); Layout.fillWidth: true }
        Repeater {
            model: sec.d ? (sec.d.current || []) : []
            delegate: RowLayout {
                required property var modelData
                Layout.fillWidth: true
                Clip { text: sec.labelOf(modelData); color: theme.c.tx2; font.pixelSize: Math.round(12 * theme.text); Layout.fillWidth: true }
                Btn { text: "Remove"; tip: "This device does not use this server"; onClicked: sec.toggle("current", modelData) }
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
                Accessible.name: "A server the device uses"
                tip: "The servers in the resolver list that this device can use"
                displayText: currentIndex < 0 ? "Pick a server it uses" : currentText
            }
            Btn { text: "Add"; enabled: pick.currentIndex >= 0 && !!sec.d && (sec.d.current || []).length < sec.d.slots
                  tip: "This device uses this server now"
                  onClicked: { sec.toggle("current", pick.model[pick.currentIndex].spec); pick.currentIndex = -1 } }
        }
        Para { visible: sec.problemFor(sec.editing, "current") !== ""; small: true; color: theme.c.red; text: sec.problemFor(sec.editing, "current") }
        Para { small: true; text: "Only servers in the resolver list can be picked. Add a server it uses that is not listed on the Resolvers section first." }
    }
    Card {
        Layout.fillWidth: true
        Heading { eyebrow: "Devices"; title: "Devices the verdicts are written for"
                  helpBody: "Each verdict picks servers a device can actually use: its protocols, how many servers it takes, and how many different companies it needs (so one company's outage does not take your internet down). Add the servers each device uses now, and the verdict can tell you to keep them when nothing is clearly better." }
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
                                     + ((dr.modelData.current || []).length ? "uses " + dr.modelData.current.length + " known now" : "current servers not given")
                                     + (sec.allProblems[dr.index] && sec.allProblems[dr.index].length ? ", needs a fix" : "") }
                    }
                    Btn { text: sec.editing === dr.index ? "Close" : "Edit"; tip: "Change what this device can use and the servers it uses now"
                          onClicked: sec.editing = sec.editing === dr.index ? -1 : dr.index }
                    Btn { text: "Remove"; enabled: sec.devices.length > 1; tip: "Take this device out of the verdicts"
                          onClicked: { var a = sec.devices.slice(); a.splice(dr.index, 1); sec.devices = a; sec.editing = -1; sec.dirty = true } }
                }
            }
        }
        BtnRow { Btn { text: "Add a device"; glyph: "\uE710"; tip: "A device or app whose DNS servers you set"
                       onClicked: { sec.devices = sec.devices.concat([{id: "", name: "", protocols: ["udp"], slots: 2, min_operators: 2, current: [],
                                                                       filtering: ["none", "security"], selection: "failover"}])
                                    sec.editing = sec.devices.length - 1; sec.dirty = true } } }
    }

    BtnRow {
        Btn { text: "Save the devices"; accent: true; glyph: "\uE74E"; enabled: sec.dirty && !sec.anyProblem
              tip: "Every verdict from now on, and every test opened again, uses these"
              onClicked: sec.page.apply("devices_save", {devices: sec.devices}, function (ok) { if (ok) { sec.dirty = false; sec.load() } }) }
        Btn { text: "Undo my edits"; enabled: sec.dirty; tip: "Go back to what is saved"; onClicked: sec.load() }
        Btn { visible: !!sec.page && !!sec.page.st && sec.page.st.devices_changed; text: "Put back the built-in devices"
              tip: "Your device list is deleted"; onClicked: sec.page.apply("devices_save", {reset: true}, function () { sec.dirty = false; sec.load() }) }
    }
    Para { visible: sec.dirty && sec.anyProblem; small: true; color: theme.c.tx3; text: "Fix the devices marked as needing a fix to save." }
}
