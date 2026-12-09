// Every server and its main numbers in one table: sort by any column, and copy it into a spreadsheet.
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
        {k: "rank", t: "#", w: 34, tip: "Rank by score. Servers that could not be ranked have none."},
        {k: "label", t: "Server", w: 0, tip: ""},
        {k: "protocol", t: "Protocol", w: 64, tip: ""},
        {k: "score", t: "Score", w: 64, tip: "Average lookup time plus the costs of failed lookups and distant answers, in ms. Lower is better."},
        {k: "popular_p50", t: "Common", w: 64, tip: "Median lookup time for common domains, in ms"},
        {k: "uncached_p50", t: "Uncached", w: 70, tip: "Median lookup time for domains no cache holds, in ms"},
        {k: "success", t: "Correct", w: 64, tip: "Share of lookups answered correctly"},
        {k: "failures", t: "Failed", w: 56, tip: "Number of lookups that failed"}]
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
    // Tab-separated, which Excel and Google Sheets split into cells on paste (commas land in one column).
    function tableText() {
        var head = ["Rank", "Server", "Protocol", "Address", "Score (ms)", "95% range from (ms)", "95% range to (ms)",
                    "Common domains, median (ms)", "Common domains, slowest 10% (ms)", "Uncached domains, median (ms)",
                    "Cached lookups, median (ms)", "New connection, median (ms)", "Correct (%)", "Failed", "Not ranked because"]
        var lines = [head.join("\t")]
        units.forEach(function (u) {
            lines.push([u.rank, u.label, u.protocol, u.ip, u.score, u.score_ci[0], u.score_ci[1], u.popular_p50, u.popular_p90, u.uncached_p50,
                        u.cached_p50, u.fresh_p50, u.success == null ? null : +(100 * u.success).toFixed(2), u.failures, u.why_not].map(function (v) {
                return v == null ? "" : String(v).replace(/[\t\r\n]+/g, " ") }).join("\t"))
        })
        return lines.join("\n")
    }
    Layout.fillWidth: true
    Heading { eyebrow: "All numbers"; title: "All servers"
              helpTitle: "What does the table include?"
              helpBody: "Every server in the test with its main numbers, in milliseconds. Select a column title to sort by it, and select it again to reverse the order. Copy table puts every row on the clipboard, ready to paste into Excel or Google Sheets. The test folder also has results.csv with more columns." }
    BtnRow {
        Btn { text: tb.open ? "Hide table" : "Show table"; tip: tb.open ? "" : (tb.units.length === 1 ? "1 row" : tb.units.length + " rows") + ", one per server"; onClicked: tb.open = !tb.open }
        Btn { text: "Copy table"; glyph: "\uE8C8"; tip: "Copies every row with more columns than shown, ready to paste into Excel or Google Sheets"; onClicked: { backend.copyText(tb.tableText()); copied.visible = true; flash() } }
    }
    Para { id: copied; visible: false; small: true; text: "Copied " + tb.units.length + (tb.units.length === 1 ? " row." : " rows.") }
    TextField {
        visible: tb.open
        Layout.fillWidth: true
        placeholderText: "Filter by server name or address"
        font.pixelSize: Math.round(13 * theme.text); color: theme.c.tx; placeholderTextColor: theme.c.tx3; selectByMouse: true
        Accessible.name: "Filter servers"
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
                        HoverHandler { id: colHover }
                        ToolTip.visible: colHover.hovered && modelData.tip !== ""; ToolTip.delay: 400; ToolTip.text: modelData.tip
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
