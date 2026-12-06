// Settings: how the window looks, and where Resolvent keeps its files.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../parts"

ScrollView {
    id: pg
    property var app: null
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
                    model: [{id: "auto", name: "Automatic", sub: "Follow Windows"}, {id: "light", name: "Light", sub: ""}, {id: "dark", name: "Dark", sub: ""}]
                    delegate: CheckChip {
                        required property var modelData
                        title: modelData.name; sub: modelData.sub
                        on: theme.mode === modelData.id
                        onFlip: { theme.setMode(modelData.id); backend.saveUi({theme: modelData.id}) }
                    }
                }
            }
            Btn { text: "Open the Windows color settings"; glyph: "\uE713"; onClicked: backend.openSettings("colors") }
        }
        Card {
            Layout.fillWidth: true
            Heading { eyebrow: "Files"; title: "Where Resolvent keeps things"
                      helpBody: "Test results go to your Documents folder. Your settings, your own resolvers, and the networks you named go to your app data folder. Uninstalling Resolvent leaves both in place." }
            BtnRow {
                Btn { text: "Open the results folder"; glyph: "\uE838"; onClicked: backend.openFolder(backend.paths().reports) }
                Btn { text: "Open the settings folder"; glyph: "\uE838"; onClicked: backend.openFolder(backend.paths().settings) }
            }
        }
        Item { Layout.preferredHeight: 16 }
    }
}
