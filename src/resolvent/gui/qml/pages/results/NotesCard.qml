// Everything a reader should know besides the ranking: addresses left out and why, names that got no
// address, the shared-cache check, moments set aside, and the events of the test.
import QtQuick
import QtQuick.Layouts
import "../../parts"

Card {
    id: nc
    property var s: null
    readonly property var notRanked: s ? s.units.filter(function (u) { return !u.rank }) : []
    readonly property var cache: s ? (s.operator_cache || []).filter(function (c) { return c.effect_ms != null }) : []
    Layout.fillWidth: true
    visible: !!s
    Heading { eyebrow: "Notes"; title: "Left out, and other things to know" }
    Text { visible: nc.notRanked.length > 0; text: "Not ranked"; color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold; Layout.fillWidth: true; wrapMode: Text.Wrap }
    Repeater { model: nc.notRanked
               delegate: Para { required property var modelData; small: true; text: modelData.label + ": " + (modelData.why_not || modelData.disabled || "not enough answers") } }
    Text { visible: !!nc.s && (nc.s.dead_names || []).length > 0; text: "Names that got no address"; color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text)
           font.weight: Font.DemiBold; Layout.fillWidth: true; wrapMode: Text.Wrap }
    Para { visible: !!nc.s && (nc.s.dead_names || []).length > 0; small: true
           text: nc.s ? (nc.s.dead_names || []).map(function (d) { return d.q }).join(", ") + ". No resolver gave an address for them, so they were left out of every score. Settings, Names marks them so you can take them out." : "" }
    Text { visible: nc.cache.length > 0; text: "Shared caches"; color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold; Layout.fillWidth: true; wrapMode: Text.Wrap }
    Repeater { model: nc.cache
               delegate: Para { required property var modelData; small: true
                                text: modelData.operator + ": a name asked after another of its addresses had asked it came back "
                                      + Math.abs(modelData.effect_ms).toFixed(1) + " ms " + (modelData.effect_ms >= 0 ? "faster" : "slower") + (modelData.adjusted ? ", so that difference was added back to the later lookups."
                                      : ", which is within the noise, so nothing was changed.") } }
    Text { text: "Set aside"; color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold; Layout.fillWidth: true; wrapMode: Text.Wrap }
    Para { small: true
           text: nc.s ? ((nc.s.local && nc.s.local.ping_available) ? nc.s.local.spikes + " slow router moments" : "No router ping")
                 + ((nc.s.disturbed || []).length ? ", and " + nc.s.disturbed.length + " moments when " + nc.s.disturbed.map(function (d) { return d[2] }).join("; ") : "")
                 + ". Lookups from these moments count for no resolver." : "" }
    Text { visible: !!nc.s && (nc.s.events || []).length > 0; text: "During the test"; color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold; Layout.fillWidth: true; wrapMode: Text.Wrap }
    Repeater { model: nc.s ? (nc.s.events || []).slice(0, 20) : []
               delegate: Para { required property var modelData; small: true; color: modelData.level === "warn" ? theme.c.amb : theme.c.tx2
                                text: (nc.s.started && modelData.t ? Math.max(0, Math.round((modelData.t - nc.s.started) / 60)) + " min: " : "") + modelData.what + (modelData.detail ? ". " + modelData.detail : "") } }
}
