// The network this PC is on: its name, the way a lookup takes, and what needs attention before a test.
import QtQuick
import QtQuick.Layouts
import "../../parts"

Card {
    id: nc
    required property var pg
    readonly property var net: pg.net
    readonly property var snap: pg.snap
    readonly property bool cable: !!snap && !!snap.adapter && snap.adapter.kind === "ethernet"
    gap: 14
    Heading {
        eyebrow: "Network"
        title: nc.net ? nc.net.name : "Detecting network…"
        helpTitle: "How does Resolvent recognize a network?"
        helpBody: "Resolvent uses the router's hardware (MAC) address and whether this PC is on Wi-Fi or a cable. On a phone hotspot it also uses the internet provider, because another SIM is another network. If the MAC address cannot be read, it uses the router's IP address, its DNS servers and the internet provider. The public IP address is not used because internet providers often change it."
    }
    PathDiagram {
        visible: !!nc.snap && !!nc.net
        revealKey: nc.net && nc.snap ? nc.net.id + ":" + nc.snap.gateway : undefined
        nodes: !nc.snap || !nc.net ? [] : [
            {glyph: ({wifi: "wifi", ethernet: "ethernet", mobile: "phone"})[nc.snap.adapter ? nc.snap.adapter.kind : ""] || "network",
             title: "This PC", sub: !nc.snap.adapter ? "" : (function (a) {
                 var kind = ({wifi: "Wi-Fi", ethernet: "Cable", mobile: "Mobile data"})[a.kind] || ""
                 return kind && kind !== a.name ? kind + " (" + a.name + ")" : a.name })(nc.snap.adapter),
             tip: "The network connection this PC uses for internet access"},
            {glyph: "router", title: nc.snap.hotspot || "Router", sub: nc.snap.gateway + (nc.snap.gateway_mac ? "\n" + nc.snap.gateway_mac.toUpperCase() : ""),
             tip: "The router's IP address and hardware (MAC) address. The MAC address identifies this network."},
            {glyph: "globe", title: "Internet provider", sub: nc.net.provider && nc.net.provider.shown ? nc.net.provider.shown : "Not known",
             tip: "Identified from your public IP address and its network number (ASN). A provider can have several network numbers. Resolvent treats them as one provider."},
            {glyph: "server", title: "Automatic DNS", sub: (nc.snap.network_dns || []).join(", ") || "None given",
             tip: "The DNS servers your router gives devices when they connect. Resolvent tests them as Automatic DNS. Every other server is compared with them."}]
    }
    Flow {
        Layout.fillWidth: true
        spacing: 8
        Tag { visible: !!nc.net; tone: nc.net && nc.net.ipv6 ? "ok" : "mute"
              text: nc.net && nc.net.ipv6 ? "IPv4 and IPv6 work" : "IPv4 only"
              tip: nc.net && nc.net.ipv6 ? "A lookup over IPv6 got an answer" : "No lookup over IPv6 got an answer" }
        Tag { visible: !!nc.net && nc.net.cloudflare_site !== ""; tone: "mute"
              text: nc.net ? "Nearest Cloudflare data center: " + nc.net.cloudflare_site : ""
              tip: "The Cloudflare data center that answers from this network. It shows roughly where your internet traffic leaves the country." }
        Btn { text: "Detect again"; glyph: "refresh"; tip: "Reads the network again after you changed it"
              onClicked: { nc.pg.app.detected = null; nc.pg.app.detect() } }
        Btn { visible: !!nc.net; text: "Edit network"; glyph: "edit"; tip: "Name, connection type and peak hours"
              onClicked: nc.pg.app.editNetwork(nc.net) }
    }
    Notice {                // mobile data is metered: say how much the chosen test uses
        visible: !!nc.net && nc.net.kind === "mobile"
        text: "Mobile data connection. " + (nc.pg.est ? "The selected test uses about " + nc.pg.est.data_mb + " MB of data. " : "")
              + "Tests on mobile data send fewer lookups per second to leave room for other traffic."
    }
    Notice {                // DNS typed in on this PC
        visible: !!nc.snap && !!nc.snap.adapter && nc.snap.adapter.dns_manual
        text: nc.snap && nc.snap.adapter ? "DNS servers are set by hand on this PC (" + nc.snap.dns.join(", ") + "). They do not affect the test. "
              + (nc.snap.adapter.dns_dhcp.length ? "Your router gives devices " + nc.snap.adapter.dns_dhcp.join(", ") + ", and these are tested as Automatic DNS."
                                                 : "The servers your router gives devices could not be read, so Automatic DNS is tested with the servers this PC uses.") : ""
        button: "Open network settings"
        buttonTip: (backend.windows ? "Opens Windows Settings > Network & internet." : "Opens the network settings.") + " DNS servers are set in each connection's properties."
        onPressed: backend.openSettings(nc.cable ? "ethernet" : "wifi")
    }
}
