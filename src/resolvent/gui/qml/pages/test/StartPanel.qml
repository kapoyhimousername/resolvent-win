// The panel beside the Test page: a scope with the length of the test in its middle, what it sends, and Start.
// It stays in place while the page scrolls.
import QtQuick
import QtQuick.Layouts
import "../../parts"

Item {
    id: sp
    required property var pg
    readonly property var est: pg.est
    GlassSurface { anchors.fill: parent; level: 3; leaf: false; round: 18; light: hov.point.position; lightOn: hov.hovered }
    HoverHandler { id: hov }
    ColumnLayout {
        anchors { fill: parent; margins: 18 }
        spacing: 12
        Item {
            id: dial
            // the scope takes the spare height, and leaves when the window is too low for it
            Layout.fillWidth: true
            Layout.preferredHeight: Math.max(84 * theme.text, Math.min(sp.width - 36, sp.height - 330 * theme.text))
            Radar {
                anchors.centerIn: parent
                width: Math.min(parent.width, parent.height); height: width
                visible: width > 130
                rings: 4; spokes: 12; ticks: 60; strength: 0.8
                sweep: sp.visible && sp.pg.canStart
                blips: sp.pg.picked.slice(0, 14).map(function (id, i) { return {a: (i * 0.381966 + 0.06) % 1, r: 0.66 + 0.30 * ((i * 7) % 10) / 10, good: i === 0} })
            }
            Column {
                anchors.centerIn: parent
                width: parent.width * 0.7
                Text { width: parent.width; horizontalAlignment: Text.AlignHCenter; text: sp.est && sp.est.units > 0 ? sp.pg.minutes(sp.est.total_s) : "–"; color: theme.c.tx
                       font.family: theme.display; font.pixelSize: Math.round(30 * theme.text); font.weight: Font.ExtraBold; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 16 }
                Text { width: parent.width; horizontalAlignment: Text.AlignHCenter; text: "Test length"; color: theme.c.tx3; font.pixelSize: Math.round(12 * theme.text); wrapMode: Text.Wrap }
            }
        }
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 6
            Repeater {
                model: [{k: "Resolvers", v: String(sp.pg.picked.length)},
                        {k: "Protocols", v: sp.pg.usable().length ? ["udp", "tcp", "dot", "doh", "doh3", "doq"].filter(function (p) { return sp.pg.usable().indexOf(p) >= 0 }).map(sp.pg.protoName).join(", ") : "None"},
                        {k: "Over", v: ({ipv4: "IPv4", ipv6: "IPv6", both: "IPv4 and IPv6"})[sp.pg.family]},
                        {k: "Servers", v: sp.est ? String(sp.est.units) : "–"},
                        {k: "Lookups", v: sp.est ? sp.est.queries.toLocaleString(Qt.locale(), "f", 0) : "–"},
                        {k: "Data", v: sp.est ? sp.est.data_mb + " MB" : "–"}]
                delegate: RowLayout {
                    required property var modelData
                    Layout.fillWidth: true
                    Text { text: modelData.k; color: theme.c.tx3; font.pixelSize: Math.round(13 * theme.text); Layout.alignment: Qt.AlignTop }
                    Text { text: modelData.v; color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold; Layout.fillWidth: true; horizontalAlignment: Text.AlignRight; wrapMode: Text.Wrap }
                }
            }
        }
        Item { Layout.fillHeight: true }
        Text {
            visible: text !== ""
            text: sp.pg.why !== "" ? sp.pg.why + "." : sp.pg.skippedText
            color: sp.pg.why !== "" ? theme.c.amb : theme.c.tx3
            font.pixelSize: Math.round(12 * theme.text); wrapMode: Text.Wrap; maximumLineCount: 5; elide: Text.ElideRight
            Layout.fillWidth: true
            HoverHandler { id: noteHover }
            Tip { shown: noteHover.hovered && parent.truncated; text: parent.text }
        }
        MainButton { Layout.fillWidth: true; text: "Start test"; glyph: "play"; enabled: sp.pg.canStart; onClicked: sp.pg.start()
                     tip: "Resolvent runs 4 safety checks on this PC before the test starts" }
    }
}
