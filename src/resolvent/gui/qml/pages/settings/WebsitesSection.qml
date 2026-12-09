// The websites a test times over HTTPS (with the address each resolver gave), and the zones it uses to
// time names no cache can hold (made-up names under a real domain, so the resolver must ask that domain's
// own servers).
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../parts"

ColumnLayout {
    id: sec
    property var page: null
    property var http: []
    property var zones: []
    property bool dirty: false
    Layout.fillWidth: true
    spacing: 16
    function load() {
        if (!page || !page.st) return
        http = JSON.parse(JSON.stringify(page.st.targets.http))
        zones = JSON.parse(JSON.stringify(page.st.targets.uncached_zone))
        dirty = false
    }
    Connections { target: sec.page; function onStChanged() { if (!sec.dirty) sec.load() } }
    Component.onCompleted: load()
    readonly property var problems: backend.checkSetting("targets", {http: http, uncached_zone: zones}, null)
    function problemFor(field) { return problems.filter(function (p) { return p.field === field }).map(function (p) { return p.error }).join(" ") }
    function setHttp(i, k, v) { var a = http.slice(); a[i] = Object.assign({}, a[i]); a[i][k] = v; http = a; dirty = true }
    function setZone(i, k, v) { var a = zones.slice(); a[i] = Object.assign({}, a[i]); a[i][k] = v; zones = a; dirty = true }

    component Field: TextField {
        font.pixelSize: Math.round(13 * theme.text); color: theme.c.tx; placeholderTextColor: theme.c.tx3
        selectByMouse: true
        property bool bad: false
        // A long address shows from its start (https://...) until you click into it.
        onTextChanged: if (!activeFocus) cursorPosition = 0
        Component.onCompleted: cursorPosition = 0
        background: Rectangle { radius: 4; color: theme.c.card2; border.color: parent.bad ? theme.c.red : parent.activeFocus ? theme.c.acc : theme.c.stroke2
                                border.width: parent.bad || parent.activeFocus ? 2 : 1 }
    }

    Card {
        Layout.fillWidth: true
        Heading { eyebrow: "Websites"; title: "Websites timed over HTTPS"
                  helpTitle: "Why time websites?"
                  helpBody: "A server can answer lookups quickly but send you to a distant website server, which makes every page from that website slower. After the lookups, Standard and Thorough tests connect to each website at the address each server returned and time the first byte over HTTPS. Each entry is the address of one file, so every test times the same download." }
        Para { small: true; text: sec.http.length + " of up to 40 websites" }
        Repeater {
            model: sec.http
            delegate: ColumnLayout {
                id: hr
                required property var modelData
                required property int index
                Layout.fillWidth: true
                spacing: 4
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    Field { Layout.fillWidth: true; text: hr.modelData.url; placeholderText: "https://www.example.com/"
                            bad: sec.problemFor("http." + hr.index) !== ""; Accessible.name: "Website " + (hr.index + 1)
                            onTextEdited: sec.setHttp(hr.index, "url", text.trim()) }
                    CheckChip { title: "Small file"; on: !!hr.modelData.light; tip: "A Custom test set to small files times only the addresses marked this way"
                                onFlip: sec.setHttp(hr.index, "light", !hr.modelData.light) }
                    Btn { text: "Remove"
                          onClicked: { var a = sec.http.slice(); a.splice(hr.index, 1); sec.http = a; sec.dirty = true } }
                }
                Para { visible: sec.problemFor("http." + hr.index) !== ""; small: true; color: theme.c.red; text: sec.problemFor("http." + hr.index) }
            }
        }
        BtnRow { Btn { text: "Add website"; glyph: "\uE710"; enabled: sec.http.length < 40
                       onClicked: { sec.http = sec.http.concat([{url: "https://", light: false}]); sec.dirty = true } } }
        Para { visible: sec.problemFor("http") !== ""; small: true; color: theme.c.red; text: sec.problemFor("http") }
    }

    Card {
        Layout.fillWidth: true
        Heading { eyebrow: "Uncached lookups"; title: "Zones for uncached lookups"
                  helpTitle: "What are uncached lookups?"
                  helpBody: "Lookups that no cache can answer. A test asks for a random, made-up name under each of these domains, so the server must ask the domain's own name servers. Use domains whose name servers answer quickly and reliably.\n\nChoose what a missing name returns: No such name (NXDOMAIN) for most domains, or No records (NODATA) for domains that answer every name." }
        Repeater {
            model: sec.zones
            delegate: ColumnLayout {
                id: zr
                required property var modelData
                required property int index
                readonly property bool narrow: sec.page.inner < 640 * theme.text
                Layout.fillWidth: true
                spacing: 4
                GridLayout {
                    Layout.fillWidth: true
                    columns: zr.narrow ? 1 : 4
                    columnSpacing: 8; rowSpacing: 6
                    Field { Layout.fillWidth: true; text: zr.modelData.zone; placeholderText: "wikipedia.org"
                            bad: sec.problemFor("uncached_zone." + zr.index) !== ""; Accessible.name: "Zone " + (zr.index + 1)
                            onTextEdited: sec.setZone(zr.index, "zone", text.trim()) }
                    Field { Layout.fillWidth: true; text: zr.modelData.operator || ""; placeholderText: "Who runs it, for example Wikimedia"
                            Accessible.name: "Name server operator of zone " + (zr.index + 1)
                            onTextEdited: sec.setZone(zr.index, "operator", text) }
                    Seg { items: [{id: "nxdomain", name: "No such name", tip: "A made-up name returns NXDOMAIN, as on most domains"},
                                  {id: "nodata", name: "No records", tip: "A made-up name returns NODATA, as on domains that answer every name"}]
                          current: zr.modelData.expect; onPicked: function (id) { sec.setZone(zr.index, "expect", id) } }
                    Btn { text: "Remove"; enabled: sec.zones.length > 1; tip: sec.zones.length > 1 ? "" : "At least 1 zone is needed"
                          onClicked: { var a = sec.zones.slice(); a.splice(zr.index, 1); sec.zones = a; sec.dirty = true } }
                }
                Para { visible: sec.problemFor("uncached_zone." + zr.index) !== ""; small: true; color: theme.c.red
                       text: sec.problemFor("uncached_zone." + zr.index) }
            }
        }
        BtnRow { Btn { text: "Add zone"; glyph: "\uE710"; enabled: sec.zones.length < 20
                       onClicked: { sec.zones = sec.zones.concat([{zone: "", operator: "", expect: "nxdomain"}]); sec.dirty = true } } }
        Para { visible: sec.problemFor("uncached_zone") !== ""; small: true; color: theme.c.red; text: sec.problemFor("uncached_zone") }
    }
    BtnRow {
        Btn { text: "Save websites and zones"; accent: true; glyph: "\uE74E"; enabled: sec.dirty && sec.problems.length === 0
              tip: "Tests from now on use these"
              onClicked: sec.page.apply("targets_save", {http: sec.http, uncached_zone: sec.zones}, function (ok) { if (ok) { sec.dirty = false; sec.load() } }) }
        Btn { text: "Discard changes"; enabled: sec.dirty; tip: "Returns to the saved websites and zones"; onClicked: sec.load() }
        Btn { visible: !!sec.page && !!sec.page.st && sec.page.st.targets_changed; text: "Restore built-in lists"
              tip: "Replaces your websites and zones with the built-in ones"; onClicked: sec.page.apply("targets_save", {reset: true}, function () { sec.dirty = false; sec.load() }) }
    }
    Para { visible: sec.dirty && sec.problems.length > 0; small: true; color: theme.c.tx3; text: sec.problems.length + (sec.problems.length === 1 ? " field needs" : " fields need") + " a fix before saving. They are marked in red." }
}
