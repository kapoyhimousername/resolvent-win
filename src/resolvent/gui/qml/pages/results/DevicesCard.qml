// What to set on each device for this test: the servers it can use, and the other choice (all from one
// company) where a device has it. The decision across tests is on Decide.
import QtQuick
import QtQuick.Layouts
import "../../parts"

Card {
    id: dvc
    property var s: null
    Layout.fillWidth: true
    visible: !!s && s.devices.length > 0
    Heading { eyebrow: "Your devices"; title: "What this test says to set"
              helpBody: "Each device gets only servers it can use: its protocols, how many servers it takes, and the filtering it may get. One test can be lucky, so a change is worth making only when the same picks win across four Standard or Thorough tests (see Decide). Devices and the servers they use now are set in Settings." }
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
                items: [{id: "different", name: "Different companies", tip: "Safer: if one company has an outage, the other still answers"},
                        {id: "same", name: "Same company", tip: "More consistent: every server sends you to the same content servers, but one outage takes them all down"}]
                onPicked: function (id) { dev.choice = id }
            }
            Para { text: dev.shown.verdict }
            Repeater { model: dev.shown.lines || []; delegate: Para { required property var modelData; small: true; text: modelData } }
        }
    }
}
