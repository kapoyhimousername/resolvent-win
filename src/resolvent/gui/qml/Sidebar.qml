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
    // The selection pill travels to the chosen page with a soft spring, but only right after a click or a
    // key press (intent): a window resize, the compact switch or a text size change moves it at once.
    property bool intent: false
    readonly property Item currentItem: page === "results" ? navResults : page === "settings" ? navSettings : page === "router" && navRouter.visible ? navRouter
                                        : page === "about" ? navAbout : navTest
    onPageChanged: { intent = true; intentTimer.restart() }
    Timer { id: intentTimer; interval: 700; onTriggered: side.intent = false }
    // Liquid travel: the edge that leads moves on a quick spring and the trailing edge on a slower one, so
    // the pill stretches toward the new page like a drop and then pulls itself together.
    readonly property real tTop: currentItem ? col.y + currentItem.y : 0
    readonly property real tBot: currentItem ? col.y + currentItem.y + currentItem.height : 0
    property real eTop: 0
    property real eBot: 0
    property bool goingDown: false
    onTTopChanged: { goingDown = tTop > eTop; eTop = tTop; eBot = tBot }
    onTBotChanged: eBot = tBot
    Component.onCompleted: { eTop = tTop; eBot = tBot }
    Behavior on eTop { enabled: side.intent && motion.on; SpringAnimation { spring: side.goingDown ? 2.6 : 7.5; damping: 0.42; epsilon: 0.25 } }
    Behavior on eBot { enabled: side.intent && motion.on; SpringAnimation { spring: side.goingDown ? 7.5 : 2.6; damping: 0.42; epsilon: 0.25 } }
    Rectangle {
        id: pill
        x: col.x; width: side.currentItem ? side.currentItem.width : 0
        y: side.eTop
        height: Math.max(8, side.eBot - side.eTop)
        radius: Math.min(width, height) / 2      // a capsule that stretches into a drop as it travels
        color: theme.c.accBg
        border.width: 1; border.color: Qt.alpha(theme.c.acc, theme.dark ? 0.22 : 0.18)
    }

    ColumnLayout {
        id: col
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
        NavItem { id: navTest; text: "Test"; glyph: "speed"; compact: side.compact; Layout.fillWidth: true
                  current: side.page === "test" || side.page === "running"
                  onClicked: side.navigate(side.app && side.app.running ? "running" : "test") }
        NavItem { id: navResults; text: "Results"; glyph: "results"; compact: side.compact; Layout.fillWidth: true
                  current: side.page === "results"; onClicked: side.navigate("results") }
        NavItem { id: navRouter; visible: !!side.app && side.app.router.open; text: "My router"; glyph: "router"; compact: side.compact; Layout.fillWidth: true
                  current: side.page === "router"; onClicked: side.navigate("router") }
        NavItem { id: navSettings; text: "Settings"; glyph: "settings"; compact: side.compact; Layout.fillWidth: true
                  current: side.page === "settings"; onClicked: side.navigate("settings") }
        NavItem { id: navAbout; text: "About"; glyph: "info"; compact: side.compact; Layout.fillWidth: true
                  current: side.page === "about"; onClicked: side.navigate("about")
                  Bubble { shown: reminder.on; anchors { right: parent.right; rightMargin: side.compact ? -2 : 14; top: parent.top; topMargin: side.compact ? -6 : 2 } } }
        // The free space above the version, with a faint scope at its bottom that sweeps while a test runs,
        // like the running gauge. The scope uses only spare room: it hides when the space is too short.
        Item {
            Layout.fillHeight: true
            Layout.fillWidth: true
            Radar {
                visible: !side.compact && parent.height >= 108
                width: 96; height: 96
                anchors { left: parent.left; leftMargin: 8; bottom: parent.bottom; bottomMargin: 6 }
                rings: 4; spokes: 8; strength: 0.55
                sweep: !!side.app && side.app.running
            }
        }
        ColumnLayout {
            id: foot
            // About has the version too, so the footer leaves first when large text needs the room.
            visible: !side.compact && side.height >= navAbout.y + navAbout.height + implicitHeight + 32
            spacing: 2
            Layout.leftMargin: 10
            Layout.fillWidth: true
            Shimmer { text: "Version " + backend.identity().version; color: theme.c.tx3; size: 12; run: reminder.on; Layout.fillWidth: true }
            Text { text: "by " + backend.identity().publisher; color: theme.c.tx3; font.pixelSize: Math.round(12 * theme.text)
                   Layout.fillWidth: true; wrapMode: Text.Wrap }
        }
    }
    property var app: null

    // A quiet reminder that the version number opens something. While About is open, light runs over the version
    // every few seconds. A drop of glass rises beside About 20 seconds after the start and then every 3 minutes, for
    // 8 seconds. Nothing of it shows during a test, or once the section is open.
    Item {
        id: reminder
        property bool on: false
        property int count: 0
        readonly property bool may: !!side.app && !side.app.busy && !side.app.running && !side.app.router.open && motion.mode !== "off"
        onMayChanged: if (!may) on = false
        Timer {
            interval: reminder.on ? 8000 : reminder.count === 0 ? 20000 : 3 * 60000
            running: reminder.may; repeat: true
            onTriggered: { if (!reminder.on) reminder.count += 1; reminder.on = !reminder.on }
        }
    }
    readonly property alias reminding: reminder.on
    readonly property alias inviting: reminder.may
    function remind() { reminder.on = true }        // for pictures and tests
}
