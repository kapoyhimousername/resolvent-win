// What one server's score is made of (the bar adds up to the score), and everything else measured about it.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../parts"

Card {
    id: dc
    function lookups(n) { return n + (n === 1 ? " lookup" : " lookups") }
    property var u: null
    property var answers: []          // the summary's answer distance rows
    property var https: []            // the summary's HTTPS rows
    readonly property var ans: u ? answers.filter(function (a) { return a.uid === dc.u.uid })[0] || null : null
    readonly property var sites: u ? https.filter(function (h) { return h.uid === dc.u.uid }) : []
    function ms(v) { return v == null ? "Not measured" : v.toFixed(1) + " ms" }
    function pct(v) { return v == null ? "Not measured" : (100 * v).toFixed(1) + "%" }
    // The parts of the score in the order of report.PARTS (the report draws the same ones in the same colors).
    readonly property var parts: u && u.score != null ? [
        {k: "Lookup time", v: u.expected != null ? u.expected : (u.everyday || 0), c: theme.c.s1,
         tip: "Mean time per lookup of common and uncached domains, by the weights in Settings > Limits and scoring. The slowest 1% are capped."},
        {k: "New connections", v: u.fresh_cost || 0, c: theme.c.s3,
         tip: "Idle encrypted connections are closed. The next lookup waits for a new one. This is that extra time for the share of lookups set in Settings > Limits and scoring."},
        {k: "Resent lookups", v: u.resent_cost || 0, c: theme.c.s5,
         tip: "A UDP lookup with no answer is sent again after 1 second. This is that wait averaged over all lookups."},
        {k: "Distant answers", v: u.answer_cost != null ? u.answer_cost : (u.answer_excess || 0), c: theme.c.s4,
         tip: "Extra time to reach the websites when this server's answers point farther away than the nearest address found. It counts 3 times by default because a page fetch makes at least 3 round trips."},
        {k: "Failed lookups", v: u.fail_cost || 0, c: theme.c.s7,
         tip: "Share of lookups that failed multiplied by the cost in Settings > Limits and scoring. A device waits that long before it tries again."}] : []
    readonly property real partSum: parts.reduce(function (a, p) { return a + p.v }, 0)
    Layout.fillWidth: true
    visible: !hide && (!!u)
    Heading { eyebrow: "Details"; title: dc.u ? dc.u.label : ""
              helpTitle: "How is the score made up?"
              helpBody: "The bar shows the parts that add up to the score. Point to a part to see what it is. Times below the bar are medians unless they say otherwise." }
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
                visible: modelData.v > 0.05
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
                {k: "Median of common domains", v: dc.ms(dc.u.popular_p50)},
                {k: "Slowest 10% of common domains", v: dc.ms(dc.u.popular_p90) + " or more"},
                {k: "Slowest 1% of common domains", v: dc.ms(dc.u.popular_p99) + " or more"},
                {k: "Cached lookups", v: dc.ms(dc.u.cached_p50)},
                {k: "Uncached domains", v: dc.ms(dc.u.uncached_p50)},
                {k: "8 lookups at once, until the last answer", v: dc.ms(dc.u.burst_p50)},
                {k: "First lookup on a new connection", v: dc.u.protocol === "udp" || dc.u.protocol === "tcp" ? "Not applicable to unencrypted DNS" : dc.ms(dc.u.fresh_p50)},
                {k: "Resent lookups", v: dc.u.protocol === "udp" ? dc.lookups(dc.u.resent || 0) : "Not applicable to this protocol"},
                {k: "Answered correctly", v: dc.pct(dc.u.success) + (dc.u.success_lo != null ? " (95% range starts at " + dc.pct(dc.u.success_lo) + ")" : "")},
                {k: "Failed", v: dc.u.failures + " of " + dc.u.sent + (Object.keys(dc.u.failure_kinds || {}).length
                    ? " (" + Object.keys(dc.u.failure_kinds).map(function (k) { return dc.u.failure_kinds[k] + " " + k }).join(", ") + ")" : "")},
                {k: "Blocked by filtering", v: dc.lookups(dc.u.filtered || 0)},
                {k: "Reconnections", v: dc.u.protocol === "udp" || dc.u.protocol === "tcp" ? "Not applicable to unencrypted DNS"
                    : dc.u.reconnects + " of " + dc.u.reconnect_base + (dc.u.connect_p50 != null ? ", " + dc.ms(dc.u.connect_p50) + " to connect" : "")},
                {k: "Set aside during router delays or packet loss", v: dc.lookups(dc.u.spike_set_aside || 0)},
                {k: "Distant answers", v: dc.ans ? dc.ans.far + " of " + theme.count(dc.ans.names, "domain") + " pointed farther than the nearest server found" : "Not checked"},
                {k: "Website response over HTTPS", v: dc.u.https_ttfb != null ? dc.ms(dc.u.https_ttfb) + " to the first byte, across " + theme.count(dc.u.https_sites, "website") : "Not timed"},
                {k: "Shared cache correction", v: dc.u.sibling_adjust_ms ? "+" + dc.u.sibling_adjust_ms.toFixed(1) + " ms added to lookups that another of its servers had already asked" : "None needed"}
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
           text: dc.ans ? "Most distant answers: " + dc.ans.worst.map(function (w) { return w.q + " +" + w.extra_ms.toFixed(0) + " ms" + (w.as_name ? " (" + w.as_name + ")" : "") }).join(", ") + "." : "" }
    Para { visible: dc.sites.length > 0; small: true
           text: "Websites: " + dc.sites.map(function (h) { return h.site + " " + h.ms.toFixed(0) + " ms" }).join(", ") + "." }
}
