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
                  helpBody: "After the lookups, a test opens each website at the address every resolver gave and times the connection. A resolver that sends you to a far server shows up here even when its lookups are fast. Each address is one small file on the site, so every test times the same thing. Light sites get only a small request, for sites that limit how often they are opened." }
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
                    CheckChip { title: "Light"; on: !!hr.modelData.light; tip: "Only a small request to this site"
                                onFlip: sec.setHttp(hr.index, "light", !hr.modelData.light) }
                    Btn { text: "Remove"; tip: "Take this website out"
                          onClicked: { var a = sec.http.slice(); a.splice(hr.index, 1); sec.http = a; sec.dirty = true } }
                }
                Para { visible: sec.problemFor("http." + hr.index) !== ""; small: true; color: theme.c.red; text: sec.problemFor("http." + hr.index) }
            }
        }
        BtnRow { Btn { text: "Add a website"; glyph: "\uE710"; enabled: sec.http.length < 40; tip: "Add a website to time"
                       onClicked: { sec.http = sec.http.concat([{url: "https://", light: false}]); sec.dirty = true } } }
        Para { visible: sec.problemFor("http") !== ""; small: true; color: theme.c.red; text: sec.problemFor("http") }
    }

    Card {
        Layout.fillWidth: true
        Heading { eyebrow: "Names no cache holds"; title: "Zones for the uncached lookups"
                  helpBody: "To time a lookup no cache can answer, a test asks for a made-up name under each of these domains, so the resolver has to ask that domain's own servers. Use domains whose servers answer quickly and reliably. What a missing name returns there: no such name (NXDOMAIN) for most domains, or no records (NODATA) for domains that answer every name." }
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
                    Field { Layout.fillWidth: true; text: zr.modelData.operator || ""; placeholderText: "Who runs its servers"
                            Accessible.name: "Operator of zone " + (zr.index + 1)
                            onTextEdited: sec.setZone(zr.index, "operator", text) }
                    Seg { items: [{id: "nxdomain", name: "No such name", tip: "A missing name returns NXDOMAIN"},
                                  {id: "nodata", name: "No records", tip: "A missing name returns NODATA"}]
                          current: zr.modelData.expect; onPicked: function (id) { sec.setZone(zr.index, "expect", id) } }
                    Btn { text: "Remove"; enabled: sec.zones.length > 1; tip: "Take this zone out"
                          onClicked: { var a = sec.zones.slice(); a.splice(zr.index, 1); sec.zones = a; sec.dirty = true } }
                }
                Para { visible: sec.problemFor("uncached_zone." + zr.index) !== ""; small: true; color: theme.c.red
                       text: sec.problemFor("uncached_zone." + zr.index) }
            }
        }
        BtnRow { Btn { text: "Add a zone"; glyph: "\uE710"; enabled: sec.zones.length < 20; tip: "Add a domain for uncached lookups"
                       onClicked: { sec.zones = sec.zones.concat([{zone: "", operator: "", expect: "nxdomain"}]); sec.dirty = true } } }
        Para { visible: sec.problemFor("uncached_zone") !== ""; small: true; color: theme.c.red; text: sec.problemFor("uncached_zone") }
    }
    BtnRow {
        Btn { text: "Save websites and zones"; accent: true; glyph: "\uE74E"; enabled: sec.dirty && sec.problems.length === 0
              tip: "Every test from now on uses these"
              onClicked: sec.page.apply("targets_save", {http: sec.http, uncached_zone: sec.zones}, function (ok) { if (ok) { sec.dirty = false; sec.load() } }) }
        Btn { text: "Undo my edits"; enabled: sec.dirty; tip: "Go back to what is saved"; onClicked: sec.load() }
        Btn { visible: !!sec.page && !!sec.page.st && sec.page.st.targets_changed; text: "Put back the built-in lists"
              tip: "Your websites and zones are deleted"; onClicked: sec.page.apply("targets_save", {reset: true}, function () { sec.dirty = false; sec.load() }) }
    }
    Para { visible: sec.dirty && sec.problems.length > 0; small: true; color: theme.c.tx3; text: "Fix the fields marked in red to save." }
}
