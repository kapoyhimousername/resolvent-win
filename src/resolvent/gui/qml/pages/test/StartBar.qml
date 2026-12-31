// The same as StartPanel for a window without room beside the page: a bar of glass that floats over it.
import QtQuick
import QtQuick.Layouts
import "../../parts"

Item {
    id: sb
    objectName: "floating"
    required property var pg
    property Item source: null
    height: row.implicitHeight + 20
    Rectangle {      // the page fades out under the bar, so no cut line of text shows below it
        anchors { left: parent.left; right: parent.right; leftMargin: -14; rightMargin: -14; bottom: parent.bottom; bottomMargin: -12 }
        height: parent.height * 0.6 + 12
        gradient: Gradient { GradientStop { position: 0; color: Qt.alpha(theme.c.win, 0) } GradientStop { position: 0.75; color: theme.c.win } }
    }
    FloatGlass { anchors.fill: parent; radius: Math.min(26, height / 2); source: sb.visible ? sb.source : null; origin: Qt.point(sb.x, sb.y) }
    GridLayout {
        id: row
        anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; leftMargin: 18; rightMargin: 12 }
        columns: width >= go.implicitWidth + 150 * theme.text ? 2 : 1
        columnSpacing: 12; rowSpacing: 6
        ColumnLayout {
            spacing: 0
            Layout.fillWidth: true
            Text { text: sb.pg.est && sb.pg.est.units > 0 ? "About " + sb.pg.minutes(sb.pg.est.total_s) : "Test"; color: theme.c.tx
                   font.pixelSize: Math.round(15 * theme.text); font.weight: Font.Bold; Layout.fillWidth: true; wrapMode: Text.Wrap }
            Text { text: sb.pg.why !== "" ? sb.pg.why : sb.pg.est ? theme.count(sb.pg.est.units, "server") + ", " + sb.pg.est.data_mb + " MB of data" : ""
                   color: sb.pg.why !== "" ? theme.c.amb : theme.c.tx2; font.pixelSize: Math.round(12 * theme.text); Layout.fillWidth: true; wrapMode: Text.Wrap }
        }
        MainButton { id: go; text: "Start test"; glyph: "play"; enabled: sb.pg.canStart; onClicked: sb.pg.start(); Layout.fillWidth: row.columns === 1
                     tip: "Resolvent runs 4 safety checks on this PC before the test starts" }
    }
}
