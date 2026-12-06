// The sidebar: brand, pages, and the footer with the version and the author.
import QtQuick
import QtQuick.Layouts
import "parts"

Item {
    id: side
    objectName: "region"     // the layout check keeps every text inside it
    property bool compact: false
    property string page: "test"
    signal navigate(string p)

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 10
        spacing: 4
        RowLayout {
            spacing: 12
            Layout.bottomMargin: 14
            Layout.topMargin: 6
            Layout.alignment: side.compact ? Qt.AlignHCenter : Qt.AlignLeft
            Logo { size: 40; Layout.preferredWidth: 40; Layout.preferredHeight: 40 }
            // The wordmark is part of the logo, like the logo image beside it, so it keeps its size when
            // Windows text is made larger (at 225% it would not fit the sidebar). Screen readers get the name
            // from the logo.
            Text { visible: !side.compact; text: "RESOLVENT"; color: theme.c.tx; font.pixelSize: 13
                   font.weight: Font.Bold; font.letterSpacing: 2.8; Accessible.ignored: true }
        }
        NavItem { text: "Test"; glyph: "\uEC4A"; compact: side.compact; Layout.fillWidth: true
                  current: side.page === "test" || side.page === "running"
                  onClicked: side.navigate(side.app && side.app.running ? "running" : "test") }
        NavItem { text: "Results"; glyph: "\uE9F9"; compact: side.compact; Layout.fillWidth: true
                  current: side.page === "results"; onClicked: side.navigate("results") }
        NavItem { text: "Settings"; glyph: "\uE713"; compact: side.compact; Layout.fillWidth: true
                  current: side.page === "settings"; onClicked: side.navigate("settings") }
        NavItem { text: "About"; glyph: "\uE946"; compact: side.compact; Layout.fillWidth: true
                  current: side.page === "about"; onClicked: side.navigate("about") }
        Item { Layout.fillHeight: true }
        ColumnLayout {
            visible: !side.compact
            spacing: 2
            Layout.leftMargin: 10
            Text { text: "Version " + backend.identity().version; color: theme.c.tx3; font.pixelSize: Math.round(12 * theme.text) }
            Text { text: "by " + backend.identity().publisher; color: theme.c.tx3; font.pixelSize: Math.round(12 * theme.text) }
        }
    }
    property var app: null
}
