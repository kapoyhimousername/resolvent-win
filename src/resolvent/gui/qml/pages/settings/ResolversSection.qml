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
    function openFirst() { if (shown.length > 1) open = shown[1].id }
    Card {
        Layout.fillWidth: true
        Heading { eyebrow: "Resolvers"; title: "The resolver list"
                  helpBody: "Hidden resolvers stay out of the Test page and out of tests. Your own resolvers are saved in the settings folder (resolvers.toml) and are tested like the built-in ones. To change a built-in resolver, make a copy and change the copy, so earlier tests of the built-in one stay comparable. This network's DNS is the line to beat in every test, so it cannot be hidden." }
        // The search box and the Add button side by side, or stacked in a narrow window.
        GridLayout {
            Layout.fillWidth: true
            columns: sec.page && sec.page.inner < 420 * theme.text ? 1 : 2
            columnSpacing: 8; rowSpacing: 8
            TextField {
                Layout.fillWidth: true
                placeholderText: "Find a resolver"
                font.pixelSize: Math.round(13 * theme.text); color: theme.c.tx; placeholderTextColor: theme.c.tx3
                selectByMouse: true
                Accessible.name: "Find a resolver"
                background: Rectangle { radius: 4; color: theme.c.card2; border.color: parent.activeFocus ? theme.c.acc : theme.c.stroke2 }
                onTextChanged: sec.filter = text
            }
            Btn { text: "Add a resolver"; glyph: "\uE710"; accent: true; tip: "Add a DNS resolver of your own to the list"; onClicked: resolverEditor.begin(null, false) }
        }
        Para { small: true; text: sec.shown.length + " of " + (sec.page ? sec.page.list.length : 0) + " resolvers" }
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
                        Text { text: row.r.operator + ", " + (row.r.source === "yours" ? "yours"
                                     : row.r.source === "changed" ? "built in, changed by you" : "built in")
                                     + (row.r.hidden ? ", hidden" : "")
                               color: theme.c.tx3; font.pixelSize: Math.round(11 * theme.text); Layout.fillWidth: true; wrapMode: Text.Wrap }
                        Flow {
                            Layout.fillWidth: true; spacing: 4
                            Repeater {
                                model: row.r.protocols.filter(function (p, i, a) { return a.indexOf(p) === i })
                                delegate: Tag { required property var modelData; text: sec.protoNames[modelData] || modelData; tone: "cy" }
                            }
                            Tag { visible: row.r.kind === "network"; text: "Your network's DNS"; tone: "acc" }
                            Tag { visible: row.r.filtering !== "none"; tone: "warn"
                                  text: ({security: "Blocks malware", family: "Family filter", ads: "Blocks ads"})[row.r.filtering] || row.r.filtering }
                        }
                    }
                    BtnRow {
                        Layout.fillWidth: row.narrow
                        Layout.preferredWidth: row.narrow ? -1 : Math.ceil(300 * theme.text)
                        end: !row.narrow
                        Btn { visible: row.r.kind !== "network"; text: row.expanded ? "Hide the servers" : "Show the servers"
                              tip: "The servers of this resolver, one per line"; onClicked: sec.open = row.expanded ? "" : row.r.id }
                        Btn { visible: row.r.id !== "network-default"
                              text: row.r.hidden ? "Show" : "Hide"
                              tip: row.r.hidden ? "List and test this resolver again" : "Leave this resolver out of the list and of tests"
                              onClicked: sec.page.apply("resolver_hide", {id: row.r.id, hidden: !row.r.hidden}) }
                        Btn { visible: row.r.kind !== "network"; text: "Make a copy"
                              tip: "Start a resolver of your own from this one's servers"
                              onClicked: resolverEditor.begin(row.r.resolver, true) }
                        Btn { visible: row.r.source !== "built in"; text: "Change"; tip: "Change this resolver's details"
                              onClicked: resolverEditor.begin(row.r.resolver, false) }
                        Btn { visible: row.r.source !== "built in"
                              text: row.r.source === "yours" ? "Remove" : "Undo my change"
                              tip: row.r.source === "yours" ? "Remove this resolver" : "Go back to the built-in version of this resolver"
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
                        font.family: "Consolas"; font.pixelSize: Math.round(12 * theme.text); color: theme.c.tx2
                        wrapMode: Text.WrapAnywhere; textFormat: Text.PlainText
                    }
                }
            }
        }
    }
}
