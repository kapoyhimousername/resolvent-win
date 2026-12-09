// About: the banner, the version, and how to reach the author.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../parts"

ScrollView {
    id: pg
    property var app: null
    readonly property var me: backend.identity()
    contentWidth: availableWidth
    clip: true
    ColumnLayout {
        width: Math.min(pg.availableWidth - 48, 720)
        x: (pg.availableWidth - width) / 2
        spacing: 16
        Item { Layout.preferredHeight: 8 }
        // the logo on a stage: the feature card of this page, over a dot grid and a constellation
        Card {
            level: 3
            Layout.fillWidth: true
            pad: 28
            deco: DecoField { anchors.fill: parent; clipRadius: 14; fade: Math.max(width, height) * 0.55 }
            Image {
                source: "qrc:/brand/about-banner.png"
                Layout.alignment: Qt.AlignHCenter
                Layout.preferredWidth: Math.min(parent.width, 360)
                Layout.preferredHeight: Layout.preferredWidth * sourceSize.height / Math.max(1, sourceSize.width)
                fillMode: Image.PreserveAspectFit
                smooth: true; mipmap: true
                Accessible.name: "Resolvent"
            }
        }
        Card {
            Layout.fillWidth: true
            Heading { eyebrow: "About"; title: pg.me.name + " " + pg.me.version
                      helpTitle: "Does Resolvent collect any data?"
                      helpBody: "No. Resolvent has no account, sends no usage data, and does not check for updates. Test results stay in your Documents folder. The user manual is in the docs folder on GitHub." }
            Para { text: "Resolvent measures how fast and reliable DNS resolvers are on the network this PC uses, and recommends DNS servers for each of your devices." }
            Para { text: "Made by " + pg.me.author + "." }
            Para { small: true; text: pg.me.copyright }
        }
        Card {
            Layout.fillWidth: true
            Heading { eyebrow: "Contact"; title: "Contact the author"
                      helpTitle: "What should a problem report include?"
                      helpBody: "Include the test folder, so the result can be checked. To find it, open Results, select the test, and choose Open test folder." }
            GridLayout {
                id: contact
                // Labels beside their buttons when both fit the card, otherwise each label above its button.
                readonly property real need: Math.max(l1.implicitWidth, l2.implicitWidth, l3.implicitWidth, l4.implicitWidth)
                                             + Math.max(b1.implicitWidth, b2.implicitWidth, b4.implicitWidth) + columnSpacing
                Layout.fillWidth: true
                // the card body's width (set by anchors), not the grid's own: the grid's width follows its columns,
                // so testing it here would keep the first, one-column answer
                columns: parent && parent.width >= need ? 2 : 1
                columnSpacing: 16; rowSpacing: 8
                Text { id: l1; text: "Email"; color: theme.c.tx3; font.pixelSize: Math.round(13 * theme.text) }
                Btn { id: b1; text: pg.me.email; glyph: "\uE715"; tip: "Opens a new message in your mail app"; onClicked: backend.openUrl("mailto:" + pg.me.email) }
                Text { id: l2; text: "Facebook"; color: theme.c.tx3; font.pixelSize: Math.round(13 * theme.text) }
                Btn { id: b2; text: "Facebook profile"; glyph: "\uE8A7"; tip: pg.me.facebook; onClicked: backend.openUrl(pg.me.facebook) }
                Text { id: l3; text: "Discord"; color: theme.c.tx3; font.pixelSize: Math.round(13 * theme.text) }
                Text { text: pg.me.discord; color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold }
                Text { id: l4; text: "Source code and manual"; color: theme.c.tx3; font.pixelSize: Math.round(13 * theme.text) }
                Btn { id: b4; text: "Resolvent on GitHub"; glyph: "\uE8A7"; tip: pg.me.repo; onClicked: backend.openUrl(pg.me.repo) }
            }
        }
        Item { Layout.preferredHeight: 16 }
    }
}
