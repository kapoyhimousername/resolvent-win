// Settings, in sections: the resolver list, the names a test looks up, the websites it times, the devices
// the verdicts are written for, speed limits and scoring with the Custom test length, and the look and files.
// Every form is checked as you type, and Save stays off while anything is wrong. The engine checks again
// before it writes anything.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../parts"
import "settings"

ScrollView {
    id: pg
    objectName: "settingsPage"
    property var app: null
    property string section: "resolvers"
    property var list: []             // resolver_list
    property var st: null             // settings_get
    property string error: ""
    property string note: ""
    readonly property real inner: Math.min(availableWidth - 48, 960) - 40
    readonly property var sections: [
        {id: "resolvers", name: "Resolvers", tip: "Add, edit or hide the resolvers a test can include"},
        {id: "names", name: "Domains", tip: "Lists of domains that each test looks up"},
        {id: "websites", name: "Websites", tip: "Websites timed over HTTPS, and zones for uncached lookups"},
        {id: "devices", name: "Devices", tip: "Your devices and their current DNS servers, for per-device recommendations"},
        {id: "limits", name: "Limits and scoring", tip: "Lookup speed limits, the Custom test, and scoring rules"},
        {id: "look", name: "Appearance and files", tip: "Color theme and the folders Resolvent uses"}]
    function load() {
        app.call("resolver_list", {}, function (ok, d) { if (ok) pg.list = d; else pg.error = d })
        app.call("settings_get", {}, function (ok, d) { if (ok) pg.st = d; else pg.error = d })
    }
    // Save through the engine. Settings replies carry the new settings, resolver replies the new catalog.
    // Either way the catalog is read again, so the Test page shows the change at once.
    function apply(cmd, params, done) {
        error = ""; note = ""
        app.call(cmd, params, function (ok, d) {
            if (!ok) { pg.error = d; if (done) done(false, d); return }
            if (d && d.limits !== undefined) pg.st = d
            pg.app.call("config", {}, function (ok2, c) { if (ok2) pg.app.catalog = c })
            app.call("resolver_list", {}, function (ok3, l) { if (ok3) pg.list = l })
            pg.note = "Saved."
            if (done) done(true, d)
        })
    }
    function show(id) { section = id }
    onVisibleChanged: if (visible && app && app.catalog) load()
    Connections { target: resolverEditor; function onSaved() { pg.load() } }
    contentWidth: availableWidth
    clip: true
    ColumnLayout {
        width: Math.min(pg.availableWidth - 48, 960)
        x: (pg.availableWidth - width) / 2
        spacing: 16
        Item { Layout.preferredHeight: 8 }
        // the page header: the title over a faint constellation strip (the resolvers and networks it sets up)
        Item {
            Layout.fillWidth: true
            implicitHeight: settingsTitle.implicitHeight + 12
            DecoField { anchors.fill: parent; anchors.leftMargin: parent.width * 0.35; centerX: width * 0.6; centerY: height * 0.5
                        fade: Math.max(width * 0.55, 60); nodes: 16; seed: 3; strength: 1.3 }
            Text { id: settingsTitle; text: "Settings"; color: theme.c.tx; font.pixelSize: Math.round(26 * theme.text); font.weight: Font.Bold
                   width: parent.width; wrapMode: Text.Wrap; anchors.verticalCenter: parent.verticalCenter }
        }
        Seg { items: pg.sections; current: pg.section; onPicked: function (id) { pg.section = id } }
        Rectangle {
            visible: pg.error !== "" || pg.note !== ""
            Layout.fillWidth: true
            implicitHeight: msg.implicitHeight + 16
            radius: 6
            color: pg.error !== "" ? theme.c.redBg : theme.c.grnBg
            Text { id: msg; anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 12 }
                   text: pg.error !== "" ? pg.error : pg.note; wrapMode: Text.Wrap
                   color: pg.error !== "" ? theme.c.red : theme.c.grn; font.pixelSize: Math.round(13 * theme.text) }
        }
        // the sections in one column, so a change of section slides the new one in from its side of the tabs
        ColumnLayout {
            id: sectionHost
            Layout.fillWidth: true
            spacing: 0
            Swap { target: sectionHost; index: pg.sections.map(function (x) { return x.id }).indexOf(pg.section); vertical: false }
            ResolversSection { visible: pg.section === "resolvers"; page: pg }
            NamesSection { visible: pg.section === "names"; page: pg }
            WebsitesSection { visible: pg.section === "websites"; page: pg }
            DevicesSection { visible: pg.section === "devices"; page: pg }
            LimitsSection { visible: pg.section === "limits"; page: pg }
            LookSection { visible: pg.section === "look"; page: pg }
        }
        Item { Layout.preferredHeight: 16 }
    }
}
