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
                eyebrow: "Network"
                title: pg.net ? pg.net.name : "Detecting network\u2026"
                helpTitle: "How does Resolvent recognize a network?"
                helpBody: "By the router's hardware (MAC) address, and whether this PC uses Wi-Fi or a cable. On a phone hotspot or a mobile adapter, the internet provider counts too, because another SIM is another network. When the MAC address cannot be read, Resolvent uses the router's IP address, the DNS servers it hands out and the internet provider together. The network number (ASN) and the public IP address are not used, because Philippine internet providers often change both for the same home, and tests on one network should stay together."
            }
            Flow {
                Layout.fillWidth: true
                spacing: 8
                Tag { visible: !!pg.net; tone: pg.net && pg.net.ipv6 ? "ok" : "mute"
                      text: pg.net && pg.net.ipv6 ? "IPv4 and IPv6" : "IPv4 only" }
                Tag { visible: !!pg.net && pg.net.cloudflare_site !== ""; tone: "mute"
                      text: pg.net ? "Nearest Cloudflare data center: " + pg.net.cloudflare_site : ""
                      tip: "The Cloudflare data center that answers from this network. It shows roughly where your internet traffic leaves the country." }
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
                revealKey: pg.net && pg.snap ? pg.net.id + ":" + pg.snap.gateway : undefined
                nodes: !pg.snap || !pg.net ? [] : [
                    {glyph: ({wifi: "\uE701", ethernet: "\uE839", mobile: "\uE8EA"})[pg.snap.adapter ? pg.snap.adapter.kind : ""] || "\uE968",
                     title: "This PC", sub: !pg.snap.adapter ? "" : (function (a) {
                         var kind = ({wifi: "Wi-Fi", ethernet: "Cable", mobile: "Mobile data"})[a.kind] || ""
                         return kind && kind !== a.name ? kind + " (" + a.name + ")" : a.name })(pg.snap.adapter),
                     tip: "The network connection Windows uses for internet access"},
                    {glyph: "\uE968", title: pg.snap.hotspot || "Router", sub: pg.snap.gateway + (pg.snap.gateway_mac ? "\n" + pg.snap.gateway_mac.toUpperCase() : ""),
                     tip: "The router's IP address, and its hardware (MAC) address, which identifies this network"},
                    {glyph: "\uE774", title: "Internet provider", sub: pg.net.provider && pg.net.provider.shown ? pg.net.provider.shown : "Not known",
                     tip: "Identified from your public IP address and its network number (ASN). An internet provider can move your connection between several of its network numbers, and Resolvent treats them as one provider."},
                    {glyph: "\uE8F1", title: "Automatic DNS", sub: (pg.snap.network_dns || []).join(", ") || "None given",
                     tip: "The DNS servers your router gives devices when they connect. Resolvent tests them as Automatic DNS, the result to compare every other server with."}]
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
                           text: "Mobile data connection. " + (pg.est ? "The selected test uses about " + pg.est.data_mb + " MB of data. " : "")
                                 + "Tests on mobile data use lower speed limits to leave room for other traffic on the connection." }
                }
            }
            BtnRow {
                Btn { text: "Detect again"; glyph: "\uE72C"; tip: "Read the connection again, for example after you switch networks"
                      onClicked: { pg.app.detected = null; pg.app.detect() } }
                Btn { visible: !!pg.net; text: "Edit network"; glyph: "\uE70F"
                      tip: "Name, connection type and peak hours"
                      onClicked: pg.app.editNetwork(pg.net) }
            }
        }

        // ---------------------------------------------------------------- DNS typed into Windows
        Card {
            visible: !!pg.snap && !!pg.snap.adapter && pg.snap.adapter.dns_manual
            Layout.fillWidth: true
            border.color: theme.c.ambBg
            Heading {
                eyebrow: "DNS settings"
                title: "Manual DNS servers set in Windows"
                helpTitle: "Do manual DNS servers affect the test?"
                helpBody: "No. Resolvent sends each test lookup directly to the server being tested. Automatic DNS is tested with the servers your router gives devices, because your phones and other devices use those."
            }
            Para { text: pg.snap && pg.snap.adapter ? "This PC uses " + pg.snap.dns.join(", ") + ". "
                       + (pg.snap.adapter.dns_dhcp.length ? "Your router gives devices " + pg.snap.adapter.dns_dhcp.join(", ") + ", and these are tested as Automatic DNS."
                                                          : "The servers your router gives devices could not be read, so Automatic DNS is tested with the servers this PC uses.") : "" }
            Btn { text: "Open network settings"; glyph: "\uE701"; tip: "Windows Settings, Network & internet. DNS servers are set in each connection's properties."
                  onClicked: backend.openSettings(pg.snap && pg.snap.adapter && pg.snap.adapter.kind === "ethernet" ? "ethernet" : "wifi") }
        }

        // ---------------------------------------------------------------- Wi-Fi details
        Card {
            visible: !!pg.wifi && pg.wifi.present !== undefined && !!pg.snap && !!pg.snap.adapter && pg.snap.adapter.kind === "wifi"
            Layout.fillWidth: true
            Heading {
                eyebrow: "Wi-Fi"
                title: pg.wifi && pg.wifi.access === "denied" ? "Wi-Fi details unavailable" : "Wi-Fi connection"
                helpTitle: "Why are Wi-Fi details shown?"
                helpBody: "A weak signal or a crowded channel makes every server slower at random moments, so these details help explain unusual results. They are recorded with each test and do not change any score. Windows shows them only to apps with location access."
            }
            Para {
                visible: !!pg.wifi && pg.wifi.access === "denied"
                text: "To show signal strength, band and channel, turn on Let desktop apps access your location in Windows Settings. Testing works without it."
            }
            Btn { visible: !!pg.wifi && pg.wifi.access === "denied"; text: "Open location settings"; glyph: "\uE81D"; tip: "Windows Settings, Privacy & security, Location"
                  onClicked: backend.openSettings("location") }
            Flow {
                visible: !!pg.wifi && pg.wifi.access === "ok"
                Layout.fillWidth: true; spacing: 8
                Tag { visible: !!pg.wifi && pg.wifi.signal_quality != null; tone: "acc"
                      text: pg.wifi ? "Signal " + pg.wifi.signal_quality + "%" + (pg.wifi.rssi_dbm != null ? " (" + pg.wifi.rssi_dbm + " dBm)" : "") : ""
                      tip: "Above 70% is a strong signal. Below 40% can make results vary from minute to minute." }
                Tag { visible: !!pg.wifi && pg.wifi.band !== ""; tone: "cy"; text: pg.wifi ? pg.wifi.band : "" }
                Tag { visible: !!pg.wifi && pg.wifi.channel != null; tone: "mute"; text: pg.wifi ? "Channel " + pg.wifi.channel : "" }
                Tag { visible: !!pg.wifi && pg.wifi.phy !== ""; tone: "mute"; text: pg.wifi ? pg.wifi.phy : "" }
            }
        }

        // ---------------------------------------------------------------- test settings
        Card {
            Layout.fillWidth: true
            level: 3                    // choosing and starting the test is what this page is for
            Heading {
                level: 3
                eyebrow: "Test"
                title: "Test settings"
                helpTitle: "Which test length should I use?"
                helpBody: "Use Standard for most tests. A recommendation needs 4 Standard or Thorough tests on the same network: 2 during peak hours and 2 off-peak, on at least 2 different days. Quick shows early results in a few minutes but does not count toward a recommendation. Thorough adds more cached and uncached lookups and tests every address of each resolver over UDP, DoT and DoH, which helps when Standard results are close. Overnight runs a short round every hour for 8 hours to show how servers change through the night, and does not count toward a recommendation either."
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
                        // A choice card: lifts 2 px under the pointer, catches the light where the pointer is,
                        // and tilts toward the point where it is pressed (a Windows Phone tile press), then
                        // springs back flat. Lit when chosen.
                        property real tilt: pb.down && motion.on ? 8 : 0
                        Behavior on tilt { SpringAnimation { spring: pb.down ? 14 : 5; damping: pb.down ? 0.9 : 0.25; epsilon: 0.05 } }
                        transform: [Translate { y: -2 * pbSurface.up },
                                    Rotation { origin.x: pb.width / 2; origin.y: pb.height / 2; angle: pb.tilt
                                               axis { x: -(pb.pressY - pb.height / 2) / Math.max(1, pb.height); y: (pb.pressX - pb.width / 2) / Math.max(1, pb.width) + 0.001; z: 0 } }]
                        HoverHandler { id: pbHover }
                        background: GlassSurface {
                            id: pbSurface
                            level: 2
                            hovered: pb.hovered; pressed: pb.down; selected: pb.on
                            light: pbHover.point.position; lightOn: pb.hovered
                            FocusRing { control: pb; round: 10 }
                        }
                        contentItem: ColumnLayout {
                            spacing: 2
                            Text { text: pg.estimates[pb.modelData.name] ? "About " + pg.minutes(pg.estimates[pb.modelData.name].total_s) : "Estimating…"
                                   color: theme.c.tx; font.pixelSize: Math.round(17 * theme.text); font.weight: Font.Bold; Layout.fillWidth: true; wrapMode: Text.Wrap }
                            Text { text: pb.modelData.title; color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold }
                            Text { text: pb.modelData.rounds > 1 ? pb.modelData.rounds + " rounds, 1 every " + pb.modelData.round_interval_min + " minutes, not counted toward a recommendation"
                                         : pb.modelData.name === "quick" ? "Early results, not counted toward a recommendation" : "Counts toward a recommendation"
                                   color: theme.c.tx2; font.pixelSize: Math.round(12 * theme.text); Layout.fillWidth: true; wrapMode: Text.Wrap }
                            Item { Layout.fillHeight: true }   // top-aligned, so the four titles line up whatever wraps below them
                        }
                    }
                }
            }
            // Custom: your own length, under the four fixed ones. Its tests can be compared, but Decide does
            // not count them, because their length can change from test to test.
            // Beside each other when the text keeps room for a few words a line, otherwise the button goes
            // under it (at large text in a narrow window the text would be squeezed to a sliver). The width
            // tested is the card body's: the grid's own follows its columns.
            GridLayout {
                id: customRow
                readonly property var prof: pg.cat ? pg.cat.profiles.filter(function (p) { return p.name === "custom" })[0] || null : null
                Layout.fillWidth: true
                columns: parent && parent.width >= customBtn.implicitWidth + 280 * theme.text ? 2 : 1
                columnSpacing: 10; rowSpacing: 8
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
                    ToolTip.visible: hovered; ToolTip.delay: 500; ToolTip.text: "A test length you set in Settings. Custom tests can be compared with other tests."
                    onClicked: { pg.profile = "custom"; pg.refresh() }
                    background: Rectangle { radius: 8; color: cb.on ? theme.c.solid : theme.c.card2
                                            border.color: cb.on ? theme.c.acc : theme.c.stroke; border.width: cb.on ? 2 : 1
                                            FocusRing { control: cb; round: 8 } }
                    contentItem: Text {
                        id: cbText
                        wrapMode: Text.Wrap; color: theme.c.tx2; font.pixelSize: Math.round(12 * theme.text)
                        text: "<b>Custom</b>, " + (pg.estimates.custom ? "about " + pg.minutes(pg.estimates.custom.total_s) : "estimating…")
                              + ". Does not count toward a recommendation, because its length can differ from test to test."
                        textFormat: Text.StyledText
                    }
                }
                Para { visible: !customRow.prof; small: true; Layout.fillWidth: true
                       text: "For a test length of your own, set up a Custom test in Settings. Custom tests can be compared with other tests, but they do not count toward a recommendation, because their length can differ from test to test." }
                Btn { id: customBtn; text: customRow.prof ? "Edit Custom test" : "Set up Custom test"; glyph: "\uE713"
                      tip: "Opens Settings, Limits and scoring"; onClicked: pg.app.openSettings("limits") }
            }
            Text { text: "Protocols"; color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold; Layout.topMargin: 6 }
            Flow {
                Layout.fillWidth: true
                spacing: 8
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
                    model: [{id: "ipv4", name: "IPv4 only", tip: "Test the IPv4 address of each server. Recommended for most networks."},
                            {id: "ipv6", name: "IPv6 only", tip: "Test the IPv6 address of each server"},
                            {id: "both", name: "IPv4 and IPv6", tip: "Test both addresses, to see whether one is faster on this network. Takes about twice as long."}]
                    delegate: CheckChip {
                        required property var modelData
                        title: modelData.name
                        tip: modelData.tip
                        sub: modelData.id !== "ipv4" && pg.net && !pg.net.ipv6 ? "Not available on this network" : ""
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
                eyebrow: "Selection"
                title: "Resolvers (" + pg.picked.length + " selected)"
                helpTitle: "Which resolvers are tested?"
                helpBody: "Each selected resolver is tested over every protocol it supports from the ones selected above. Keep Automatic DNS, the servers your router gives devices, selected. Every other server is compared with it, and without it the results cannot say how much a change would gain."
            }
            BtnRow {
                Btn { text: "Select defaults"; tip: "Automatic DNS and 11 widely used public resolvers"; onClicked: { pg.picked = pg.cat.resolvers.filter(function (r) { return r["default"] }).map(function (r) { return r.id }); pg.refresh() } }
                Btn { text: "Clear selection"; onClicked: { pg.picked = []; pg.refresh() } }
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
                eyebrow: "Preparation"; title: "Before you test"
                helpTitle: "Why prepare the PC?"
                helpBody: "Downloads, streaming and updates use the same connection as the test, so they make every server look slower at random moments. The buttons open the matching Windows settings. They do not change anything by themselves."
            }
            Para { text: "Keep the PC awake and plugged in, pause downloads and Windows Update, and close apps that stream or sync files. When you start, Resolvent also checks for antivirus web protection, VPNs, ad blockers and DNS apps." }
            BtnRow {
                Btn { text: "Power and sleep"; glyph: "\uE7E8"
                      tip: "Set sleep to Never while plugged in, so the PC stays awake for the whole test"
                      onClicked: backend.openSettings("power") }
                Btn { text: "Windows Update"; glyph: "\uE777"
                      tip: "Pause updates so that a download does not start during the test"
                      onClicked: backend.openSettings("update") }
                Btn { text: pg.snap && pg.snap.adapter && pg.snap.adapter.kind === "ethernet" ? "Ethernet settings" : "Wi-Fi settings"
                      glyph: pg.snap && pg.snap.adapter && pg.snap.adapter.kind === "ethernet" ? "\uE839" : "\uE701"
                      tip: "This connection's properties, including its DNS servers"
                      onClicked: backend.openSettings(pg.snap && pg.snap.adapter && pg.snap.adapter.kind === "ethernet" ? "ethernet" : "wifi") }
                Btn { text: "Network adapters"; glyph: "\uE968"
                      tip: "Every network adapter on this PC and its DNS settings"
                      onClicked: backend.openSettings("adapters") }
                Btn { text: "VPN"; glyph: "\uE705"; tip: "Disconnect any VPN, so the test measures this network"
                      onClicked: backend.openSettings("vpn") }
                Btn { text: "Windows Security"; glyph: "\uEA18"; tip: "Shows which antivirus is active"
                      onClicked: backend.openSettings("security") }
                Btn { text: "Task Manager"; glyph: "\uF120"
                      tip: "The Network column on the Processes tab shows which apps use the connection"
                      onClicked: backend.openTaskManager() }
            }
        }

        // ---------------------------------------------------------------- start
        Card {
            Layout.fillWidth: true
            GridLayout {
                Layout.fillWidth: true
                columns: parent && parent.width >= 560 ? 2 : 1   // the card body's width: the grid's own follows its columns
                columnSpacing: 16; rowSpacing: 12
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2
                    Text { text: pg.est ? "About " + pg.minutes(pg.est.total_s) + ". " + pg.est.queries.toLocaleString(Qt.locale(), "f", 0)
                                         + (pg.est.queries === 1 ? " lookup to " : " lookups to ") + theme.count(pg.est.units, "server") + ", about " + pg.est.data_mb + " MB of data."
                                       : "Select at least 1 resolver and 1 protocol."
                           color: theme.c.tx; font.pixelSize: Math.round(14 * theme.text); font.weight: Font.DemiBold; wrapMode: Text.Wrap; Layout.fillWidth: true }
                    Para { small: true; visible: pg.skipped.length > 0
                           text: (pg.skipped.length === 1 ? "1 resolver and protocol combination is not tested. "
                                                           : pg.skipped.length + " resolver and protocol combinations are not tested. For example, ")
                                 + (pg.skipped.length ? pg.skipped[0].name + " over " + pg.protoName(pg.skipped[0].protocol) + ". " + pg.skipped[0].reason : "")
                                 + (pg.skipped.length && !/[.]$/.test(pg.skipped[0].reason) ? "." : "") }
                }
                Btn {
                    text: "Start test"; glyph: "\uE768"; accent: true
                    enabled: pg.canStart
                    tip: pg.net && pg.net.locked ? "Testing is turned off on this network" : "Resolvent runs 4 safety checks on this PC before the test starts"
                    onClicked: pg.app.startChecks(pg.profile, pg.choices())
                }
            }
        }
        Item { Layout.preferredHeight: 16 }
    }
}
