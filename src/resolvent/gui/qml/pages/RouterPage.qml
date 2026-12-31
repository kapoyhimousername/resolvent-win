// My router: the hidden section for the owner's network (docs/router-test.md). First the setup, then the same page as
// a normal test, with the router's state above it and settings of its own.
import QtQuick
import QtQuick.Layouts
import "../parts"
import "router"

Item {
    id: rp
    objectName: "routerPage"
    property var app: null
    readonly property var st: app ? app.router : ({open: false})
    readonly property bool setUp: !!st.set_up
    property bool renew: false              // the passwords or the key are entered again
    property bool checking: false
    property string error: ""
    function check() {
        if (checking || !setUp) return
        checking = true; error = ""
        app.call("router_check", {}, function (ok, d) { rp.checking = false; if (ok) rp.app.setRouter(d); else rp.error = String(d).replace(/^\w+: /, "") })
    }
    onVisibleChanged: if (visible && setUp && !st.ready && !(app && app.running)) check()

    Page {
        id: setup
        anchors.fill: parent
        visible: rp.st.open && (!rp.setUp || rp.renew)
        ColumnLayout {
            width: Math.min(setup.availableWidth - 48, 640)
            x: (setup.availableWidth - width) / 2
            spacing: 16
            Item { Layout.preferredHeight: 8 }
            RouterSetup { page: rp }
            Item { Layout.preferredHeight: 16 }
        }
    }
    TestPage {
        anchors.fill: parent
        visible: rp.setUp && !rp.renew
        objectName: "routerTestPage"
        app: rp.app
        scope: "router"
        cat: rp.app ? rp.app.routerCatalog : null
        barred: rp.st.barred || {}
        ready: !!rp.st.ready && !rp.checking
        notReady: rp.checking ? "Checking the router" : "The router is not ready"
        header: Component { RouterCard { page: rp } }
    }
}
