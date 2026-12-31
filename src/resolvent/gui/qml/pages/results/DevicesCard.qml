// What to set on each device for this test: the servers it can use, and the other choice (all from one
// company) where a device has it. The decision across tests is on Decide.
import QtQuick
import QtQuick.Layouts
import "../../parts"

Card {
    id: dvc
    property var s: null
    Layout.fillWidth: true
    visible: !hide && (!!s && s.devices.length > 0)
    Heading { eyebrow: "Devices"; title: "Servers for each device"
              helpTitle: "Should I change my DNS settings after one test?"
              helpBody: "No. One test can catch a brief slowdown. Wait for a recommendation. It needs 4 Standard or Thorough tests on this network: 2 at peak hours and 2 off-peak. They have to be on at least 2 different days.\n\nEach device gets only servers it can use. Its protocols, number of servers and filtering are set in Settings > Devices." }
    Repeater {
        model: dvc.s ? dvc.s.devices : []
        delegate: ColumnLayout {
            id: dev
            required property var modelData
            property string choice: "different"
            readonly property var shown: choice === "same" && modelData.same_company ? modelData.same_company : modelData
            Layout.fillWidth: true
            spacing: 4
            Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: theme.c.stroke }
            Text { text: dev.modelData.name; color: theme.c.tx; font.pixelSize: Math.round(14 * theme.text); font.weight: Font.DemiBold; Layout.fillWidth: true; wrapMode: Text.Wrap }
            Seg {
                visible: !!dev.modelData.same_company
                current: dev.choice
                items: [{id: "different", name: "Different DNS providers", tip: "Servers from 2 DNS providers. DNS keeps working when one provider has an outage."},
                        {id: "same", name: "Same DNS provider", tip: "All servers from one DNS provider. Their answers stay consistent. An outage at that provider stops all of them."}]
                onPicked: function (id) { dev.choice = id }
            }
            Para { text: dev.shown.verdict }
            Repeater { model: dev.shown.lines || []; delegate: Para { required property var modelData; small: true; text: modelData } }
        }
    }
}
