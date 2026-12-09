// The color theme, motion, and the folders Resolvent saves to.
import QtQuick
import QtQuick.Layouts
import "../../parts"

ColumnLayout {
    property var page: null
    Layout.fillWidth: true
    spacing: 16
    Card {
        Layout.fillWidth: true
        Heading { eyebrow: "Appearance"; title: "Theme"
                  helpTitle: "What does Automatic do?"
                  helpBody: "Automatic matches the light or dark mode set in Windows, and changes when Windows changes. Light and Dark stay fixed." }
        Flow {
            Layout.fillWidth: true; spacing: 8
            Repeater {
                model: [{id: "auto", name: "Automatic", sub: "Matches Windows", tip: "Changes with the light or dark mode in Windows"},
                        {id: "light", name: "Light", sub: "", tip: ""}, {id: "dark", name: "Dark", sub: "", tip: ""}]
                delegate: CheckChip {
                    required property var modelData
                    title: modelData.name; sub: modelData.sub; tip: modelData.tip
                    on: theme.mode === modelData.id
                    onFlip: { theme.setMode(modelData.id); backend.saveUi({theme: modelData.id}) }
                }
            }
        }
        Btn { text: "Open Windows color settings"; glyph: "\uE713"; tip: "Settings > Personalization > Colors, where light or dark mode and transparency effects are set"; onClicked: backend.openSettings("colors") }
    }
    Card {
        Layout.fillWidth: true
        Heading { eyebrow: "Appearance"; title: "Motion"
                  helpTitle: "Why follow Windows?"
                  helpBody: "Some people get dizzy or distracted when things on screen move. Windows has a setting for this, Animation effects, and Resolvent follows it unless you choose here. Reduced keeps short fades and drops sliding, bouncing, flipping tiles and the radar sweep. With Battery Saver on, the moving loops stop to save power." }
        Flow {
            Layout.fillWidth: true; spacing: 8
            Repeater {
                model: [{id: "system", name: "Follow Windows", sub: motion.systemReduced ? "Animation effects are off" : "Animation effects are on",
                         tip: "Settings > Accessibility > Visual effects > Animation effects"},
                        {id: "full", name: "Full", sub: "Every animation", tip: ""},
                        {id: "reduced", name: "Reduced", sub: "Short fades only", tip: ""}]
                delegate: CheckChip {
                    required property var modelData
                    title: modelData.name; sub: modelData.sub; tip: modelData.tip
                    on: motion.choice === modelData.id
                    onFlip: { motion.setChoice(modelData.id); backend.saveUi({motion: modelData.id}) }
                }
            }
        }
    }
    Card {
        Layout.fillWidth: true
        Heading { eyebrow: "Storage"; title: "Files and folders"
                  helpTitle: "Where are tests and settings saved?"
                  helpBody: "Each test is saved in its own folder in Documents\\Resolvent\\runs. Settings, added resolvers, domain lists and network names are saved in %APPDATA%\\Resolvent. Uninstalling Resolvent keeps both folders." }
        BtnRow {
            Btn { text: "Open results folder"; glyph: "\uE838"; tip: "Documents\\Resolvent. Each test has its own folder in runs."; onClicked: backend.openFolder(backend.paths().reports) }
            Btn { text: "Open settings folder"; glyph: "\uE838"; tip: "%APPDATA%\\Resolvent, with settings, added resolvers, domain lists and network names"; onClicked: backend.openFolder(backend.paths().settings) }
        }
    }
}
