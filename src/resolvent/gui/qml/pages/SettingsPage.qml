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
        {id: "resolvers", name: "Resolvers", tip: "The resolvers a test can include: built-in ones and your own"},
        {id: "names", name: "Names", tip: "The lists of names a test looks up"},
        {id: "websites", name: "Websites", tip: "Websites timed over HTTPS, and the zones for names no cache holds"},
        {id: "devices", name: "Devices", tip: "Your devices and the servers they use now, for the verdicts"},
        {id: "limits", name: "Limits and scoring", tip: "Speed limits, the Custom test length, and how tests are scored"},
        {id: "look", name: "Look and files", tip: "Light or dark, and where Resolvent keeps its files"}]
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
        Text { text: "Settings"; color: theme.c.tx; font.pixelSize: Math.round(24 * theme.text); font.weight: Font.DemiBold
               Layout.fillWidth: true; wrapMode: Text.Wrap }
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
        ResolversSection { visible: pg.section === "resolvers"; page: pg }
        NamesSection { visible: pg.section === "names"; page: pg }
        WebsitesSection { visible: pg.section === "websites"; page: pg }
        DevicesSection { visible: pg.section === "devices"; page: pg }
        LimitsSection { visible: pg.section === "limits"; page: pg }
        LookSection { visible: pg.section === "look"; page: pg }
        Item { Layout.preferredHeight: 16 }
    }
}
