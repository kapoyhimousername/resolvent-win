// About: the logo beside the version, what the app is, and how to reach the author. Seven presses on the version
// number open the dialog for the hidden section (Main.qml, knock).
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../parts"

Page {
    id: pg
    objectName: "aboutPage"
    property var app: null
    readonly property var me: backend.identity()

    // One contact: an icon, the name, the address, and the whole line opens it.
    component Contact: AbstractButton {
        id: ct
        property string glyph: ""
        property string label: ""
        property string value: ""
        property string url: ""
        Layout.fillWidth: true
        implicitHeight: Math.max(46, ctRow.implicitHeight + 14)
        hoverEnabled: true; enabled: url !== ""
        focusPolicy: url !== "" ? Qt.StrongFocus : Qt.NoFocus
        Accessible.name: label + ", " + value
        onClicked: backend.openUrl(url)
        background: Rectangle { radius: 10; color: ct.down ? theme.c.track : ct.hovered ? theme.c.well : "transparent"; FocusRing { control: ct; round: 10 } }
        contentItem: Item {
            implicitHeight: ctRow.implicitHeight
            RowLayout {
                id: ctRow
                anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; leftMargin: 8; rightMargin: 8 }
                spacing: 12
                Glyph { code: ct.glyph; size: 18; color: theme.c.acc }
                GridLayout {
                    id: ctWords
                    Layout.fillWidth: true
                    columns: ctRow.width >= 400 * theme.text ? 2 : 1
                    columnSpacing: 12; rowSpacing: 0
                    Text { text: ct.label; color: theme.c.tx2; font.pixelSize: Math.round(13 * theme.text); Layout.preferredWidth: ctWords.columns === 2 ? 130 * theme.text : -1; Layout.fillWidth: ctWords.columns === 1; wrapMode: Text.Wrap }
                    Text { text: ct.value; color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold; Layout.fillWidth: true; wrapMode: Text.WrapAtWordBoundaryOrAnywhere }
                }
                Glyph { visible: ct.url !== ""; code: "out"; size: 14; color: theme.c.tx3 }
            }
        }
    }

    ColumnLayout {
        width: Math.min(pg.availableWidth - 48, 680)
        x: (pg.availableWidth - width) / 2
        spacing: 16
        Item { Layout.preferredHeight: 8 }
        // the feature card of this page, over a dot grid and a constellation
        Card {
            level: 3
            Layout.fillWidth: true
            deco: DecoField { anchors.fill: parent; clipRadius: 14; fade: Math.max(width, height) * 0.55 }
            GridLayout {
                Layout.fillWidth: true
                columns: parent && parent.width >= 380 * theme.text ? 2 : 1
                columnSpacing: 20; rowSpacing: 12
                Logo { size: 88; Layout.preferredWidth: 88; Layout.preferredHeight: 88; Layout.alignment: Qt.AlignTop }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 4
                    Text { text: pg.me.name; color: theme.c.tx; font.family: theme.display; font.pixelSize: Math.round(30 * theme.text); font.weight: Font.ExtraBold; Layout.fillWidth: true; wrapMode: Text.Wrap }
                    AbstractButton {
                        id: version
                        objectName: "versionNumber"
                        implicitWidth: versionText.implicitWidth; implicitHeight: versionText.implicitHeight + 6
                        focusPolicy: Qt.TabFocus
                        Accessible.name: "Version " + pg.me.version
                        onClicked: { if (motion.on) nudge.restart(); if (pg.app) pg.app.knock() }
                        NumberAnimation { id: nudge; target: versionText; property: "scale"; from: 0.94; to: 1; duration: motion.normal; easing.type: Easing.OutBack; easing.overshoot: 3 }
                        contentItem: Shimmer { id: versionText; text: "Version " + pg.me.version; size: 14; weight: Font.DemiBold; color: theme.c.tx2
                                               run: pg.visible && !!pg.app && pg.app.reminding }
                        background: FocusRing { control: version; round: 6 }
                    }
                    Para { text: "Resolvent measures how fast and reliable DNS servers are on this PC's network. It recommends DNS servers for each of your devices." }
                }
            }
        }
        Card {
            Layout.fillWidth: true
            gap: 6
            Heading { eyebrow: "Contact"; title: "Made by " + pg.me.author
                      helpTitle: "What should a problem report include?"
                      helpBody: "Attach the test folder. To find it, open Results, select the test, and select Open test folder." }
            ColumnLayout {
                Layout.fillWidth: true; spacing: 0
                Contact { glyph: "mail"; label: "Email"; value: pg.me.email; url: "mailto:" + pg.me.email }
                Contact { glyph: "globe"; label: "Facebook"; value: "Facebook profile"; url: pg.me.facebook }
                Contact { glyph: "info"; label: "Discord"; value: pg.me.discord }
                Contact { glyph: "page"; label: "Source and manual"; value: "Resolvent on GitHub"; url: pg.me.repo }
            }
        }
        Card {
            Layout.fillWidth: true
            Heading { eyebrow: "Privacy and license"; title: "No account and no usage data"
                      helpTitle: "Does Resolvent contact other servers?"
                      helpBody: "Only what a test needs, as the manual lists. It does not check for updates." }
            Para { text: "Test results stay on this PC, in " + backend.shortPaths.reports + ". Resolvent is free software under the GNU General Public License, version 3." }
            Para { small: true; text: pg.me.copyright }
        }
        Item { Layout.preferredHeight: 16 }
    }
}
