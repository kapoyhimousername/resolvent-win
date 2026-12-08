// What one resolver address's score is made of, and everything else measured about it.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../parts"

Card {
    id: dc
    property var u: null
    property var answers: []          // the summary's answer distance rows
    property var https: []            // the summary's HTTPS rows
    readonly property var ans: u ? answers.filter(function (a) { return a.uid === dc.u.uid })[0] || null : null
    readonly property var sites: u ? https.filter(function (h) { return h.uid === dc.u.uid }) : []
    function ms(v) { return v == null ? "not measured" : v.toFixed(1) + " ms" }
    function pct(v) { return v == null ? "not measured" : (100 * v).toFixed(1) + "%" }
    readonly property var parts: u && u.score != null ? [
        {k: "Everyday wait", v: u.everyday || 0, c: theme.c.s1, tip: "The average wait for one lookup, mixing names people visit and names no cache holds"},
        {k: "Failed lookups", v: u.fail_cost || 0, c: theme.c.s2, tip: "Each failed lookup costs a device a retry: the failure cost in Settings, times the share that failed"},
        {k: "Farther answers", v: u.answer_excess || 0, c: theme.c.s4, tip: "Extra time to reach the address it answered with, compared with the nearest address any resolver gave"}] : []
    readonly property real partSum: parts.reduce(function (a, p) { return a + p.v }, 0)
    Layout.fillWidth: true
    visible: !!u
    Heading { eyebrow: "Details"; title: dc.u ? dc.u.label : ""
              helpBody: "The score adds the everyday wait, the cost of failed lookups, and the extra distance of its answers. The numbers below are the medians (the middle value) of each kind of lookup." }
    // the score as one bar, split into its parts
    Row {
        visible: dc.parts.length > 0
        Layout.fillWidth: true
        spacing: 2
        Repeater {
            model: dc.parts
            delegate: Rectangle {
                required property var modelData
                visible: modelData.v > 0.05
                width: Math.max(4, (parent.width - 4) * modelData.v / Math.max(0.1, dc.partSum)); height: 12; radius: 4
                color: modelData.c
                HoverHandler { id: ph }
                ToolTip.visible: ph.hovered; ToolTip.text: modelData.k + ": " + modelData.v.toFixed(1) + " ms. " + modelData.tip
            }
        }
    }
    Flow {
        visible: dc.parts.length > 0
        Layout.fillWidth: true; spacing: 14
        Repeater {
            model: dc.parts
            delegate: Row {
                required property var modelData
                spacing: 6
                Rectangle { width: 10; height: 10; radius: 3; color: modelData.c; anchors.verticalCenter: parent.verticalCenter }
                Text { text: modelData.k + " " + modelData.v.toFixed(1) + " ms"; color: theme.c.tx2; font.pixelSize: Math.round(12 * theme.text) }
            }
        }
    }
    GridLayout {
        Layout.fillWidth: true
        columns: dc.width > 640 * theme.text ? 3 : dc.width > 420 * theme.text ? 2 : 1
        columnSpacing: 16; rowSpacing: 8
        Repeater {
            model: dc.u ? [
                {k: "Score", v: dc.u.score != null ? dc.ms(dc.u.score) + " (95% range " + dc.ms(dc.u.score_ci[0]) + " to " + dc.ms(dc.u.score_ci[1]) + ")" : (dc.u.why_not || "not ranked")},
                {k: "Names people visit, middle", v: dc.ms(dc.u.popular_p50)},
                {k: "Names people visit, slow 10%", v: dc.ms(dc.u.popular_p90)},
                {k: "Names people visit, slowest 1%", v: dc.ms(dc.u.popular_p99)},
                {k: "Names it had cached", v: dc.ms(dc.u.cached_p50)},
                {k: "Names no cache holds", v: dc.ms(dc.u.uncached_p50)},
                {k: "On a new connection", v: dc.ms(dc.u.fresh_p50)},
                {k: "Answered correctly", v: dc.pct(dc.u.success) + (dc.u.success_lo != null ? " (at least " + dc.pct(dc.u.success_lo) + ")" : "")},
                {k: "Failed", v: dc.u.failures + " of " + dc.u.sent + (Object.keys(dc.u.failure_kinds || {}).length
                    ? ": " + Object.keys(dc.u.failure_kinds).map(function (k) { return dc.u.failure_kinds[k] + " " + k }).join(", ") : "")},
                {k: "Refused on purpose (filtering)", v: String(dc.u.filtered || 0)},
                {k: "Reconnections", v: dc.u.protocol === "udp" || dc.u.protocol === "tcp" ? "not used by plain DNS"
                    : dc.u.reconnects + " of " + dc.u.reconnect_base + (dc.u.connect_p50 != null ? ", " + dc.ms(dc.u.connect_p50) + " to connect" : "")},
                {k: "Set aside (slow router moments)", v: String(dc.u.spike_set_aside || 0) + " lookups"},
                {k: "Farther answers", v: dc.ans ? dc.ans.far + " of " + dc.ans.names + " names pointed farther than the best" : "not checked"},
                {k: "Websites over HTTPS", v: dc.u.https_ttfb != null ? dc.ms(dc.u.https_ttfb) + " to the first byte, " + dc.u.https_sites + " sites" : "not timed"},
                {k: "Shared cache correction", v: dc.u.sibling_adjust_ms ? "+" + dc.u.sibling_adjust_ms.toFixed(1) + " ms added back" : "none needed"}
            ] : []
            delegate: ColumnLayout {
                required property var modelData
                Layout.fillWidth: true
                spacing: 1
                Text { text: modelData.k; color: theme.c.tx3; font.pixelSize: Math.round(11 * theme.text); Layout.fillWidth: true; wrapMode: Text.Wrap }
                Text { text: modelData.v; color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text); Layout.fillWidth: true; wrapMode: Text.Wrap }
            }
        }
    }
    Para { visible: !!dc.ans && dc.ans.worst.length > 0; small: true
           text: dc.ans ? "Farthest answers: " + dc.ans.worst.map(function (w) { return w.q + " +" + w.extra_ms.toFixed(0) + " ms" + (w.as_name ? " (" + w.as_name + ")" : "") }).join(", ") + "." : "" }
    Para { visible: dc.sites.length > 0; small: true
           text: "Websites: " + dc.sites.map(function (h) { return h.site + " " + h.ms.toFixed(0) + " ms" }).join(", ") + "." }
}
