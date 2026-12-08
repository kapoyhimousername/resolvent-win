// How answer times moved during the test, for the best few resolvers and your network's DNS, with the router
// ping on its own chart below (one axis per chart) and the moments set aside shaded on both.
import QtQuick
import QtQuick.Layouts
import "../../parts"

Card {
    id: tc
    property var s: null
    property var ranked: []
    readonly property real t0: s ? (s.started || 0) : 0
    readonly property var picks: {
        var out = ranked.slice(0, 3)
        var base = s ? s.units.filter(function (u) { return u.baseline && u.score != null })[0] : null
        if (base && !out.some(function (u) { return u.uid === base.uid })) out.push(base)
        return out
    }
    readonly property var colors: [theme.c.s1, theme.c.s2, theme.c.s3, theme.c.s7]
    readonly property var bands: s ? (s.spike_windows || []).concat((s.disturbed || []).map(function (d) { return [d[0], d[1]] }))
                                       .map(function (b) { return [b[0] - tc.t0, b[1] - tc.t0] }) : []
    Layout.fillWidth: true
    visible: !!s && picks.length > 0 && picks[0].timeline && picks[0].timeline.length > 1
    Heading { eyebrow: "Over time"; title: "Answer times during the test"
              helpBody: "The middle answer time in each " + (tc.s ? tc.s.bucket_s : 10) + "-second slice, for the three best addresses and your network's DNS. Shaded slices were set aside for every resolver alike: the router was slow, or the PC paused. A line that climbs at one moment while the others stay flat points at that resolver, not at your network." }
    LineChart {
        series: tc.picks.map(function (u, i) {
            return {name: u.baseline ? "Your network's DNS" : u.label, color: tc.colors[i],
                    points: (u.timeline || []).map(function (p) { return [p[0] - tc.t0, p[1]] })} })
        bands: tc.bands
    }
    Text { text: "Router ping"; color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold; Layout.fillWidth: true
           visible: !!tc.s && (tc.s.ping_series || []).length > 1 }
    LineChart {
        visible: !!tc.s && (tc.s.ping_series || []).length > 1
        chartHeight: 90 * theme.text
        series: tc.s ? [{name: "Router ping, slowest in each slice", color: theme.c.tx3,
                         points: (tc.s.ping_series || []).map(function (p) { return [p[0] - tc.t0, p[2]] })}] : []
        bands: tc.bands
    }
    Para { small: true; visible: !!tc.s && !!tc.s.local
           text: tc.s && tc.s.local ? (tc.s.local.ping_available ? "Router ping usually " + (tc.s.local.ping_usual_ms || 0).toFixed(0) + " ms. "
                 + tc.s.local.spikes + " slow moments set aside." : "Your router did not answer ping, so slow moments could not be set aside.") : "" }
}
