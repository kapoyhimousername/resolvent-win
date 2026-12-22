// Compare: pick two or more tests and see each resolver's score side by side.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../parts"

ScrollView {
    id: cv
    objectName: "compareView"
    property var app: null
    property var runs: []           // from the Results page
    property var picked: []
    property var result: null
    property string error: ""
    contentWidth: availableWidth
    clip: true

    function label(r) {
        var when = r.started ? new Date(r.started * 1000).toLocaleString(Qt.locale(), "d MMM, HH:mm") : r.run_id
        return when + (r.time_of_day ? ", " + r.time_of_day : "")
    }
    // why a test does not count toward a recommendation (decide.not_counted_why)
    function whyText(r) {
        return ({imported: "imported from 1.2.0", stopped: "stopped test", custom: "Custom test", method: "measured before 2.1.0"})[r.why]
               || (r.profile_title || r.profile) + " test"
    }
    // Used by the layout check: pick the first n tests.
    function pickFirst(n) { picked = runs.slice(0, n).map(function (r) { return r.run_id }); refresh() }
    function toggle(id) {
        var p = picked.slice(), i = p.indexOf(id)
        if (i >= 0) p.splice(i, 1); else p.push(id)
        picked = p
        refresh()
    }
    property int asked: 0
    function refresh() {
        result = null; error = ""
        if (picked.length < 2) return
        // Oldest first, so columns read left to right in time.
        var ids = runs.filter(function (r) { return picked.indexOf(r.run_id) >= 0 })
                      .sort(function (a, b) { return (a.started || 0) - (b.started || 0) }).map(function (r) { return r.run_id })
        var ask = ++cv.asked     // only the reply to the latest pick is shown
        app.call("compare", {run_ids: ids}, function (ok, d) {
            if (ask !== cv.asked) return
            if (ok) cv.result = d; else cv.error = d })
    }
    readonly property real maxScore: {
        if (!result) return 1
        var m = 1
        result.rows.forEach(function (row) { row.cells.forEach(function (c) { if (c && c.hi != null) m = Math.max(m, c.hi); else if (c && c.score != null) m = Math.max(m, c.score) }) })
        return m
    }
    // How the rank moved from the first test to the last that ranked it, for example "  #3 → #1".
    function change(row) {
        var r = row.cells.filter(function (c) { return c && c.rank }).map(function (c) { return c.rank })
        return r.length >= 2 && r[0] !== r[r.length - 1] ? "  #" + r[0] + " \u2192 #" + r[r.length - 1] : ""
    }
    function mean(xs) { var v = xs.filter(function (x) { return x != null }); return v.length ? v.reduce(function (a, b) { return a + b }, 0) / v.length : null }
    readonly property var trend: {
        if (!result) return []
        var rows = result.rows.filter(function (r) { return !r.baseline && r.cells.some(function (c) { return c && c.score != null }) }).slice(0, 4)
        var base = result.rows.filter(function (r) { return r.baseline })[0]
        if (base) rows.push(base)
        var colors = [theme.c.s1, theme.c.s2, theme.c.s3, theme.c.s7, theme.c.tx3]
        // Automatic DNS is always the gray line, however many other series there are
        return rows.map(function (r, i) { return {name: r.baseline ? "Automatic DNS" : r.label, color: r.baseline ? colors[4] : colors[i],
                                                  points: r.cells.map(function (c, j) { return [j, c && c.rank ? c.score : null] })} })
    }
    readonly property var peakRows: {
        if (!result) return []
        var tods = result.runs.map(function (r) { return r.time_of_day })
        if (tods.indexOf("peak") < 0 || tods.indexOf("off-peak") < 0) return []
        return result.rows.slice(0, 8).map(function (r) {
            return {label: r.label, peak: cv.mean(r.cells.map(function (c, j) { return tods[j] === "peak" && c && c.rank ? c.score : null })),
                    off: cv.mean(r.cells.map(function (c, j) { return tods[j] === "off-peak" && c && c.rank ? c.score : null }))} })
    }
    readonly property real peakMax: Math.max.apply(null, peakRows.map(function (r) { return Math.max(r.peak || 0, r.off || 0) }).concat([1]))
    readonly property real nameWidth: Math.min(280 * theme.text, Math.max(160, availableWidth * 0.3))
    readonly property real cellWidth: 132 * theme.text
    // When the name column and two tests do not fit side by side, each name gets a line of its own above
    // its scores, so names are not squeezed into a narrow column.
    readonly property bool stacked: table.width > 0 && table.width < nameWidth + 2 * (cellWidth + 8)

    ColumnLayout {
        width: Math.min(cv.availableWidth - 32, 1200)
        x: (cv.availableWidth - width) / 2
        spacing: 16
        Item { Layout.preferredHeight: 0 }
        Card {
            Layout.fillWidth: true
            Heading { eyebrow: "Compare"; title: "Tests to compare (" + cv.picked.length + " selected)"
                      helpTitle: "How does Compare work?"
                      helpBody: "Select 2 or more tests. Each server gets one row and each test one column, with the oldest test on the left. Tests from different networks can be compared, but each score describes its own network." }
Item { visible: cv.runs.length < 2; Layout.fillWidth: true; Layout.preferredHeight: 96
                   DecoField { anchors.fill: parent; fade: Math.max(width * 0.35, 80); clipRadius: 8 } }
            Para { visible: cv.runs.length < 2; text: "Comparing needs at least 2 tests. Run another test, or import results from Resolvent 1.2.0 on the One test view." }
            Flow {
                Layout.fillWidth: true
                spacing: 8
                Repeater {
                    model: cv.runs
                    delegate: CheckChip {
                        required property var modelData
                        title: cv.label(modelData)
                        sub: (modelData.network && modelData.network.name ? modelData.network.name : "Imported from 1.2.0")
                             + (modelData.profile_title || modelData.profile ? ", " + (modelData.profile_title || modelData.profile) : "")
                             + (modelData.warm ? ", router cache may be warm" : "")
                        on: cv.picked.indexOf(modelData.run_id) >= 0
                        tip: modelData.headline || ""
                        onFlip: cv.toggle(modelData.run_id)
                    }
                }
            }
        }
        BtnRow {
            visible: cv.runs.length >= 2
            Btn { text: "Select counted tests"; tip: "Completed Standard and Thorough tests on the network of the newest test. These are the tests a recommendation uses."
                  // only tests with a saved network count (decide.decision skips the rest), so a test without one never matches
                  onClicked: { var newest = cv.runs.filter(function (r) { return r.network && r.network.id && r.counted })[0]
                               var net = newest ? newest.network.id : ""
                               cv.picked = cv.runs.filter(function (r) { return net && r.network && r.network.id === net && r.counted })
                                                  .map(function (r) { return r.run_id }); cv.refresh() } }
            Btn { visible: cv.picked.length > 0; text: "Clear selection"; onClicked: { cv.picked = []; cv.refresh() } }
        }
        // What to keep in mind before reading the numbers: one network or several, the provider's number,
        // tests with a warm cache, and tests Decide does not count.
        Card {
            visible: !!cv.result
            Layout.fillWidth: true
            Heading { eyebrow: "Networks"; title: cv.result && cv.result.same_network ? "One network: " + cv.result.networks[0] : "Different networks"
                      helpTitle: "How does Resolvent recognize a network?"
                      helpBody: "By the router's hardware (MAC) address, and whether this PC uses Wi-Fi or a cable. On a phone hotspot or a mobile adapter, the internet provider counts too, because another SIM is another network. When the MAC address cannot be read, Resolvent uses the router's IP address, the DNS servers it hands out and the internet provider together. The network number (ASN) and the public IP address are not used, because Philippine internet providers often change both for the same home, and tests on one network should stay together." }
            Para { small: true; visible: !!cv.result && !cv.result.same_network
                   text: !cv.result ? "" : cv.result.networks.length > 1
                         ? "These tests come from " + cv.result.networks.length + " networks (" + cv.result.networks.join(", ") + "). Each score describes its own network, so a difference can come from the network rather than the server."
                         : "Some of these tests have no saved network, so Resolvent cannot tell whether they all come from " + cv.result.networks[0] + "." }
            Para { small: true; visible: !!cv.result && cv.result.same_network && cv.result.provider_numbers.length > 1
                   text: cv.result ? "The internet provider's network number changed between these tests (" + cv.result.provider_numbers.join(", ") + "). The internet provider moved the line between its own networks, so the tests still describe one network." : "" }
            Para { small: true; visible: !!cv.result && cv.result.runs.some(function (r) { return r.warm })
                   text: cv.result ? "Router cache may be warm for " + cv.result.runs.filter(function (r) { return r.warm }).map(function (r) { return cv.label(r) + " (" + Math.round(r.gap_minutes) + " min after the previous test)" }).join(", ")
                         + ". A test that starts within 6 hours of the previous one on the same network can get answers from the router's cache, which makes Automatic DNS look faster than usual." : "" }
            Para { small: true; visible: !!cv.result && cv.result.runs.some(function (r) { return !r.counted })
                   text: cv.result ? "Not counted toward a recommendation: " + cv.result.runs.filter(function (r) { return !r.counted }).map(function (r) { return cv.label(r) + " (" + cv.whyText(r) + ")" }).join(", ") + ". These tests can still be compared." : "" }
        }
        Card {
            visible: !!cv.result && cv.result.runs.length >= 2
            Layout.fillWidth: true
            level: 3                    // the comparison itself is this view's feature card
            revealKey: cv.result ? cv.result.runs.map(function (r) { return r.run_id }).join(",") : undefined
            order: 0
            Heading { level: 3; eyebrow: "Trend"; title: "Scores across tests"
                      helpTitle: "How do I read this chart?"
                      helpBody: "The 4 servers ranked highest across the selected tests, and Automatic DNS, with the oldest test on the left. A line that stays low in every test belongs to a server that is fast at every time of day. A line that jumps points to a brief slowdown or a busy time of day." }
            LineChart {
                fromZero: false         // scores across tests differ by a few ms: start the axis near them
                revealKey: cv.result ? cv.result.runs.map(function (r) { return r.run_id }).join(",") : undefined
                xNames: cv.result ? cv.result.runs.map(function (r) { return r.started ? new Date(r.started * 1000).toLocaleString(Qt.locale(), "d MMM HH:mm") : r.run_id }) : []
                series: cv.trend
            }
        }
        Card {
            visible: cv.peakRows.length > 0
            Layout.fillWidth: true
            Heading { eyebrow: "Time of day"; title: "Peak and off-peak scores"
                      helpTitle: "Why compare peak and off-peak?"
                      helpBody: "Each bar is a server's average score in the selected tests at peak hours or off-peak. Prefer a server that stays fast at peak hours, because that is when the household uses the internet most." }
            Flow { Layout.fillWidth: true; spacing: 14
                   Row { spacing: 6; Rectangle { width: 10; height: 10; radius: 3; color: theme.c.s1; anchors.verticalCenter: parent.verticalCenter }
                         Text { text: "Peak"; color: theme.c.tx2; font.pixelSize: Math.round(11 * theme.text) } }
                   Row { spacing: 6; Rectangle { width: 10; height: 10; radius: 3; color: theme.c.s3; anchors.verticalCenter: parent.verticalCenter }
                         Text { text: "Off-peak"; color: theme.c.tx2; font.pixelSize: Math.round(11 * theme.text) } } }
            Repeater {
                model: cv.peakRows
                delegate: GridLayout {
                    required property var modelData
                    Layout.fillWidth: true
                    columns: cv.availableWidth < 700 * theme.text ? 1 : 2
                    columnSpacing: 10; rowSpacing: 2
                    Clip { text: modelData.label; color: theme.c.tx; font.pixelSize: Math.round(12 * theme.text)
                           Layout.fillWidth: cv.availableWidth < 700 * theme.text
                           Layout.preferredWidth: cv.availableWidth < 700 * theme.text ? -1 : Math.min(320 * theme.text, cv.availableWidth * 0.36) }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 3
                        Repeater {
                            model: [{v: modelData.peak, c: theme.c.s1, n: "Peak"}, {v: modelData.off, c: theme.c.s3, n: "Off-peak"}]
                            delegate: RowLayout {
                                required property var modelData
                                Layout.fillWidth: true
                                spacing: 8
                                Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 6; radius: 3; color: theme.c.track
                                            Rectangle { height: parent.height; radius: 3; color: modelData.c; width: modelData.v != null ? parent.width * modelData.v / cv.peakMax : 0 } }
                                Text { text: modelData.v != null ? modelData.v.toFixed(1) + " ms" : "No test"; color: theme.c.tx2; font.pixelSize: Math.round(11 * theme.text)
                                       Layout.preferredWidth: Math.max(Math.ceil(64 * theme.text), implicitWidth); horizontalAlignment: Text.AlignRight }
                            }
                        }
                    }
                }
            }
        }
        Card {
            visible: cv.picked.length >= 2
            Layout.fillWidth: true
            Heading { eyebrow: "Side by side"; title: "Score by server"
                      helpTitle: "How do I read this table?"
                      helpBody: "Each cell is a server's score in one test, with its rank. Lower is better. A highlighted score was tied with the fastest in that test. A dash means the server was not in that test. Not ranked means it failed too often or gave wrong answers. Point to the cell for the reason." }
            Para { visible: cv.error !== ""; text: cv.error; color: theme.c.red }
            Para { visible: !cv.result && cv.error === ""; text: "Comparing the selected tests…" }
            // The table scrolls sideways when there are more tests than fit.
            Flickable {
                id: table
                visible: !!cv.result
                Layout.fillWidth: true
                Layout.preferredHeight: grid.implicitHeight + (contentWidth > width ? 14 : 0)
                contentWidth: grid.implicitWidth
                contentHeight: grid.implicitHeight
                flickableDirection: Flickable.HorizontalFlick
                boundsBehavior: Flickable.StopAtBounds
                clip: true
                ScrollBar.horizontal: ScrollBar { policy: table.contentWidth > table.width ? ScrollBar.AlwaysOn : ScrollBar.AlwaysOff }
                // a fade at the right edge while more tests lie beyond it, so a cut column reads as "scroll for more"
                Rectangle {
                    parent: table
                    visible: table.contentX + table.width < table.contentWidth - 1
                    anchors { right: parent.right; top: parent.top; bottom: parent.bottom; bottomMargin: 14 }
                    width: Math.ceil(36 * theme.text)
                    gradient: Gradient {
                        orientation: Gradient.Horizontal
                        GradientStop { position: 0; color: Qt.alpha(theme.c.solid, 0) }
                        GradientStop { position: 1; color: theme.c.solid }   // opaque, so the cut column fades out fully
                    }
                }
                ColumnLayout {
                    id: grid
                    spacing: 6
                    RowLayout {
                        spacing: 8
                        Text { visible: !cv.stacked; text: "Server"; color: theme.c.tx3; font.pixelSize: Math.round(11 * theme.text); font.weight: Font.DemiBold
                               Layout.preferredWidth: cv.nameWidth; Layout.alignment: Qt.AlignBottom }
                        Repeater {
                            model: cv.result ? cv.result.runs : []
                            delegate: Text {
                                required property var modelData
                                text: cv.label(modelData) + "\n" + (modelData.network || "") + (modelData.imported ? " (1.2.0)" : "")
                                color: theme.c.tx3; font.pixelSize: Math.round(11 * theme.text); font.weight: Font.DemiBold
                                Layout.preferredWidth: cv.cellWidth; wrapMode: Text.Wrap; maximumLineCount: 3; elide: Text.ElideRight
                                Layout.alignment: Qt.AlignBottom
                            }
                        }
                    }
                    Repeater {
                        model: cv.result ? cv.result.rows : []
                        delegate: Item {
                            id: rowItem
                            required property var modelData
                            implicitWidth: rowLay.implicitWidth
                            implicitHeight: rowLay.implicitHeight
                            GridLayout {
                                id: rowLay
                                readonly property int cellCount: Math.max(1, rowItem.modelData.cells.length)
                                columns: cv.stacked ? cellCount : cellCount + 1
                                columnSpacing: 8; rowSpacing: 4
                                Clip { text: rowItem.modelData.label + cv.change(rowItem.modelData); color: theme.c.tx; font.pixelSize: Math.round(12 * theme.text)
                                       Layout.columnSpan: cv.stacked ? rowLay.cellCount : 1
                                       Layout.preferredWidth: cv.stacked ? Math.min(table.width, rowLay.cellCount * (cv.cellWidth + 8) - 8) : cv.nameWidth }
                                Repeater {
                                    model: rowItem.modelData.cells
                                    delegate: Rectangle {
                                        required property var modelData
                                        readonly property bool has: !!modelData && modelData.score != null
                                        readonly property bool ranked: has && !!modelData.rank
                                        Layout.preferredWidth: cv.cellWidth
                                        implicitHeight: cellText.implicitHeight + 14
                                        radius: 4
                                        color: ranked && modelData.tied_best ? theme.c.accBg : theme.c.card2
                                        border.color: ranked && modelData.tied_best ? theme.c.acc : theme.c.stroke
                                        Rectangle {   // the score as a bar, on one scale for the whole table
                                            visible: parent.ranked
                                            anchors { left: parent.left; bottom: parent.bottom; margins: 3 }
                                            height: 3; radius: 1.5
                                            width: parent.ranked ? Math.max(3, (parent.width - 6) * parent.modelData.score / cv.maxScore) : 0
                                            color: parent.ranked && parent.modelData.tied_best ? theme.c.acc : theme.c.tx3
                                        }
                                        Text {
                                            id: cellText
                                            anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 8 }
                                            text: !parent.modelData ? "-" : parent.ranked ? parent.modelData.score.toFixed(1) + " (#" + parent.modelData.rank + ")" : "Not ranked"
                                            color: parent.ranked ? theme.c.tx : theme.c.tx3
                                            font.pixelSize: Math.round(12 * theme.text); font.weight: parent.ranked && parent.modelData.tied_best ? Font.DemiBold : Font.Normal
                                            elide: Text.ElideRight
                                        }
                                        HoverHandler { id: cellHover }
                                        ToolTip.visible: cellHover.hovered && !!modelData && (modelData.why_not || "") !== ""
                                        ToolTip.text: modelData ? (modelData.why_not || "") : ""
                                        ToolTip.delay: 300
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
        Item { Layout.preferredHeight: 8 }
    }
}
