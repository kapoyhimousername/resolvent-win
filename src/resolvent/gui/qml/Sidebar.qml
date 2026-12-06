// The sidebar: brand, pages, and the footer with the version and the author.
import QtQuick
import QtQuick.Layouts
import "parts"

Item {
    id: side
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
            // The smallest drawn icon size that covers 40 px at this screen's scaling, decoded at the exact
            // physical size, so the logo stays sharp at 100% to 200% and beyond.
            Image {
                readonly property real px: 40 * Screen.devicePixelRatio
                readonly property int file: [40, 48, 64, 96, 256, 512].find(function (s) { return s >= px - 0.5 }) || 512
                source: "qrc:/icons/resolvent-" + file + ".png"
                sourceSize.width: Math.ceil(px); sourceSize.height: Math.ceil(px)
                smooth: true; mipmap: true
                Layout.preferredWidth: 40; Layout.preferredHeight: 40; Accessible.name: "Resolvent"
            }
            Text { visible: !side.compact; text: "RESOLVENT"; color: theme.c.tx; font.pixelSize: 13
                   font.weight: Font.Bold; font.letterSpacing: 2.8 }
        }
        NavItem { text: "Test"; glyph: ""; compact: side.compact; Layout.fillWidth: true
                  current: side.page === "test" || side.page === "running"
                  onClicked: side.navigate(side.app && side.app.running ? "running" : "test") }
        NavItem { text: "Results"; glyph: ""; compact: side.compact; Layout.fillWidth: true
                  current: side.page === "results"; onClicked: side.navigate("results") }
        NavItem { text: "Settings"; glyph: ""; compact: side.compact; Layout.fillWidth: true
                  current: side.page === "settings"; onClicked: side.navigate("settings") }
        NavItem { text: "About"; glyph: ""; compact: side.compact; Layout.fillWidth: true
                  current: side.page === "about"; onClicked: side.navigate("about") }
        Item { Layout.fillHeight: true }
        ColumnLayout {
            visible: !side.compact
            spacing: 2
            Layout.leftMargin: 10
            Text { text: "Version " + backend.identity().version; color: theme.c.tx3; font.pixelSize: 12 }
            Text { text: "by " + backend.identity().publisher; color: theme.c.tx3; font.pixelSize: 12 }
        }
    }
    property var app: null
}
