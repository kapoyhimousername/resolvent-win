// Every resolver: what it is, its servers written one per line, and what you can do with it. Built-in
// resolvers can be hidden or copied, your own ones changed or removed.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../parts"

ColumnLayout {
    id: sec
    objectName: "resolversSection"
    property var page: null
    property string filter: ""
    property string open: ""          // the id of the resolver whose servers are shown
    Layout.fillWidth: true
    spacing: 16
    readonly property var shown: (page ? page.list : []).filter(function (r) {
        var f = sec.filter.trim().toLowerCase()
        return f === "" || (r.name + " " + r.operator + " " + r.id).toLowerCase().indexOf(f) >= 0
    })
    readonly property var protoNames: ({udp: "UDP", tcp: "TCP", dot: "DoT", doh: "DoH", doh3: "DoH3", doq: "DoQ"})
    // Automatic DNS has no address of its own: it counts as one server for each protocol.
    function servers(r) { return ((r.resolver || {}).endpoint || []).reduce(function (n, e) { return n + Math.max(1, (e.ips || []).length) }, 0) }
    function openFirst() { if (shown.length > 1) open = shown[1].id }
    Card {
        Layout.fillWidth: true
        Heading { eyebrow: "Resolvers"; title: "Resolver list"
                  helpTitle: "How do I change a built-in resolver?"
                  helpBody: "Make a copy and edit the copy. Earlier tests of the built-in resolver then stay comparable.\n\nHidden resolvers do not appear on the Test page and are not tested. Automatic DNS cannot be hidden because every test compares the other servers with it." }
        // The search box and the Add button side by side, or stacked in a narrow window.
        GridLayout {
            Layout.fillWidth: true
            columns: sec.page && sec.page.inner < 420 * theme.text ? 1 : 2
            columnSpacing: 8; rowSpacing: 8
            TextField {
                Layout.fillWidth: true
                placeholderText: "Search resolvers"
                font.pixelSize: Math.round(13 * theme.text); color: theme.c.tx; placeholderTextColor: theme.c.tx3
                selectByMouse: true
                Accessible.name: "Search resolvers"
                background: Rectangle { radius: 4; color: theme.c.card2; border.color: parent.activeFocus ? theme.c.acc : theme.c.stroke2 }
                onTextChanged: sec.filter = text
            }
            Btn { text: "Add resolver"; glyph: "add"; accent: true; onClicked: resolverEditor.begin(null, false) }
        }
        // What the list holds, so nobody looks for more: resolvers, their servers, and which of them are on.
        Para {
            objectName: "resolverCount"
            small: true
            readonly property var all: sec.page ? sec.page.list : []
            readonly property int off: all.filter(function (r) { return r.hidden }).length
            text: sec.filter.trim() !== "" ? sec.shown.length + " of " + theme.count(all.length, "resolver") + " match"
                  : "This is the whole list: " + theme.count(all.length, "resolver") + " with " + all.reduce(function (n, r) { return n + sec.servers(r) }, 0)
                    + " servers. A server is one address with one protocol. " + all.filter(function (r) { return r.default && !r.hidden }).length
                    + " are selected on the Test page at the start, and you can tick the others there. "
                    + (off > 0 ? (off === 1 ? "1 is hidden and stays" : off + " are hidden and stay") + " in this list." : "None is hidden.")
        }
        Repeater {
            model: sec.shown
            delegate: ColumnLayout {
                id: row
                required property var modelData
                readonly property var r: modelData
                readonly property bool narrow: sec.page.inner < 600 * theme.text
                readonly property bool expanded: sec.open === r.id
                Layout.fillWidth: true
                spacing: 6
                Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: theme.c.stroke }
                GridLayout {
                    Layout.fillWidth: true
                    columns: row.narrow ? 1 : 2
                    columnSpacing: 12; rowSpacing: 6
                    ColumnLayout {
                        spacing: 2
                        Layout.fillWidth: true
                        Text { text: row.r.name; color: row.r.hidden ? theme.c.tx3 : theme.c.tx
                               font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold
                               Layout.fillWidth: true; wrapMode: Text.Wrap }
                        Text { text: row.r.operator + ", " + (row.r.source === "yours" ? "added by you"
                                     : row.r.source === "changed" ? "built-in, edited" : "built-in")
                                     + ", " + theme.count(sec.servers(row.r), "server") + (row.r.hidden ? ", hidden" : "")
                               color: theme.c.tx3; font.pixelSize: Math.round(11 * theme.text); Layout.fillWidth: true; wrapMode: Text.Wrap }
                        Flow {
                            Layout.fillWidth: true; spacing: 4
                            Repeater {
                                model: row.r.protocols.filter(function (p, i, a) { return a.indexOf(p) === i })
                                delegate: Tag { required property var modelData; text: sec.protoNames[modelData] || modelData; tone: "cy" }
                            }
                            Tag { visible: row.r.kind === "network"; text: "Automatic DNS"; tone: "acc"; tip: "The DNS servers this network gives devices. Every test compares the other servers with it." }
                            Tag { visible: !!row.r.default && !row.r.hidden && row.r.kind !== "network"; text: "Default"; tone: "acc"; tip: "Selected on the Test page at the start" }
                            Tag { visible: row.r.filtering !== "none"; tone: "warn"
                                  text: ({security: "Blocks malware", family: "Family filter", ads: "Blocks ads"})[row.r.filtering] || row.r.filtering }
                        }
                    }
                    BtnRow {
                        Layout.fillWidth: row.narrow
                        Layout.preferredWidth: row.narrow ? -1 : Math.ceil(300 * theme.text)
                        end: !row.narrow
                        Btn { visible: row.r.kind !== "network"; text: row.expanded ? "Hide servers" : "Show servers"
                              tip: row.expanded ? "" : "Lists this resolver's servers"; onClicked: sec.open = row.expanded ? "" : row.r.id }
                        Btn { visible: row.r.id !== "network-default"
                              text: row.r.hidden ? "Show" : "Hide"
                              tip: row.r.hidden ? "Shows this resolver on the Test page again" : "Removes this resolver from the Test page and from tests"
                              onClicked: sec.page.apply("resolver_hide", {id: row.r.id, hidden: !row.r.hidden}) }
                        Btn { visible: row.r.kind !== "network" && row.r.kind !== "router"; text: "Copy"
                              tip: "Starts a new resolver with a copy of these servers"
                              onClicked: resolverEditor.begin(row.r.resolver, true) }
                        Btn { visible: row.r.source !== "built in"; text: "Edit"
                              onClicked: resolverEditor.begin(row.r.resolver, false) }
                        Btn { visible: row.r.source !== "built in"
                              text: row.r.source === "yours" ? "Remove" : "Restore built-in"
                              tip: row.r.source === "yours" ? "" : "Replaces your changes with the built-in version of this resolver"
                              onClicked: sec.page.apply("resolver_remove", {id: row.r.id}) }
                    }
                }
                Rectangle {
                    visible: row.expanded
                    Layout.fillWidth: true
                    implicitHeight: lines.implicitHeight + 20
                    radius: 4; color: theme.c.card2; border.color: theme.c.stroke
                    Text {
                        id: lines
                        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 10 }
                        text: row.expanded ? (function () { var t = backend.fromEndpoints(row.r.resolver.endpoint || [])
                                return t.lines + (t.pins ? "\n\n# Fixed addresses for the names\n" + t.pins : "") })() : ""
                        font.family: theme.mono; font.pixelSize: Math.round(12 * theme.text); color: theme.c.tx2
                        wrapMode: Text.WrapAnywhere; textFormat: Text.PlainText
                    }
                }
            }
        }
    }
}
