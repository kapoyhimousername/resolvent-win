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
        Heading { eyebrow: sec.editing === "+" ? "New list" : "Edit the list"
                  title: sec.editing === "+" ? "A list of your own" : (sec.form.description || sec.editing) }
        Text { visible: sec.editing === "+"; text: "Id (a short name for the list)"; color: theme.c.tx; font.weight: Font.DemiBold
               font.pixelSize: Math.round(13 * theme.text); Layout.fillWidth: true; wrapMode: Text.Wrap }
        TextField {
            visible: sec.editing === "+"
            Layout.fillWidth: true
            text: sec.form.id || ""; placeholderText: "my-sites"; maximumLength: 40
            font.pixelSize: Math.round(13 * theme.text); color: theme.c.tx; placeholderTextColor: theme.c.tx3
            Accessible.name: "List id"
            background: Rectangle { radius: 4; color: theme.c.card2; border.color: parent.activeFocus ? theme.c.acc : theme.c.stroke2 }
            onTextEdited: sec.form = Object.assign({}, sec.form, {id: text.trim()})
        }
        Text { text: "What the list is for"; color: theme.c.tx; font.weight: Font.DemiBold; font.pixelSize: Math.round(13 * theme.text)
               Layout.fillWidth: true; wrapMode: Text.Wrap }
        TextField {
            Layout.fillWidth: true
            text: sec.form.description || ""; placeholderText: "Sites I use for work"; maximumLength: 200
            font.pixelSize: Math.round(13 * theme.text); color: theme.c.tx; placeholderTextColor: theme.c.tx3
            Accessible.name: "What the list is for"
            background: Rectangle { radius: 4; color: theme.c.card2; border.color: parent.activeFocus ? theme.c.acc : theme.c.stroke2 }
            onTextEdited: sec.form = Object.assign({}, sec.form, {description: text})
            onTextChanged: if (!activeFocus) cursorPosition = 0
        }
        Flow {
            Layout.fillWidth: true; spacing: 8
            CheckChip { title: "Use in every test"; sub: "Otherwise only when you pick it on the Test page"; on: !!sec.form["default"]
                        tip: "Lists used by default are in every test"
                        onFlip: sec.form = Object.assign({}, sec.form, {"default": !sec.form["default"]}) }
            CheckChip { title: "Names that resolvers route"; sub: "Answers depend on where you ask from"; on: !!sec.form.steered
                        tip: "On for sites on content networks (most sites). Their answers are checked for the closest server."
                        onFlip: sec.form = Object.assign({}, sec.form, {steered: !sec.form.steered}) }
        }
        Text { text: "Names, one per line. A pasted site address keeps only its name."; color: theme.c.tx; font.weight: Font.DemiBold
               font.pixelSize: Math.round(13 * theme.text); Layout.fillWidth: true; wrapMode: Text.Wrap }
        TextBox {
            id: box
            Layout.fillWidth: true
            rows: 8
            label: "Names, one per line"
            bad: sec.checked.errors > 0
            onEdited: sec.recheck()
        }
        LineChecks {
            rows: sec.checked.lines.filter(function (l) { return l.error !== "" || l.note !== "" }).slice(0, 30).map(function (l) {
                return {number: l.line, text: l.text, ok: l.error === "", words: l.error || l.note, note: ""} })
        }
        Para { small: true
               text: sec.checked.names.length + " names will be saved" + (sec.checked.errors ? ". " + sec.checked.errors + " lines need a change first." : ".") }
        Repeater {
            model: sec.formProblems
            delegate: Para { required property var modelData; small: true; color: theme.c.red; text: modelData.error }
        }
        Para { visible: sec.deadIn(sec.checked.names).length > 0; small: true; color: theme.c.amb
               text: "No resolver gave an address for: " + sec.deadIn(sec.checked.names).map(function (d) { return d.q }).join(", ") + "." }
        BtnRow {
            Btn { text: "Save the list"; accent: true; glyph: "\uE74E"; enabled: sec.canSave; tip: "Every test from now on uses the saved list"; onClicked: sec.save() }
            Btn { text: "Clean up"; tip: "Rewrite every line as the name that will be saved, and drop repeats and notes"
                  onClicked: box.text = sec.checked.names.join("\n") }
            Btn { visible: sec.deadIn(sec.checked.names).length > 0; text: "Take out the names that got no address"
                  tip: "Removes the names no resolver answered in your recent tests"; onClicked: sec.removeDead() }
            Btn { visible: sec.editing !== "+" && (sec.sets.filter(function (x) { return x.id === sec.editing })[0] || {}).source !== "built in"
                  text: (sec.sets.filter(function (x) { return x.id === sec.editing })[0] || {}).source === "changed" ? "Put back the built-in list" : "Remove the list"
                  tip: "Your version of this list is deleted"
                  onClicked: sec.page.apply("set_remove", {id: sec.editing}, function (ok) { if (ok) sec.editing = "" }) }
            Btn { text: "Cancel"; tip: "Close without saving"; onClicked: sec.editing = "" }
        }
    }
    Card {
        Layout.fillWidth: true
        Heading { eyebrow: "Names"; title: "Lists of names a test looks up"
                  helpBody: "A test looks up names from these lists: the sites, apps and games people here use. Lists marked as used by default are in every test. You can change a built-in list (your copy is kept over it), put it back as it came, or add lists of your own, for example your work's sites." }
        Para { small: true; visible: sec.dead.length > 0
               text: sec.dead.length + (sec.dead.length === 1 ? " name" : " names") + " got no address from any resolver in your last "
                     + (sec.page && sec.page.st ? sec.page.st.recent_tests : 0) + " tests. They are marked in their lists below. A name like that tells nothing about speed." }
        BtnRow { Btn { text: "Add a list"; glyph: "\uE710"; accent: true; tip: "A new list of names of your own"; enabled: sec.editing === ""; onClicked: sec.begin(null) } }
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
                        Text { text: row.s.names.length + " names, " + (row.s["default"] ? "used by default" : "used when you pick it")
                                     + ", " + (row.s.source === "changed" ? "built in, changed by you" : row.s.source)
                                     + (row.bad.length ? ", " + row.bad.length + " got no address" : "")
                               color: row.bad.length ? theme.c.amb : theme.c.tx3; font.pixelSize: Math.round(11 * theme.text)
                               Layout.fillWidth: true; wrapMode: Text.Wrap }
                    }
                    Btn { text: "Edit"; enabled: sec.editing === ""; tip: "See and change the names in this list"; onClicked: sec.begin(row.s) }
                }
            }
        }
    }
}
