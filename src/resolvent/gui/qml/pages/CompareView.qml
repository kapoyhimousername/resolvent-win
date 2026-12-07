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
    // Used by the layout check: pick the first n tests.
    function pickFirst(n) { picked = runs.slice(0, n).map(function (r) { return r.run_id }); refresh() }
    function toggle(id) {
        var p = picked.slice(), i = p.indexOf(id)
        if (i >= 0) p.splice(i, 1); else p.push(id)
        picked = p
        refresh()
    }
    function refresh() {
        result = null; error = ""
        if (picked.length < 2) return
        // Oldest first, so columns read left to right in time.
        var ids = runs.filter(function (r) { return picked.indexOf(r.run_id) >= 0 })
                      .sort(function (a, b) { return (a.started || 0) - (b.started || 0) }).map(function (r) { return r.run_id })
        app.call("compare", {run_ids: ids}, function (ok, d) { if (ok) cv.result = d; else cv.error = d })
    }
    readonly property real maxScore: {
        if (!result) return 1
        var m = 1
        result.rows.forEach(function (row) { row.cells.forEach(function (c) { if (c && c.hi != null) m = Math.max(m, c.hi); else if (c && c.score != null) m = Math.max(m, c.score) }) })
        return m
    }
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
            Heading { eyebrow: "Compare"; title: "Pick the tests to compare (" + cv.picked.length + ")"
                      helpBody: "Pick two or more tests. Each resolver gets one row and each test one column, oldest on the left. Tests from different networks can be compared, but their scores describe different networks." }
            Para { visible: cv.runs.length < 2; text: "Comparing needs at least two tests. Run another test, or import your Resolvent 1.2.0 results." }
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
                        on: cv.picked.indexOf(modelData.run_id) >= 0
                        tip: modelData.headline || ""
                        onFlip: cv.toggle(modelData.run_id)
                    }
                }
            }
        }
        Card {
            visible: cv.picked.length >= 2
            Layout.fillWidth: true
            Heading { eyebrow: "Side by side"; title: "Score per resolver"
                      helpBody: "Lower is better. A highlighted score was tied with the best in that test. A dash means the resolver was not in that test, and \"not ranked\" means it failed too often or gave wrong answers (hover for the reason)." }
            Para { visible: cv.error !== ""; text: cv.error; color: theme.c.red }
            Para { visible: !cv.result && cv.error === ""; text: "Lining up the tests." }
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
                ColumnLayout {
                    id: grid
                    spacing: 6
                    RowLayout {
                        spacing: 8
                        Text { visible: !cv.stacked; text: "Resolver"; color: theme.c.tx3; font.pixelSize: Math.round(11 * theme.text); font.weight: Font.DemiBold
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
                                Clip { text: rowItem.modelData.label; color: theme.c.tx; font.pixelSize: Math.round(12 * theme.text)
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
                                            text: !parent.modelData ? "-" : parent.ranked ? parent.modelData.score.toFixed(1) + " (#" + parent.modelData.rank + ")" : "not ranked"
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
