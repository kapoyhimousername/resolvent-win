// The main screen: the network Resolvent found, what to test, and Start.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../parts"

ScrollView {
    id: pg
    objectName: "testPage"
    property var app: null
    readonly property var net: app && app.detected ? app.detected.network : null
    readonly property var snap: app && app.detected ? app.detected.snapshot : null
    readonly property var wifi: app && app.detected ? app.detected.wifi : null
    readonly property var cat: app ? app.catalog : null
    function protoName(p) { return ({udp: "UDP", tcp: "TCP", dot: "DoT", doh: "DoH", doh3: "DoH3", doq: "DoQ"})[p] || p }
    contentWidth: availableWidth
    clip: true
    // The width inside a card on this page (page column minus the card padding).
    readonly property real cardInner: Math.min(availableWidth - 48, 1100) - 40

    // ---- choices
    property string profile: cat ? cat.settings.default_profile : "standard"
    property var protocols: cat ? cat.settings.default_protocols.slice() : ["udp", "doh"]
    property string family: "ipv4"
    property var picked: []
    property var estimates: ({})      // profile -> estimate
    property var skipped: []
    property bool chosen: false       // the picks were made once: a new catalog (after a change in Settings) keeps them
    onCatChanged: if (cat) {
        var ids = cat.resolvers.map(function (r) { return r.id })
        if (!chosen) {
            picked = cat.resolvers.filter(function (r) { return r["default"] }).map(function (r) { return r.id })
            family = cat.settings.default_family
            chosen = true
        } else {
            picked = picked.filter(function (id) { return ids.indexOf(id) >= 0 })
        }
        if (!cat.profiles.some(function (p) { return p.name === pg.profile })) profile = cat.settings.default_profile
        refresh()
    }
    onNetChanged: if (net && family !== "ipv4" && !net.ipv6) family = "ipv4"

    readonly property string budget: net && net.kind === "mobile" ? "mobile" : "household"
    function choices() { return {resolvers: picked, protocols: protocols, family: family, budget: budget} }
    function refresh() { estTimer.restart() }
    Timer {
        id: estTimer; interval: 250
        onTriggered: {
            if (!pg.cat || !pg.app) return
            pg.cat.profiles.forEach(function (p) {
                pg.app.call("estimate", {profile: p.name, choices: pg.choices()}, function (ok, d) {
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
    readonly property bool canStart: net && !net.locked && picked.length > 0 && protocols.length > 0
                                     && est && est.units > 0 && !(app && app.running)

    ColumnLayout {
        width: Math.min(pg.availableWidth - 48, 1100)
        x: (pg.availableWidth - width) / 2
        spacing: 16
        Item { Layout.preferredHeight: 8 }

        // ---------------------------------------------------------------- the network
        Card {
            Layout.fillWidth: true
            Heading {
                eyebrow: "Current network"
                title: pg.net ? pg.net.name : "Reading the network"
                helpTitle: "How Resolvent recognizes networks"
                helpBody: "Resolvent reads the network when it starts and whenever Windows reports a change. It recognizes a network by its router's hardware (MAC) address and its internet provider, never by the router's address alone, so results from the same network line up across tests even when two networks use the same addresses."
            }
            Flow {
                Layout.fillWidth: true
                spacing: 8
                Tag { visible: !!pg.net; tone: pg.net && pg.net.ipv6 ? "ok" : "mute"
                      text: pg.net && pg.net.ipv6 ? "IPv4 and IPv6" : "IPv4 only" }
                Tag { visible: !!pg.net && pg.net.cloudflare_site !== ""; tone: "mute"
                      text: pg.net ? "Nearest Cloudflare site: " + pg.net.cloudflare_site : "" }
            }
            Rectangle {
                visible: !!pg.net && pg.net.locked
                Layout.fillWidth: true
                implicitHeight: lockText.implicitHeight + 24
                radius: 6; color: theme.c.track; border.color: theme.c.stroke2
                RowLayout {
                    anchors.fill: parent; anchors.margins: 12; spacing: 10
                    Glyph { code: "\uE946"; size: 18; color: theme.c.tx2; Layout.alignment: Qt.AlignTop }
                    Para { id: lockText; text: pg.net ? pg.net.lock_reason : "" }
                }
            }
            PathDiagram {
                visible: !!pg.snap && !!pg.net
                nodes: !pg.snap || !pg.net ? [] : [
                    {glyph: ({wifi: "\uE701", ethernet: "\uE839", mobile: "\uE8EA"})[pg.snap.adapter ? pg.snap.adapter.kind : ""] || "\uE968",
                     title: "This PC", sub: !pg.snap.adapter ? "" : (function (a) {
                         var kind = ({wifi: "Wi-Fi", ethernet: "Cable", mobile: "Mobile data"})[a.kind] || ""
                         return kind && kind !== a.name ? kind + " (" + a.name + ")" : a.name })(pg.snap.adapter),
                     tip: "The connection Windows uses to reach the internet"},
                    {glyph: "\uE968", title: pg.snap.hotspot || "Router", sub: pg.snap.gateway + (pg.snap.gateway_mac ? "\n" + pg.snap.gateway_mac.toUpperCase() : ""),
                     tip: "Resolvent tells routers apart by their hardware (MAC) address, so two networks that use the same addresses are never mixed up"},
                    {glyph: "\uE774", title: "Internet provider", sub: pg.net.provider && pg.net.provider.shown ? pg.net.provider.shown : "Not known",
                     tip: "Found by asking Team Cymru which network your public address belongs to. Providers move a home's public address between their own networks (PLDT also uses Smart Broadband's, for example), so Resolvent counts them all as one provider and the same network."},
                    {glyph: "\uE8F1", title: "This network's DNS", sub: (pg.snap.network_dns || []).join(", ") || "Not handed out",
                     tip: "The DNS servers this network hands out by DHCP. They are tested as \"This network's DNS\"."}]
            }
            Rectangle {   // mobile data is metered: say how much the chosen test uses
                visible: !!pg.net && pg.net.kind === "mobile" && !pg.net.locked
                Layout.fillWidth: true
                implicitHeight: meteredText.implicitHeight + 24
                radius: 6; color: theme.c.ambBg; border.color: theme.c.amb
                RowLayout {
                    anchors.fill: parent; anchors.margins: 12; spacing: 10
                    Glyph { code: "\uE7BA"; size: 18; color: theme.c.amb; Layout.alignment: Qt.AlignTop }
                    Para { id: meteredText
                           text: "This is mobile data, which is usually metered. " + (pg.est ? "The chosen test uses about " + pg.est.data_mb + " MB. " : "")
                                 + "Tests run at a lighter pace here so they do not crowd the phone's connection." }
                }
            }
            BtnRow {
                Btn { text: "Scan again"; glyph: "\uE72C"; tip: "Read the network settings again"
                      onClicked: { pg.app.detected = null; pg.app.detect() } }
                Btn { visible: !!pg.net; text: "Edit this network"; glyph: "\uE70F"
                      tip: "Change the name, the type (home or mobile data), and the peak hours"
                      onClicked: pg.app.editNetwork(pg.net) }
            }
        }

        // ---------------------------------------------------------------- DNS typed into Windows
        Card {
            visible: !!pg.snap && !!pg.snap.adapter && pg.snap.adapter.dns_manual
            Layout.fillWidth: true
            border.color: theme.c.ambBg
            Heading {
                eyebrow: "DNS on this PC"
                title: "You typed DNS servers into Windows"
                helpBody: "Resolvent sends every test query straight to each resolver, so this setting does not change the results. It tests the servers this network hands out as \"This network's DNS\", because those are what your other devices use."
            }
            Para { text: pg.snap && pg.snap.adapter ? "Windows uses " + pg.snap.dns.join(", ") + ". "
                       + (pg.snap.adapter.dns_dhcp.length ? "This network hands out " + pg.snap.adapter.dns_dhcp.join(", ") + ", and those are tested as this network's DNS."
                                                          : "Resolvent could not read the servers this network hands out, so it tests the ones Windows uses.") : "" }
            Btn { text: "Open Wi-Fi settings"; glyph: "\uE701"; tip: "Settings > Network & internet > Wi-Fi. The DNS servers are under your network's properties."; onClicked: backend.openSettings("wifi") }
        }

        // ---------------------------------------------------------------- Wi-Fi details
        Card {
            visible: !!pg.wifi && pg.wifi.present !== undefined && !!pg.snap && !!pg.snap.adapter && pg.snap.adapter.kind === "wifi"
            Layout.fillWidth: true
            Heading {
                eyebrow: "Wi-Fi"
                title: pg.wifi && pg.wifi.access === "denied" ? "Wi-Fi details are hidden" : "Wi-Fi signal"
                helpBody: "Windows shares Wi-Fi details only with apps that may use location. The details help explain slow results, and they do not change any score."
            }
            Para {
                visible: !!pg.wifi && pg.wifi.access === "denied"
                text: "Turn on \"Let desktop apps access your location\" in Windows to see the signal, band, and channel here. Testing works without it."
            }
            Btn { visible: !!pg.wifi && pg.wifi.access === "denied"; text: "Open Location settings"; glyph: "\uE81D"; tip: "Turn on Let desktop apps access your location"
                  onClicked: backend.openSettings("location") }
            Flow {
                visible: !!pg.wifi && pg.wifi.access === "ok"
                Layout.fillWidth: true; spacing: 8
                Tag { visible: !!pg.wifi && pg.wifi.signal_quality != null; tone: "acc"
                      text: pg.wifi ? "Signal " + pg.wifi.signal_quality + "%" + (pg.wifi.rssi_dbm != null ? " (" + pg.wifi.rssi_dbm + " dBm)" : "") : "" }
                Tag { visible: !!pg.wifi && pg.wifi.band !== ""; tone: "cy"; text: pg.wifi ? pg.wifi.band : "" }
                Tag { visible: !!pg.wifi && pg.wifi.channel != null; tone: "mute"; text: pg.wifi ? "Channel " + pg.wifi.channel : "" }
                Tag { visible: !!pg.wifi && pg.wifi.phy !== ""; tone: "mute"; text: pg.wifi ? pg.wifi.phy : "" }
            }
        }

        // ---------------------------------------------------------------- test settings
        Card {
            Layout.fillWidth: true
            Heading {
                eyebrow: "Test"
                title: "Test settings"
                helpTitle: "Choosing a test length"
                helpBody: "Standard is the length to decide with. Do two Standard tests at peak and two off-peak, on two different days. Quick gives a first impression. Thorough asks every popular name and every address, which narrows the ranges when Standard results are close."
            }
            Text { text: "Test length"; color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold }
            // Four tiles in a row when there is room, otherwise two by two (never three and one), all the
            // same width, and the tiles in a row the same height.
            GridLayout {
                Layout.fillWidth: true
                columns: pg.cardInner >= 4 * 170 * theme.text ? 4 : pg.cardInner >= 2 * 150 * theme.text ? 2 : 1
                columnSpacing: 10; rowSpacing: 10
                uniformCellWidths: true
                Repeater {
                    model: pg.cat ? pg.cat.profiles.filter(function (p) { return p.name !== "custom" }) : []
                    delegate: AbstractButton {
                        id: pb
                        required property var modelData
                        readonly property bool on: pg.profile === modelData.name
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.maximumWidth: 260 * theme.text
                        implicitHeight: contentItem.implicitHeight + 24
                        padding: 12
                        hoverEnabled: true
                        Accessible.name: modelData.title
                        ToolTip.visible: hovered; ToolTip.delay: 500; ToolTip.text: modelData.description
                        onClicked: { pg.profile = modelData.name; pg.refresh() }
                        focusPolicy: Qt.StrongFocus
                        background: Rectangle {
                            radius: 8; color: pb.on ? theme.c.solid : theme.c.card2
                            border.color: pb.on ? theme.c.acc : theme.c.stroke; border.width: pb.on ? 2 : 1
                            FocusRing { control: pb; round: 8 }
                        }
                        contentItem: ColumnLayout {
                            spacing: 2
                            Text { text: pg.estimates[pb.modelData.name] ? "About " + pg.minutes(pg.estimates[pb.modelData.name].total_s) : "Estimating"
                                   color: theme.c.tx; font.pixelSize: Math.round(17 * theme.text); font.weight: Font.Bold; Layout.fillWidth: true; wrapMode: Text.Wrap }
                            Text { text: pb.modelData.title; color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold }
                            Text { text: pb.modelData.rounds > 1 ? pb.modelData.rounds + " rounds, one every " + pb.modelData.round_interval_min + " min"
                                         : pb.modelData.name === "standard" ? "The length to decide with" : pb.modelData.name === "quick" ? "A first impression" : "Narrows close results"
                                   color: theme.c.tx2; font.pixelSize: Math.round(12 * theme.text); Layout.fillWidth: true; wrapMode: Text.Wrap }
                        }
                    }
                }
            }
            // Custom: your own length, under the four fixed ones. Its tests can be compared, but Decide does
            // not count them, because their length can change from test to test.
            RowLayout {
                id: customRow
                readonly property var prof: pg.cat ? pg.cat.profiles.filter(function (p) { return p.name === "custom" })[0] || null : null
                Layout.fillWidth: true
                spacing: 10
                AbstractButton {
                    id: cb
                    visible: !!customRow.prof
                    readonly property bool on: pg.profile === "custom"
                    Layout.fillWidth: true
                    implicitHeight: cbText.implicitHeight + 20
                    padding: 10
                    hoverEnabled: true
                    focusPolicy: Qt.StrongFocus
                    Accessible.name: "Custom"
                    ToolTip.visible: hovered; ToolTip.delay: 500; ToolTip.text: "Your own test length, set in Settings. Decide does not count it."
                    onClicked: { pg.profile = "custom"; pg.refresh() }
                    background: Rectangle { radius: 8; color: cb.on ? theme.c.solid : theme.c.card2
                                            border.color: cb.on ? theme.c.acc : theme.c.stroke; border.width: cb.on ? 2 : 1
                                            FocusRing { control: cb; round: 8 } }
                    contentItem: Text {
                        id: cbText
                        wrapMode: Text.Wrap; color: theme.c.tx2; font.pixelSize: Math.round(12 * theme.text)
                        text: "<b>Custom</b>, " + (pg.estimates.custom ? "about " + pg.minutes(pg.estimates.custom.total_s) : "estimating")
                              + ". Can be compared, not counted in Decide."
                        textFormat: Text.StyledText
                    }
                }
                Para { visible: !customRow.prof; small: true; Layout.fillWidth: true
                       text: "Want a different length? Set up Custom in Settings. Its tests can be compared, but Decide does not count them." }
                Btn { text: customRow.prof ? "Change Custom" : "Set up Custom"; glyph: "\uE713"
                      tip: "Settings, Limits and scoring: the Custom test length"; onClicked: pg.app.openSettings("limits") }
            }
            Text { text: "Protocols"; color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold; Layout.topMargin: 6 }
            Flow {
                Layout.fillWidth: true
                spacing: 8
                Repeater {
                    model: [
                        {id: "udp", name: "UDP", port: "port 53", tip: "Plain DNS, the way most devices ask."},
                        {id: "tcp", name: "TCP", port: "port 53", tip: "Plain DNS over a TCP connection, used for large answers."},
                        {id: "dot", name: "DoT", port: "TCP port 853", tip: "DNS over TLS. Android's Private DNS uses it."},
                        {id: "doh", name: "DoH", port: "TCP port 443", tip: "DNS over HTTPS. Browsers, iPhones, and Windows 11 use it."},
                        {id: "doh3", name: "DoH3", port: "UDP port 443", tip: "DNS over HTTP/3 (QUIC). Some networks block it."},
                        {id: "doq", name: "DoQ", port: "UDP port 853", tip: "DNS over QUIC. Some networks block it."}
                    ]
                    delegate: CheckChip {
                        required property var modelData
                        title: modelData.name; sub: modelData.port; tip: modelData.tip
                        on: pg.protocols.indexOf(modelData.id) >= 0
                        onFlip: { pg.protocols = pg.toggle(pg.protocols, modelData.id); pg.refresh() }
                    }
                }
            }
            Text { text: "Internet protocol"; color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold; Layout.topMargin: 6 }
            Flow {
                Layout.fillWidth: true
                spacing: 8
                Repeater {
                    model: [{id: "ipv4", name: "IPv4 only", tip: "Test each resolver's IPv4 addresses"},
                            {id: "ipv6", name: "IPv6 only", tip: "Test each resolver's IPv6 addresses"},
                            {id: "both", name: "IPv4 and IPv6", tip: "Test both, to see whether one is faster on this network"}]
                    delegate: CheckChip {
                        required property var modelData
                        title: modelData.name
                        tip: modelData.tip
                        sub: modelData.id !== "ipv4" && pg.net && !pg.net.ipv6 ? "This network has no IPv6" : ""
                        enabled: modelData.id === "ipv4" || (pg.net && pg.net.ipv6)
                        on: pg.family === modelData.id
                        onFlip: { pg.family = modelData.id; pg.refresh() }
                    }
                }
            }
        }

        // ---------------------------------------------------------------- resolvers
        Card {
            Layout.fillWidth: true
            Heading {
                eyebrow: "Test"
                title: "Resolvers to test (" + pg.picked.length + ")"
                helpBody: "Each resolver is tested over every protocol it offers from the ones you picked above. \"This network's DNS\" is the line to beat: it is what your devices use when nothing else is set."
            }
            BtnRow {
                Btn { text: "Select the defaults"; tip: "Pick the recommended resolvers"; onClicked: { pg.picked = pg.cat.resolvers.filter(function (r) { return r["default"] }).map(function (r) { return r.id }); pg.refresh() } }
                Btn { text: "Select none"; tip: "Clear the list"; onClicked: { pg.picked = []; pg.refresh() } }
            }
            GridLayout {
                Layout.fillWidth: true
                // Columns and row width come from the page width, never from the rows themselves, so a row
                // that moves its tags cannot change the grid it sits in (that would loop).
                readonly property real room: pg.cardInner
                columns: Math.max(1, Math.floor(room / (330 * theme.text)))
                columnSpacing: 8; rowSpacing: 8
                Repeater {
                    model: pg.cat ? pg.cat.resolvers : []
                    delegate: ResolverRow {
                        required property var modelData
                        Layout.fillWidth: true
                        Layout.fillHeight: true     // rows side by side share one height
                        room: (parent.room - 8 * (parent.columns - 1)) / parent.columns
                        resolver: modelData
                        on: pg.picked.indexOf(modelData.id) >= 0
                        onFlip: { pg.picked = pg.toggle(pg.picked, modelData.id); pg.refresh() }
                    }
                }
            }
        }

        // ---------------------------------------------------------------- for a fair test
        Card {
            Layout.fillWidth: true
            Heading {
                eyebrow: "Before you start"; title: "For a fair test"
                helpBody: "Anything else that uses the network or the PC during a test makes every resolver look slower at random moments. These buttons open the matching Windows page. None of them changes anything by itself."
            }
            Para { text: "Keep the PC awake and plugged in, pause downloads and updates, and close apps that stream or sync. The safety checks that follow cover antivirus, VPNs, ad blockers, and DNS apps." }
            BtnRow {
                Btn { text: "Power and sleep"; glyph: "\uE7E8"
                      tip: "Make sure the PC does not sleep during the test. Overnight tests need sleep set to Never while plugged in."
                      onClicked: backend.openSettings("power") }
                Btn { text: "Windows Update"; glyph: "\uE777"
                      tip: "Pause updates for the length of the test, so a download does not start in the middle."
                      onClicked: backend.openSettings("update") }
                Btn { text: pg.snap && pg.snap.adapter && pg.snap.adapter.kind === "ethernet" ? "Ethernet settings" : "Wi-Fi settings"
                      glyph: pg.snap && pg.snap.adapter && pg.snap.adapter.kind === "ethernet" ? "\uE839" : "\uE701"
                      tip: "The DNS servers Windows uses on this network are set here, under the network's properties."
                      onClicked: backend.openSettings(pg.snap && pg.snap.adapter && pg.snap.adapter.kind === "ethernet" ? "ethernet" : "wifi") }
                Btn { text: "Network adapters"; glyph: "\uE968"
                      tip: "Advanced network settings: every adapter, and the DNS settings of each one."
                      onClicked: backend.openSettings("adapters") }
                Btn { text: "VPN"; glyph: "\uE705"; tip: "Disconnect any VPN before the test."
                      onClicked: backend.openSettings("vpn") }
                Btn { text: "Windows Security"; glyph: "\uEA18"; tip: "Check which antivirus is active."
                      onClicked: backend.openSettings("security") }
                Btn { text: "Task Manager"; glyph: "\uF120"
                      tip: "See which apps use the network (Processes tab, Network column) and close them for the test."
                      onClicked: backend.openTaskManager() }
            }
        }

        // ---------------------------------------------------------------- start
        Card {
            Layout.fillWidth: true
            GridLayout {
                Layout.fillWidth: true
                columns: width < 560 ? 1 : 2
                columnSpacing: 16; rowSpacing: 12
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2
                    Text { text: pg.est ? "About " + pg.minutes(pg.est.total_s) + ", " + pg.est.queries.toLocaleString(Qt.locale(), "f", 0)
                                         + " queries to " + pg.est.units + " resolver addresses, about " + pg.est.data_mb + " MB of data"
                                       : "Choose at least one resolver and one protocol."
                           color: theme.c.tx; font.pixelSize: Math.round(14 * theme.text); font.weight: Font.DemiBold; wrapMode: Text.Wrap; Layout.fillWidth: true }
                    Para { small: true; visible: pg.skipped.length > 0
                           text: (pg.skipped.length === 1 ? "One resolver and protocol pair is left out: "
                                                           : pg.skipped.length + " resolver and protocol pairs are left out, for example ")
                                 + (pg.skipped.length ? pg.skipped[0].name + " " + pg.protoName(pg.skipped[0].protocol) + ": " + pg.skipped[0].reason : "") + "." }
                }
                Btn {
                    text: "Start the test"; glyph: "\uE768"; accent: true
                    enabled: pg.canStart
                    tip: pg.net && pg.net.locked ? "Testing is turned off on this network" : "Four safety checks come first"
                    onClicked: pg.app.startChecks(pg.profile, pg.choices())
                }
            }
        }
        Item { Layout.preferredHeight: 16 }
    }
}
