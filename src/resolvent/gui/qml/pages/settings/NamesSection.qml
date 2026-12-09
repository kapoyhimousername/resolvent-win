// The lists of names a test looks up. Each list can be opened and edited: every line is checked as you
// type, names are cleaned up (a pasted site address becomes its name), and Save stays off while a line has
// an error. Names that no resolver answered in your recent tests are marked, so you can take them out.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../parts"

ColumnLayout {
    id: sec
    objectName: "namesSection"
    property var page: null
    property string editing: ""       // the id of the list being edited, "+" for a new list
    property var checked: ({lines: [], names: [], errors: 0})
    property var form: ({})
    Layout.fillWidth: true
    spacing: 16
    readonly property var sets: page && page.st ? page.st.sets : []
    readonly property var dead: page && page.st ? page.st.dead_names : []
    function deadIn(names) { return dead.filter(function (d) { return names.indexOf(d.q) >= 0 }) }
    function begin(s) {
        editing = s ? s.id : "+"
        form = s ? {id: s.id, description: s.description, steered: s.steered, "default": s["default"]}
                 : {id: "", description: "", steered: true, "default": true}
        box.text = s ? s.names.join("\n") : ""
        recheck()
    }
    function openFirst() { if (sets.length) begin(sets[0]) }
    function recheck() { checked = backend.checkNames(box.text) }
    readonly property var formProblems: editing === "" ? [] : backend.checkSetting("set", form, editing === "+" ? sets.map(function (s) { return s.id }) : [])
    readonly property bool canSave: editing !== "" && checked.errors === 0 && checked.names.length > 0 && formProblems.length === 0
    function save() {
        page.apply("set_save", {set: Object.assign({}, form, {names: checked.names}), "new": editing === "+"},
                   function (ok) { if (ok) sec.editing = "" })
    }
    function removeDead() {
        var gone = dead.map(function (d) { return d.q })
        box.text = box.text.split("\n").filter(function (l) { return gone.indexOf(l.trim().toLowerCase()) < 0 }).join("\n")
    }

    // The editor for "Edit" and "Add a list", above the lists so it is in view when it opens.
    Card {
        visible: sec.editing !== ""
        Layout.fillWidth: true
        Heading { eyebrow: sec.editing === "+" ? "New list" : "Edit list"
                  title: sec.editing === "+" ? "New domain list" : (sec.form.description || sec.editing) }
        Text { visible: sec.editing === "+"; text: "List ID"; color: theme.c.tx; font.weight: Font.DemiBold
               font.pixelSize: Math.round(13 * theme.text); Layout.fillWidth: true; wrapMode: Text.Wrap }
        TextField {
            visible: sec.editing === "+"
            Layout.fillWidth: true
            text: sec.form.id || ""; placeholderText: "my-sites"; maximumLength: 40
            font.pixelSize: Math.round(13 * theme.text); color: theme.c.tx; placeholderTextColor: theme.c.tx3
            Accessible.name: "List ID"
            background: Rectangle { radius: 4; color: theme.c.card2; border.color: parent.activeFocus ? theme.c.acc : theme.c.stroke2 }
            onTextEdited: sec.form = Object.assign({}, sec.form, {id: text.trim()})
        }
        Para { visible: sec.editing === "+"; small: true; text: "Identifies the list in settings files and test results. Lowercase letters, numbers and hyphens, up to 40." }
        Text { text: "Description"; color: theme.c.tx; font.weight: Font.DemiBold; font.pixelSize: Math.round(13 * theme.text)
               Layout.fillWidth: true; wrapMode: Text.Wrap }
        TextField {
            Layout.fillWidth: true
            text: sec.form.description || ""; placeholderText: "Websites used for work"; maximumLength: 200
            font.pixelSize: Math.round(13 * theme.text); color: theme.c.tx; placeholderTextColor: theme.c.tx3
            Accessible.name: "What the list is for"
            background: Rectangle { radius: 4; color: theme.c.card2; border.color: parent.activeFocus ? theme.c.acc : theme.c.stroke2 }
            onTextEdited: sec.form = Object.assign({}, sec.form, {description: text})
            onTextChanged: if (!activeFocus) cursorPosition = 0
        }
        Flow {
            Layout.fillWidth: true; spacing: 8
            CheckChip { title: "Use in built-in tests"; sub: "Off: only a Custom test that selects it uses it"; on: !!sec.form["default"]
                        tip: "Quick, Standard, Thorough and Overnight tests look up every list that has this on"
                        onFlip: sec.form = Object.assign({}, sec.form, {"default": !sec.form["default"]}) }
            CheckChip { title: "Location-dependent answers"; sub: "Checks which website server each answer points to"; on: !!sec.form.steered
                        tip: "Turn on for websites served from content delivery networks, which is most large sites. Each server's answer is checked for distance to the nearest website server."
                        onFlip: sec.form = Object.assign({}, sec.form, {steered: !sec.form.steered}) }
        }
        Text { text: "Domains, one per line"; color: theme.c.tx; font.weight: Font.DemiBold
               font.pixelSize: Math.round(13 * theme.text); Layout.fillWidth: true; wrapMode: Text.Wrap }
        TextBox {
            id: box
            Layout.fillWidth: true
            rows: 8
            label: "Domains, one per line"
            bad: sec.checked.errors > 0
            onEdited: sec.recheck()
        }
        LineChecks {
            rows: sec.checked.lines.filter(function (l) { return l.error !== "" || l.note !== "" }).slice(0, 30).map(function (l) {
                return {number: l.line, text: l.text, ok: l.error === "", words: l.error || l.note, note: ""} })
        }
        Para { small: true
               text: theme.count(sec.checked.names.length, "domain") + " will be saved" + (sec.checked.errors ? ". " + sec.checked.errors + (sec.checked.errors === 1 ? " line needs" : " lines need") + " a fix first." : ". A pasted website address keeps only its domain.") }
        Repeater {
            model: sec.formProblems
            delegate: Para { required property var modelData; small: true; color: theme.c.red; text: modelData.error }
        }
        Para { visible: sec.deadIn(sec.checked.names).length > 0; small: true; color: theme.c.amb
               text: "No server returned an address for " + sec.deadIn(sec.checked.names).map(function (d) { return d.q }).join(", ") + " in recent tests." }
        BtnRow {
            Btn { text: "Save list"; accent: true; glyph: "\uE74E"; enabled: sec.canSave; tip: "Tests from now on use the saved list"; onClicked: sec.save() }
            Btn { text: "Clean up"; tip: "Rewrites each line as the domain that will be saved, and removes repeats and notes"
                  onClicked: box.text = sec.checked.names.join("\n") }
            Btn { visible: sec.deadIn(sec.checked.names).length > 0; text: "Remove domains with no answer"
                  tip: "Removes the domains that no server returned an address for in recent tests"; onClicked: sec.removeDead() }
            Btn { visible: sec.editing !== "+" && (sec.sets.filter(function (x) { return x.id === sec.editing })[0] || {}).source !== "built in"
                  text: (sec.sets.filter(function (x) { return x.id === sec.editing })[0] || {}).source === "changed" ? "Restore built-in list" : "Remove list"
                  tip: "Replaces your version of this list with the built-in one"
                  onClicked: sec.page.apply("set_remove", {id: sec.editing}, function (ok) { if (ok) sec.editing = "" }) }
            Btn { text: "Cancel"; onClicked: sec.editing = "" }
        }
    }
    Card {
        Layout.fillWidth: true
        Heading { eyebrow: "Domains"; title: "Domain lists"
                  helpTitle: "Which domains does a test look up?"
                  helpBody: "Domains from the lists that have Use in built-in tests on. The built-in lists cover websites, apps and games commonly used in the Philippines and worldwide. You can edit a built-in list, which keeps your version over it, restore it, or add your own lists, for example websites used for work." }
        Para { small: true; visible: sec.dead.length > 0
               text: sec.dead.length + (sec.dead.length === 1 ? " domain" : " domains") + " got no address from any server in the last "
                     + theme.count(sec.page && sec.page.st ? sec.page.st.recent_tests : 0, "test") + ". They are marked in their lists below. A domain with no answer cannot measure speed, so it is excluded from scores." }
        BtnRow { Btn { text: "Add list"; glyph: "\uE710"; accent: true; enabled: sec.editing === ""; onClicked: sec.begin(null) } }
        Repeater {
            model: sec.sets
            delegate: ColumnLayout {
                id: row
                required property var modelData
                readonly property var s: modelData
                readonly property var bad: sec.deadIn(s.names)
                Layout.fillWidth: true
                spacing: 6
                Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: theme.c.stroke }
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 2
                        Text { text: row.s.description; color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold
                               Layout.fillWidth: true; wrapMode: Text.Wrap }
                        Text { text: row.s.names.length + (row.s.names.length === 1 ? " domain, " : " domains, ") + (row.s["default"] ? "in built-in tests" : "Custom tests only")
                                     + ", " + (row.s.source === "changed" ? "built-in, edited" : row.s.source === "built in" ? "built-in" : "added by you")
                                     + (row.bad.length ? ", " + row.bad.length + " with no answer" : "")
                               color: row.bad.length ? theme.c.amb : theme.c.tx3; font.pixelSize: Math.round(11 * theme.text)
                               Layout.fillWidth: true; wrapMode: Text.Wrap }
                    }
                    Btn { text: "Edit"; enabled: sec.editing === ""; onClicked: sec.begin(row.s) }
                }
            }
        }
    }
}
