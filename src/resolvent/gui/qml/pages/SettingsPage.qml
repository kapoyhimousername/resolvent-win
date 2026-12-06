// Settings: how the window looks, and where Resolvent keeps its files.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../parts"

ScrollView {
    id: pg
    objectName: "settingsPage"
    property var app: null
    property var list: []
    property string error: ""
    property string namesNote: ""
    readonly property real inner: Math.min(availableWidth - 48, 900) - 40
    function load() {
        app.call("resolver_list", {}, function (ok, d) { if (ok) pg.list = d; else pg.error = d })
        app.call("names_get", {}, function (ok, d) { if (ok) namesArea.text = d.names.join("\n") })
    }
    function apply(cmd, params) {
        error = ""
        app.call(cmd, params, function (ok, d) { if (ok) { pg.app.catalog = d; pg.load() } else pg.error = d })
    }
    onVisibleChanged: if (visible && app && app.catalog) load()
    Connections { target: resolverEditor; function onSaved() { pg.load() } }
    contentWidth: availableWidth
    clip: true
    ColumnLayout {
        width: Math.min(pg.availableWidth - 48, 900)
        x: (pg.availableWidth - width) / 2
        spacing: 16
        Item { Layout.preferredHeight: 8 }
        Card {
            Layout.fillWidth: true
            Heading { eyebrow: "Look"; title: "Theme"
                      helpBody: "Automatic follows the light or dark setting in Windows. Light and Dark keep the window in one look whatever Windows uses." }
            Flow {
                Layout.fillWidth: true; spacing: 8
                Repeater {
                    model: [{id: "auto", name: "Automatic", sub: "Follow Windows", tip: "Light or dark, as set in Windows"},
                            {id: "light", name: "Light", sub: "", tip: "Always light"}, {id: "dark", name: "Dark", sub: "", tip: "Always dark"}]
                    delegate: CheckChip {
                        required property var modelData
                        title: modelData.name; sub: modelData.sub; tip: modelData.tip
                        on: theme.mode === modelData.id
                        onFlip: { theme.setMode(modelData.id); backend.saveUi({theme: modelData.id}) }
                    }
                }
            }
            Btn { text: "Open the Windows color settings"; glyph: "\uE713"; tip: "Settings > Personalization > Colors: light or dark mode and transparency effects"; onClicked: backend.openSettings("colors") }
        }
        Card {
            Layout.fillWidth: true
            Heading { eyebrow: "Files"; title: "Where Resolvent keeps things"
                      helpBody: "Test results go to your Documents folder. Your settings, your own resolvers, and the networks you named go to your app data folder. Uninstalling Resolvent leaves both in place." }
            BtnRow {
                Btn { text: "Open the results folder"; glyph: "\uE838"; tip: "Documents\\Resolvent: one folder per test"; onClicked: backend.openFolder(backend.paths().reports) }
                Btn { text: "Open the settings folder"; glyph: "\uE838"; tip: "%APPDATA%\\Resolvent: your changes, resolvers, names, and named networks"; onClicked: backend.openFolder(backend.paths().settings) }
            }
        }
        Card {
            Layout.fillWidth: true
            Heading { eyebrow: "Resolvers"; title: "The resolver list"
                      helpBody: "Hidden resolvers stay out of the Test page and out of tests. Your own resolvers are saved in the settings folder (resolvers.toml) and are tested like the built-in ones. This network's DNS is the line to beat in every test, so it cannot be hidden." }
            BtnRow {
                Btn { text: "Add a resolver"; glyph: "\uE710"; accent: true; tip: "Add a DNS resolver of your own to the list"; onClicked: resolverEditor.begin(null) }
            }
            Para { visible: pg.error !== ""; text: pg.error; color: theme.c.red }
            Repeater {
                model: pg.list
                delegate: GridLayout {
                    required property var modelData
                    readonly property bool narrow: pg.inner < 560 * theme.text
                    Layout.fillWidth: true
                    columns: narrow ? 1 : 2
                    columnSpacing: 12; rowSpacing: 4
                    ColumnLayout {
                        spacing: 0
                        Layout.fillWidth: true
                        Text { text: parent.parent.modelData.name; color: parent.parent.modelData.hidden ? theme.c.tx3 : theme.c.tx
                               font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold
                               Layout.fillWidth: true; wrapMode: Text.Wrap }
                        Text { text: parent.parent.modelData.operator + ", " + (parent.parent.modelData.source === "yours" ? "yours"
                                     : parent.parent.modelData.source === "changed" ? "built in, changed by you" : "built in")
                                     + (parent.parent.modelData.hidden ? ", hidden" : "")
                               color: theme.c.tx3; font.pixelSize: Math.round(11 * theme.text); Layout.fillWidth: true; wrapMode: Text.Wrap }
                    }
                    BtnRow {
                        Layout.fillWidth: parent.narrow
                        Layout.preferredWidth: parent.narrow ? -1 : Math.ceil(260 * theme.text)
                        end: !parent.narrow
                        Btn { visible: parent.parent.modelData.id !== "network-default"
                              text: parent.parent.modelData.hidden ? "Show" : "Hide"
                              tip: parent.parent.modelData.hidden ? "List and test this resolver again" : "Leave this resolver out of the list and of tests"
                              onClicked: pg.apply("resolver_hide", {id: parent.parent.modelData.id, hidden: !parent.parent.modelData.hidden}) }
                        Btn { visible: parent.parent.modelData.source === "yours"; text: "Change"; tip: "Change this resolver's details"
                              onClicked: resolverEditor.begin(parent.parent.modelData.resolver) }
                        Btn { visible: parent.parent.modelData.source !== "built in"
                              text: parent.parent.modelData.source === "yours" ? "Remove" : "Undo my change"
                              tip: parent.parent.modelData.source === "yours" ? "Remove this resolver" : "Go back to the built-in version of this resolver"
                              onClicked: pg.apply("resolver_remove", {id: parent.parent.modelData.id}) }
                    }
                }
            }
        }
        Card {
            Layout.fillWidth: true
            Heading { eyebrow: "Names"; title: "Your own names to test"
                      helpBody: "Every test looks up a list of popular names (sites, apps, games, Philippine services). Add names here that matter to you, for example your work's sites or a game's servers. They are tested in every test from now on." }
            Para { text: "One name per line, for example portal.example.com. Up to 500." }
            ScrollView {
                Layout.fillWidth: true
                Layout.preferredHeight: Math.ceil(140 * theme.text)
                clip: true
                TextArea {
                    id: namesArea
                    font.pixelSize: Math.round(13 * theme.text)
                    color: theme.c.tx
                    placeholderText: "portal.example.com"
                    placeholderTextColor: theme.c.tx3
                    selectByMouse: true
                    wrapMode: TextEdit.NoWrap
                    background: Rectangle { radius: 4; color: theme.c.card2; border.color: namesArea.activeFocus ? theme.c.acc : theme.c.stroke2 }
                    Accessible.name: "Your own names"
                }
            }
            BtnRow {
                Btn { text: "Save the names"; glyph: "\uE74E"; tip: "Every test from now on includes these names"
                      onClicked: {
                          pg.namesNote = ""
                          pg.app.call("names_save", {names: namesArea.text.split(/\s+/)}, function (ok, d) {
                              if (!ok) { pg.namesNote = d; return }
                              pg.app.catalog = d; pg.load(); pg.namesNote = "Saved."
                          })
                      } }
            }
            Para { visible: pg.namesNote !== ""; small: true; text: pg.namesNote }
        }
        Item { Layout.preferredHeight: 16 }
    }
}
