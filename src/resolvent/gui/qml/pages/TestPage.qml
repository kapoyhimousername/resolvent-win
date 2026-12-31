// The main screen: the network Resolvent found, what to test, and Start. The choices are lines that open in place.
// The panel at the right keeps the estimate and the one main button in view. Where there is no room beside the page,
// it becomes a bar of glass that floats at the bottom.
// The router section (RouterPage.qml) uses the same page with scope "router", its own settings and its own header.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../parts"
import "test"

Item {
    id: pg
    objectName: "testPage"
    property var app: null
    property string scope: "main"                       // "main" or "router": whose settings and choices these are
    property var cat: app ? app.catalog : null
    readonly property var net: app && app.detected ? app.detected.network : null
    readonly property var snap: app && app.detected ? app.detected.snapshot : null
    readonly property var wifi: app && app.detected ? app.detected.wifi : null
    readonly property bool hasIpv6: !!net && net.ipv6 && scope === "main"
    property var barred: ({})                           // protocol -> why it cannot be tested here
    property bool ready: true                           // the page around it allows a start
    property string notReady: ""                        // why not
    property Component header: null                     // the router section's own cards, above the choices
    property bool closed: false                         // the whole page is gray and leads to My router
    function protoName(p) { return ({udp: "UDP", tcp: "TCP", dot: "DoT", doh: "DoH", doh3: "DoH3", doq: "DoQ"})[p] || p }

    // ---- choices
    property string profile: cat ? cat.settings.default_profile : "standard"
    property var protocols: cat ? cat.settings.default_protocols.slice() : ["udp", "doh"]
    property string family: "ipv4"
    property var picked: []
    property var estimates: ({})      // profile -> estimate
    property var skipped: []
    property bool chosen: false       // the picks were made once: a new catalog (after a change in Settings) keeps them
    readonly property var defaults: cat ? cat.resolvers.filter(function (r) { return r["default"] }).map(function (r) { return r.id }) : []
    onCatChanged: if (cat) {
        var ids = cat.resolvers.map(function (r) { return r.id })
        if (!chosen) {
            var kept = backend.loadUi()["choices_" + scope]     // what was chosen last time, where it still exists
            picked = restored(kept, cat.resolvers)
            family = kept && kept.family && scope === "main" ? kept.family : scope === "main" ? cat.settings.default_family : "ipv4"
            if (kept && kept.protocols && kept.protocols.length) protocols = kept.protocols
            if (kept && kept.profile) profile = kept.profile
            chosen = true
        } else {
            picked = picked.filter(function (id) { return ids.indexOf(id) >= 0 })
        }
        if (!cat.profiles.some(function (p) { return p.name === pg.profile })) profile = cat.settings.default_profile
        refresh()
    }
    // The resolvers picked last time that still exist, and the ones that became defaults since then. The first test builds
    // of 3.0.0 did not note their defaults: whoever had just those 12 selected gets the new defaults.
    function restored(kept, all) {
        var ids = all.map(function (r) { return r.id })
        var now = all.filter(function (r) { return r["default"] }).map(function (r) { return r.id })       // not `defaults`: it may not have followed yet
        if (!kept || !kept.picked) return now
        var old = kept.picked.filter(function (id) { return ids.indexOf(id) >= 0 })
        if (!kept.defaults) return old.length === 12 && old.every(function (id) { return now.indexOf(id) >= 0 }) ? now : old
        return old.concat(now.filter(function (id) { return kept.defaults.indexOf(id) < 0 && old.indexOf(id) < 0 }))
    }
    onNetChanged: if (net && family !== "ipv4" && !hasIpv6) family = "ipv4"
    onBarredChanged: refresh()

    readonly property string budget: net && net.kind === "mobile" && scope === "main" ? "mobile" : "household"
    function usable() { return protocols.filter(function (p) { return !barred[p] }) }
    function choices() { return {resolvers: picked, protocols: usable(), family: family, budget: budget} }
    function refresh() { estTimer.restart() }
    function changed() {
        var keep = {}; keep["choices_" + scope] = {picked: picked, protocols: protocols, family: family, profile: profile, defaults: defaults}
        backend.saveUi(keep)
        refresh()
    }
    Timer {
        id: estTimer; interval: 250
        onTriggered: {
            if (!pg.cat || !pg.app) return
            pg.cat.profiles.forEach(function (p) {
                pg.app.call("estimate", {profile: p.name, choices: pg.choices(), scope: pg.scope}, function (ok, d) {
                    if (!ok) return
                    var e = Object.assign({}, pg.estimates); e[p.name] = d.estimate; pg.estimates = e
                    if (p.name === pg.profile) pg.skipped = d.skipped
                })
            })
        }
    }
    function toggle(list, v) {
        var l = list.slice(); var i = l.indexOf(v)
        if (i >= 0) l.splice(i, 1); else l.push(v)
        return l
    }
    // 4 min, 59 min, 1 hour, 1.5 hours, 7 hours (half hours only, never "7.0").
    function minutes(s) {
        if (s < 3570) return Math.max(1, Math.round(s / 60)) + " min"
        var h = Math.round(s / 1800) / 2
        return h + (h === 1 ? " hour" : " hours")
    }
    readonly property var est: estimates[profile] || null
    readonly property bool canStart: net && ready && !closed && picked.length > 0 && usable().length > 0
                                     && est && est.units > 0 && !(app && app.running)
    // Why Start is gray, in a few words.
    readonly property string why: canStart ? "" : !net ? "Reading the network" : closed ? "Use My router on this network" : !ready ? notReady
        : app && app.running ? "A test is running" : picked.length === 0 ? "Select at least 1 resolver" : usable().length === 0 ? "Select at least 1 protocol"
        : !est ? "Working out the length" : est.units === 0 ? "Nothing to test with these choices" : ""
    readonly property string skippedText: skipped.length === 0 ? ""
        : (skipped.length === 1 ? "1 combination is not tested. " : skipped.length + " combinations are not tested. For example, ")
          + skipped[0].name + " over " + protoName(skipped[0].protocol) + ". " + skipped[0].reason + (/[.]$/.test(skipped[0].reason) ? "" : ".")
    function start() { if (canStart) app.startChecks(profile, choices(), scope) }

    // ---- layout
    readonly property real panelWidth: Math.round(240 * Math.min(1.5, theme.text))
    readonly property bool wide: width >= 560 * theme.text + panelWidth + 20 && width >= 830 && height >= 470 * theme.text
    readonly property real column: Math.min((wide ? width - panelWidth - 20 : width) - 48, 1000)
    readonly property real cardInner: column - 40
    function openAll(on) { [resolversFold, protocolsFold, familyFold, listsFold, prepareFold, wifiFold].forEach(function (f) { f.open = on }) }   // for the layout check

    Page {
        id: view
        anchors { left: parent.left; top: parent.top; bottom: parent.bottom; right: pg.wide ? panel.left : parent.right }
        below: pg.wide ? 0 : bar.height + 20
        ColumnLayout {
            width: pg.column
            x: pg.wide ? Math.max(24, (view.width - width) / 2) : (view.width - width) / 2
            spacing: 16
            Item { Layout.preferredHeight: 8 }

            Loader { visible: active; active: pg.header !== null; sourceComponent: pg.header; Layout.fillWidth: true }

            // ------------------------------------------------------------ on the owner's router: this page is not the right one
            Card {
                visible: pg.closed
                Heading { eyebrow: "My router"; title: "This network has its own test"
                          helpTitle: "Why is this page gray?"
                          helpBody: "The router on this network answers every DNS lookup itself. A normal test would only measure the router. My router tests its servers directly." }
                Btn { text: "Open My router"; glyph: "router"; accent: true; onClicked: pg.app.page = "router" }
            }

            NetworkCard { pg: pg; visible: pg.scope === "main"; enabled: !pg.closed; opacity: pg.closed ? 0.5 : 1 }

            // ------------------------------------------------------------ what to test
            Card {
                level: 3                    // choosing and starting the test is what this page is for
                enabled: !pg.closed; opacity: pg.closed ? 0.5 : 1
                gap: 14
                Heading {
                    level: 3
                    eyebrow: "Test"
                    title: "Test length"
                    helpTitle: "Which test length should I use?"
                    helpBody: "Use Standard for most tests. A recommendation needs 4 Standard or Thorough tests on the same network: 2 at peak hours and 2 off-peak, on at least 2 different days. Thorough tests every address of each resolver over UDP, DoT and DoH. Use it when Standard results are close. Quick gives early results in a few minutes. Overnight runs a short round every hour for 8 hours. Quick and Overnight do not count toward a recommendation."
                }
                LengthTiles { pg: pg }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 0
                    Fold {
                        id: resolversFold
                        first: true
                        glyph: "server"; title: "Resolvers"
                        now: pg.picked.length + " selected" + (pg.cat && pg.picked.length === pg.defaults.length
                             && pg.defaults.every(function (id) { return pg.picked.indexOf(id) >= 0 }) ? ", the defaults" : "")
                        warn: pg.picked.length === 0
                        helpTitle: "Which resolvers are tested?"
                        helpBody: "Each selected resolver is tested over the selected protocols it supports. Automatic DNS is the set of servers your router gives devices. Keep it selected. Without it, the results cannot say how much a change would gain."
                        ResolverPicker { pg: pg }
                    }
                    Fold {
                        id: protocolsFold
                        glyph: "lock"; title: "Protocols"
                        now: pg.usable().length ? pg.cat ? ["udp", "tcp", "dot", "doh", "doh3", "doq"].filter(function (p) { return pg.usable().indexOf(p) >= 0 }).map(pg.protoName).join(", ") : "" : "None selected"
                        warn: pg.usable().length === 0
                        GridLayout {
                            Layout.fillWidth: true
                            columns: pg.cardInner >= 6 * 118 * theme.text ? 6 : pg.cardInner >= 3 * 128 * theme.text ? 3 : 2
                            columnSpacing: 8; rowSpacing: 8
                            uniformCellWidths: true
                            Repeater {
                                model: [
                                    {id: "udp", name: "UDP", port: "port 53", tip: "Unencrypted DNS over UDP. Routers and most devices use it by default."},
                                    {id: "tcp", name: "TCP", port: "port 53", tip: "Unencrypted DNS over TCP. Devices fall back to it for large answers."},
                                    {id: "dot", name: "DoT", port: "TCP port 853", tip: "DNS over TLS (encrypted). Android's Private DNS uses it."},
                                    {id: "doh", name: "DoH", port: "TCP port 443", tip: "DNS over HTTPS (encrypted). Browsers, iPhones and Windows 11 can use it."},
                                    {id: "doh3", name: "DoH3", port: "UDP port 443", tip: "DNS over HTTP/3 (encrypted). Some networks block it."},
                                    {id: "doq", name: "DoQ", port: "UDP port 853", tip: "DNS over QUIC (encrypted). Some networks block it."}
                                ]
                                delegate: CheckChip {
                                    required property var modelData
                                    Layout.fillWidth: true; Layout.fillHeight: true
                                    title: modelData.name; sub: pg.barred[modelData.id] || modelData.port; tip: modelData.tip
                                    enabled: !pg.barred[modelData.id]
                                    on: enabled && pg.protocols.indexOf(modelData.id) >= 0
                                    onFlip: { pg.protocols = pg.toggle(pg.protocols, modelData.id); pg.changed() }
                                }
                            }
                        }
                    }
                    Fold {
                        id: familyFold
                        glyph: "globe"; title: "Internet protocol"
                        now: ({ipv4: "IPv4 only", ipv6: "IPv6 only", both: "IPv4 and IPv6"})[pg.family]
                        helpTitle: "When is IPv6 available?"
                        helpBody: "Resolvent sends real lookups over IPv6 when it reads the network. The IPv6 choices are gray when no answer comes back. An IPv6 address alone does not mean that IPv6 works."
                        Flow {
                            Layout.fillWidth: true
                            spacing: 8
                            Repeater {
                                model: [{id: "ipv4", name: "IPv4 only", tip: "Tests the IPv4 address of each server. Recommended for most networks."},
                                        {id: "ipv6", name: "IPv6 only", tip: "Tests the IPv6 address of each server"},
                                        {id: "both", name: "IPv4 and IPv6", tip: "Tests both addresses to see which is faster on this network. This takes about twice as long."}]
                                delegate: CheckChip {
                                    required property var modelData
                                    title: modelData.name
                                    tip: modelData.tip
                                    sub: modelData.id === "ipv4" || pg.hasIpv6 ? "" : pg.scope === "router" ? "The router answers IPv6 lookups itself" : "IPv6 does not work on this network"
                                    enabled: modelData.id === "ipv4" || pg.hasIpv6
                                    on: pg.family === modelData.id
                                    onFlip: { pg.family = modelData.id; pg.changed() }
                                }
                            }
                        }
                    }
                    Fold {
                        id: listsFold
                        readonly property var sets: pg.cat ? pg.cat.domain_sets : []
                        readonly property var active: sets.filter(function (s) { return s["default"] })
                        glyph: "list"; title: "Domain lists"
                        now: active.length + " of " + sets.length + " on, " + theme.count(active.reduce(function (n, s) { return n + s.names }, 0), "domain")
                        helpTitle: "What are the domain lists for?"
                        helpBody: "The test looks up real domains from these lists. Lists that match what your household opens make the result fit your home. Every list that is on is used in every test."
                        Flow {
                            Layout.fillWidth: true; spacing: 8
                            Repeater { model: listsFold.sets
                                       delegate: Tag { required property var modelData
                                                       tone: modelData["default"] ? "acc" : "mute"; text: (modelData.title || modelData.id) + "  " + modelData.names
                                                       tip: modelData.description + (modelData["default"] ? "" : " This list is off.") } }
                        }
                        BtnRow { Btn { text: "Edit lists"; glyph: "edit"; tip: "Opens the domain lists in Settings"; onClicked: pg.app.openSettings("names", pg.scope) } }
                    }
                    Fold {
                        id: wifiFold
                        visible: !!pg.wifi && pg.wifi.present !== undefined && !!pg.snap && !!pg.snap.adapter && pg.snap.adapter.kind === "wifi"
                        glyph: "wifi"; title: "Wi-Fi"
                        now: !pg.wifi || pg.wifi.access === "denied" ? "Details unavailable"
                             : [pg.wifi.signal_quality != null ? "signal " + pg.wifi.signal_quality + "%" : "", pg.wifi.band || "", pg.wifi.channel != null ? "channel " + pg.wifi.channel : ""].filter(function (t) { return t !== "" }).join(", ")
                        warn: !!pg.wifi && pg.wifi.signal_quality != null && pg.wifi.signal_quality < 40
                        helpTitle: "Why are Wi-Fi details shown?"
                        helpBody: "A weak signal or a crowded channel slows every server at random moments. These details help explain unusual results. They are saved with each test and change no score." + (backend.windows ? " Windows shows them only to apps with location access." : "")
                        Para {
                            visible: !!pg.wifi && pg.wifi.access === "denied"
                            text: "To show signal strength, band and channel, turn on Let desktop apps access your location in Windows Settings. Tests run without it."
                        }
                        Btn { visible: !!pg.wifi && pg.wifi.access === "denied"; text: "Open location settings"; glyph: "place"; tip: "Opens Windows Settings > Privacy & security > Location"
                              onClicked: backend.openSettings("location") }
                        Flow {
                            visible: !!pg.wifi && pg.wifi.access === "ok"
                            Layout.fillWidth: true; spacing: 8
                            Tag { visible: !!pg.wifi && pg.wifi.signal_quality != null; tone: "acc"
                                  text: pg.wifi ? "Signal " + pg.wifi.signal_quality + "%" + (pg.wifi.rssi_dbm != null ? " (" + pg.wifi.rssi_dbm + " dBm)" : "") : ""
                                  tip: "Above 70% is a strong signal. Below 40% can make results vary from minute to minute." }
                            Tag { visible: !!pg.wifi && pg.wifi.phy !== ""; tone: "mute"; text: pg.wifi ? pg.wifi.phy || "" : "" }
                            Tag { visible: !!pg.wifi && pg.wifi.tx_mbps != null; tone: "mute"; text: pg.wifi && pg.wifi.tx_mbps != null ? "Link rate " + Math.round(pg.wifi.tx_mbps) + " Mbit/s" : "" }
                        }
                    }
                    Fold {
                        id: prepareFold
                        glyph: "check"; title: "Before you test"
                        now: "Pause downloads and keep the PC awake"
                        helpTitle: "Why prepare the PC?"
                        helpBody: "Downloads, streaming and updates share the connection with the test and slow every server at random moments. The buttons open the matching settings of " + backend.system + ". They change nothing by themselves."
                        Para { text: "Keep the PC awake and plugged in. Pause downloads and updates. Close apps that stream or sync files. Resolvent checks for antivirus web protection, VPNs, ad blockers and DNS apps when you start." }
                        PrepareButtons { pg: pg }
                    }
                }
            }
            Item { Layout.preferredHeight: 16 }
        }
    }

    // ---------------------------------------------------------------- the panel at the right
    StartPanel {
        id: panel
        pg: pg
        visible: pg.wide
        opacity: pg.closed ? 0.6 : 1
        anchors { right: parent.right; top: parent.top; bottom: parent.bottom; rightMargin: 20; topMargin: 24; bottomMargin: 20 }
        width: pg.panelWidth
    }
    // ---------------------------------------------------------------- the floating bar
    StartBar {
        id: bar
        pg: pg
        visible: !pg.wide
        source: view
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom; leftMargin: 14; rightMargin: 14; bottomMargin: 12 }
    }
}
