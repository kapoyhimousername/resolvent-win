// Every address and every number in one table: sort by any column, and copy it for a spreadsheet.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../parts"

Card {
    id: tb
    property var units: []
    property string sortKey: "rank"
    property bool asc: true
    property string filter: ""
    property bool open: false
    readonly property var cols: [
        {k: "rank", t: "#", w: 34}, {k: "label", t: "Resolver address", w: 0}, {k: "protocol", t: "Protocol", w: 64},
        {k: "score", t: "Score", w: 64}, {k: "popular_p50", t: "Visited", w: 64}, {k: "uncached_p50", t: "No cache", w: 70},
        {k: "success", t: "Correct", w: 64}, {k: "failures", t: "Failed", w: 56}]
    readonly property var rows: units.filter(function (u) { return tb.filter === "" || u.label.toLowerCase().indexOf(tb.filter.toLowerCase()) >= 0 })
        .slice().sort(function (a, b) {
            var x = a[tb.sortKey], y = b[tb.sortKey]
            if (x == null && y == null) return 0
            if (x == null) return 1
            if (y == null) return -1
            var c = typeof x === "string" ? x.localeCompare(y) : x - y
            return tb.asc ? c : -c })
    function cell(u, k) {
        var v = u[k]
        if (v == null) return k === "rank" ? "" : "-"
        if (k === "success") return (100 * v).toFixed(1) + "%"
        if (typeof v === "number" && k !== "rank" && k !== "failures") return v.toFixed(1)
        return String(v)
    }
    function csv() {
        var head = ["rank", "label", "protocol", "ip", "score", "score_lo", "score_hi", "popular_p50", "popular_p90", "uncached_p50", "cached_p50", "fresh_p50", "success", "failures", "why_not"]
        var lines = [head.join(",")]
        units.forEach(function (u) {
            lines.push([u.rank, u.label, u.protocol, u.ip, u.score, u.score_ci[0], u.score_ci[1], u.popular_p50, u.popular_p90, u.uncached_p50,
                        u.cached_p50, u.fresh_p50, u.success, u.failures, u.why_not].map(function (v) {
                var t = v == null ? "" : String(v); return /[",\n]/.test(t) ? '"' + t.replace(/"/g, '""') + '"' : t }).join(","))
        })
        return lines.join("\n")
    }
    Layout.fillWidth: true
    Heading { eyebrow: "All numbers"; title: "Table of every address"
              helpBody: "Every resolver address in the test with its main numbers, in milliseconds. Click a column title to sort by it, again to reverse. Copy puts the whole table on the clipboard, ready to paste into a spreadsheet. The test folder also has results.csv with every column." }
    BtnRow {
        Btn { text: tb.open ? "Hide the table" : "Show the table"; tip: "The table has a row for every address"; onClicked: tb.open = !tb.open }
        Btn { text: "Copy as a table"; glyph: "\uE8C8"; tip: "Copies every row, for pasting into Excel or Google Sheets"; onClicked: { backend.copyText(tb.csv()); copied.visible = true } }
    }
    Para { id: copied; visible: false; small: true; text: "Copied " + tb.units.length + " rows." }
    TextField {
        visible: tb.open
        Layout.fillWidth: true
        placeholderText: "Filter the rows"
        font.pixelSize: Math.round(13 * theme.text); color: theme.c.tx; placeholderTextColor: theme.c.tx3; selectByMouse: true
        Accessible.name: "Filter the table"
        background: Rectangle { radius: 4; color: theme.c.card2; border.color: parent.activeFocus ? theme.c.acc : theme.c.stroke2 }
        onTextChanged: tb.filter = text
    }
    // On a narrow window the table scrolls sideways instead of squeezing the columns.
    Flickable {
        visible: tb.open
        Layout.fillWidth: true
        Layout.preferredHeight: tbl.implicitHeight
        contentWidth: Math.max(width, tbl.implicitWidth)
        contentHeight: tbl.implicitHeight
        flickableDirection: Flickable.HorizontalFlick
        boundsBehavior: Flickable.StopAtBounds
        clip: true
        ScrollBar.horizontal: ScrollBar { policy: parent.contentWidth > parent.width ? ScrollBar.AlwaysOn : ScrollBar.AlwaysOff }
        Column {
            id: tbl
            width: Math.max(parent.width, implicitWidth)
            spacing: 0
            readonly property real fixed: tb.cols.reduce(function (a, c) { return a + (c.w ? Math.ceil(c.w * theme.text) + 8 : 0) }, 0)
            readonly property real labelW: Math.max(200 * theme.text, width - fixed - 8)
            Row {
                spacing: 8
                Repeater {
                    model: tb.cols
                    delegate: AbstractButton {
                        required property var modelData
                        width: modelData.w ? Math.ceil(modelData.w * theme.text) : tbl.labelW
                        height: Math.ceil(26 * theme.text)
                        focusPolicy: Qt.StrongFocus
                        Accessible.name: "Sort by " + modelData.t
                        onClicked: { if (tb.sortKey === modelData.k) tb.asc = !tb.asc; else { tb.sortKey = modelData.k; tb.asc = modelData.k === "label" || modelData.k === "rank" || modelData.k === "score" } }
                        contentItem: Text { text: modelData.t + (tb.sortKey === modelData.k ? (tb.asc ? " ↑" : " ↓") : "")
                                            color: theme.c.tx2; font.pixelSize: Math.round(11 * theme.text); font.weight: Font.DemiBold
                                            horizontalAlignment: modelData.w ? Text.AlignRight : Text.AlignLeft; verticalAlignment: Text.AlignVCenter }
                        background: Rectangle { color: "transparent"; FocusRing { control: parent.parent; round: 2 } }
                    }
                }
            }
            Repeater {
                model: tb.open ? tb.rows : []
                delegate: Rectangle {
                    required property var modelData
                    required property int index
                    width: tbl.width; height: Math.ceil(24 * theme.text)
                    color: index % 2 ? "transparent" : theme.c.track
                    Row {
                        anchors.verticalCenter: parent.verticalCenter
                        spacing: 8
                        Repeater {
                            model: tb.cols
                            delegate: Clip {
                                required property var modelData
                                lines: 1
                                width: modelData.w ? Math.ceil(modelData.w * theme.text) : tbl.labelW
                                text: tb.cell(parent.parent.modelData, modelData.k)
                                horizontalAlignment: modelData.w ? Text.AlignRight : Text.AlignLeft
                                color: theme.c.tx; font.pixelSize: Math.round(12 * theme.text)
                            }
                        }
                    }
                }
            }
        }
    }
}
