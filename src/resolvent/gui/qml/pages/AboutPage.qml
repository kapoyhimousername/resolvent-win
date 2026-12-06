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
        Image {
            source: "qrc:/brand/about-banner.png"
            Layout.alignment: Qt.AlignHCenter
            Layout.preferredWidth: Math.min(parent.width, 360)
            Layout.preferredHeight: Layout.preferredWidth * sourceSize.height / Math.max(1, sourceSize.width)
            fillMode: Image.PreserveAspectFit
            smooth: true; mipmap: true
            Accessible.name: "Resolvent"
        }
        Card {
            Layout.fillWidth: true
            Heading { eyebrow: "About"; title: pg.me.name + " " + pg.me.version
                      helpBody: "Resolvent has no account, no telemetry, and no update check. The user manual is in the repository's docs folder." }
            Para { text: "Resolvent measures DNS resolvers on the network this PC is connected to, and recommends what to set on each of your devices." }
            Para { text: "Made by " + pg.me.author + "." }
            Para { small: true; text: pg.me.copyright }
        }
        Card {
            Layout.fillWidth: true
            Heading { eyebrow: "Contact"; title: "Get in touch"
                      helpBody: "For a problem with a test, include the test's folder (Results, Open the test folder) so the results can be checked." }
            GridLayout {
                // On a narrow window each label sits above its button.
                Layout.fillWidth: true
                columns: pg.availableWidth < 520 * theme.text ? 1 : 2
                columnSpacing: 16; rowSpacing: 8
                Text { text: "Email"; color: theme.c.tx3; font.pixelSize: Math.round(13 * theme.text) }
                Btn { text: pg.me.email; glyph: "\uE715"; tip: "Write an email in your mail app"; onClicked: backend.openUrl("mailto:" + pg.me.email) }
                Text { text: "Facebook"; color: theme.c.tx3; font.pixelSize: Math.round(13 * theme.text) }
                Btn { text: "Open the Facebook profile"; glyph: "\uE71B"; tip: "Opens in your browser"; onClicked: backend.openUrl(pg.me.facebook) }
                Text { text: "Discord"; color: theme.c.tx3; font.pixelSize: Math.round(13 * theme.text) }
                Text { text: pg.me.discord; color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold }
                Text { text: "Source code"; color: theme.c.tx3; font.pixelSize: Math.round(13 * theme.text) }
                Btn { text: "Open the repository"; glyph: "\uE71B"; tip: "The source code and the manual on GitHub, in your browser"; onClicked: backend.openUrl(pg.me.repo) }
            }
        }
        Item { Layout.preferredHeight: 16 }
    }
}
