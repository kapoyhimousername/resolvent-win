// Shortcuts to the settings of the system that matter before a test.
import QtQuick
import "../../parts"

BtnRow {
    required property var pg
    readonly property bool cable: !!pg.snap && !!pg.snap.adapter && pg.snap.adapter.kind === "ethernet"
    id: pb
    Btn { text: "Power and sleep"; glyph: "power"; tip: "Opens the sleep settings. The PC stays awake during a test when sleep is set to Never."
          onClicked: backend.openSettings("power") }
    Btn { text: backend.windows ? "Windows Update" : "Software updates"; glyph: "update"; tip: "Pause updates so that a download does not start during the test"
          onClicked: backend.openSettings("update") }
    Btn { text: pb.cable ? "Ethernet settings" : "Wi-Fi settings"; glyph: pb.cable ? "ethernet" : "wifi"; tip: "Opens this connection's properties and DNS servers"
          onClicked: backend.openSettings(pb.cable ? "ethernet" : "wifi") }
    Btn { visible: backend.windows; text: "Network adapters"; glyph: "network"; tip: "Lists every network adapter on this PC and its DNS settings"
          onClicked: backend.openSettings("adapters") }
    Btn { text: "VPN"; glyph: "vpn"; tip: "Opens the VPN settings. Disconnect any VPN before the test."; onClicked: backend.openSettings("vpn") }
    Btn { visible: backend.windows; text: "Windows Security"; glyph: "shield"; tip: "Shows which antivirus is active"; onClicked: backend.openSettings("security") }
    Btn { text: backend.windows ? "Task Manager" : "System monitor"; glyph: "pulse"
          tip: backend.windows ? "The Network column on the Processes tab shows which apps use the connection" : "Shows which apps use the connection"
          onClicked: backend.openTaskManager() }
}
