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
                  helpBody: "Automatic follows the light or dark mode of " + backend.system + ". Light and Dark stay fixed." }
        Flow {
            Layout.fillWidth: true; spacing: 8
            Repeater {
                model: [{id: "auto", name: "Automatic", sub: "Matches " + backend.system, tip: "Changes with the light or dark mode of " + backend.system},
                        {id: "light", name: "Light", sub: "", tip: ""}, {id: "dark", name: "Dark", sub: "", tip: ""}]
                delegate: CheckChip {
                    required property var modelData
                    title: modelData.name; sub: modelData.sub; tip: modelData.tip
                    on: theme.mode === modelData.id
                    onFlip: { theme.setMode(modelData.id); backend.saveUi({theme: modelData.id}) }
                }
            }
        }
        Btn { visible: backend.windows; text: "Open Windows color settings"; glyph: "settings"; tip: "Opens Settings > Personalization > Colors for light or dark mode and transparency effects"; onClicked: backend.openSettings("colors") }
    }
    Card {
        Layout.fillWidth: true
        Heading { eyebrow: "Appearance"; title: "Motion"
                  helpTitle: "Why follow " + backend.system + "?"
                  helpBody: "Movement on screen makes some people dizzy or distracted. Resolvent follows the Animation effects setting of " + backend.system + " unless you choose here. Reduced keeps short fades and removes all other movement. Battery Saver stops the moving loops to save power." }
        Flow {
            Layout.fillWidth: true; spacing: 8
            Repeater {
                model: [{id: "system", name: "Follow " + backend.system, sub: motion.systemReduced ? "Animation effects are off" : "Animation effects are on",
                         tip: "The setting is under Accessibility in the settings of " + backend.system},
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
                  helpBody: "Each test is saved in its own folder in " + backend.shortPaths.reports + ". Settings, added resolvers, domain lists and network names are saved in " + backend.shortPaths.settings + ". Uninstalling Resolvent keeps both folders." }
        BtnRow {
            Btn { text: "Open results folder"; glyph: "folder"; tip: "Each test has its own folder in runs"; onClicked: backend.openFolder(backend.paths().reports) }
            Btn { text: "Open settings folder"; glyph: "folder"; tip: "Settings, added resolvers, domain lists and network names"; onClicked: backend.openFolder(backend.paths().settings) }
        }
    }
}
