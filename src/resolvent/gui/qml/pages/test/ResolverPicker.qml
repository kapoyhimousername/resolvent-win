// The list of resolvers with a box to find one. Plain rows in as many columns as fit.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../parts"

ColumnLayout {
    id: rp
    required property var pg
    property string find: ""
    readonly property var shown: !pg.cat ? [] : pg.cat.resolvers.filter(function (r) {
        var t = rp.find.trim().toLowerCase()
        return t === "" || (r.name + " " + r.operator + " " + r.id).toLowerCase().indexOf(t) >= 0 })
    Layout.fillWidth: true
    spacing: 10
    Flow {
        Layout.fillWidth: true
        spacing: 8
        FindBox { width: Math.min(parent.width, 220 * theme.text); placeholder: "Find a resolver"; onEdited: function (t) { rp.find = t } }
        Btn { text: "Select defaults"; tip: "Automatic DNS and " + (rp.pg.defaults.length - 1) + " widely used public resolvers"
              onClicked: { rp.pg.picked = rp.pg.defaults.slice(); rp.pg.changed() } }
        Btn { text: "Select all"; onClicked: { rp.pg.picked = rp.pg.cat.resolvers.map(function (r) { return r.id }); rp.pg.changed() } }
        Btn { text: "Clear selection"; onClicked: { rp.pg.picked = []; rp.pg.changed() } }
    }
    GridLayout {
        Layout.fillWidth: true
        // Columns and row width come from the page width, never from the rows themselves, so a row that moves
        // its tags cannot change the grid it sits in (that would loop).
        readonly property real room: rp.pg.cardInner - 16
        columns: Math.max(1, Math.floor(room / (300 * theme.text)))
        columnSpacing: 8; rowSpacing: 0
        uniformCellWidths: true
        Repeater {
            model: rp.shown
            delegate: ResolverRow {
                required property var modelData
                Layout.fillWidth: true
                Layout.fillHeight: true     // rows side by side share one height
                room: (parent.room - 8 * (parent.columns - 1)) / parent.columns
                resolver: modelData
                on: rp.pg.picked.indexOf(modelData.id) >= 0
                onFlip: { rp.pg.picked = rp.pg.toggle(rp.pg.picked, modelData.id); rp.pg.changed() }
            }
        }
    }
    Para { visible: rp.shown.length === 0 && rp.find !== ""; small: true; text: "No resolver matches this text. You can add your own in Settings." }
}
