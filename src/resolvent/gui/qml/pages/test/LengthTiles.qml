// The four test lengths as tiles, and the Custom length under them. A tile lifts under the pointer, catches the
// light where the pointer is, tilts toward the point where it is pressed, and springs back flat.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../parts"

ColumnLayout {
    id: lt
    required property var pg
    Layout.fillWidth: true
    spacing: 8
    // Four in a row when there is room, otherwise two by two (never three and one).
    GridLayout {
        Layout.fillWidth: true
        columns: lt.pg.cardInner >= 4 * 140 * theme.text ? 4 : lt.pg.cardInner >= 2 * 140 * theme.text ? 2 : 1
        columnSpacing: 10; rowSpacing: 10
        uniformCellWidths: true
        Repeater {
            model: lt.pg.cat ? lt.pg.cat.profiles.filter(function (p) { return p.name !== "custom" }) : []
            delegate: AbstractButton {
                id: pb
                required property var modelData
                readonly property bool on: lt.pg.profile === modelData.name
                Layout.fillWidth: true
                Layout.fillHeight: true
                implicitHeight: contentItem.implicitHeight + 24
                padding: 12
                hoverEnabled: true
                Accessible.role: Accessible.RadioButton
                Accessible.name: modelData.title
                Accessible.checked: on
                ToolTip.visible: hovered; ToolTip.delay: 500; ToolTip.text: modelData.description
                onClicked: { lt.pg.profile = modelData.name; lt.pg.changed() }
                focusPolicy: Qt.StrongFocus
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
                    spacing: 1
                    Text { text: lt.pg.estimates[pb.modelData.name] ? lt.pg.minutes(lt.pg.estimates[pb.modelData.name].total_s) : "…"
                           color: pb.on ? theme.c.acc : theme.c.tx; font.family: theme.display; font.pixelSize: Math.round(20 * theme.text); font.weight: Font.Bold
                           Layout.fillWidth: true; wrapMode: Text.Wrap }
                    Text { text: pb.modelData.title; color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold; Layout.fillWidth: true; wrapMode: Text.Wrap }
                    Text { text: pb.modelData.name === "quick" ? "Early results" : pb.modelData.rounds > 1 ? pb.modelData.rounds + " short rounds" : "Counts toward a recommendation"
                           color: theme.c.tx3; font.pixelSize: Math.round(12 * theme.text); Layout.fillWidth: true; wrapMode: Text.Wrap }
                    Item { Layout.fillHeight: true }   // top-aligned, so the titles line up whatever wraps below them
                }
            }
        }
    }
    // Custom: a length of the user's own. Its tests can be compared, but do not count toward a recommendation,
    // because their length can change from test to test.
    Flow {
        id: row
        readonly property var prof: lt.pg.cat ? lt.pg.cat.profiles.filter(function (p) { return p.name === "custom" })[0] || null : null
        Layout.fillWidth: true
        spacing: 8
        CheckChip {
            visible: !!row.prof
            title: "Custom" + (lt.pg.estimates.custom ? ", " + lt.pg.minutes(lt.pg.estimates.custom.total_s) : "")
            tip: "A test length you set in Settings. Custom tests can be compared with other tests. They do not count toward a recommendation because their length can change."
            on: lt.pg.profile === "custom"
            onFlip: { lt.pg.profile = "custom"; lt.pg.changed() }
        }
        Btn { text: row.prof ? "Edit Custom test" : "Set up Custom test"; glyph: "sliders"
              tip: "Opens Settings > Limits and scoring. A Custom test has a length of your own. It does not count toward a recommendation because its length can change."
              onClicked: lt.pg.app.openSettings("limits", lt.pg.scope) }
    }
}
