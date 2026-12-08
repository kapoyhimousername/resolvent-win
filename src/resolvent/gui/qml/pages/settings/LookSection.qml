// Light or dark, and where Resolvent keeps its files.
import QtQuick
import QtQuick.Layouts
import "../../parts"

ColumnLayout {
    property var page: null
    Layout.fillWidth: true
    spacing: 16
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
}
