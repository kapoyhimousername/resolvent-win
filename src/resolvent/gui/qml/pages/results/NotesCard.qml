// Two cards from one file. part "unranked": the servers not ranked and why. part "notes": what else a reader
// should know about this result: domains with no answer, the shared-cache check, excluded time, and events.
import QtQuick
import QtQuick.Layouts
import "../../parts"

Card {
    id: nc
    property var s: null
    property string part: "notes"
    readonly property var notRanked: s ? s.units.filter(function (u) { return !u.rank }) : []
    readonly property var cache: s ? (s.operator_cache || []).filter(function (c) { return c.effect_ms != null }) : []
    readonly property bool hasNotes: !!s && ((s.dead_names || []).length > 0 || cache.length > 0 || !!s.excluded_note || (s.events || []).length > 0)
    Layout.fillWidth: true
    visible: !!s && (part === "unranked" ? notRanked.length > 0 : hasNotes)
    Heading { eyebrow: nc.part === "unranked" ? "Reliability" : "Notes"
              title: nc.part === "unranked" ? "Not ranked (" + nc.notRanked.length + ")" : "Notes on this result"
              helpTitle: nc.part === "unranked" ? "Why are some servers not ranked?" : ""
              helpBody: nc.part === "unranked" ? "A server is ranked only when it answered at least " + (nc.s && nc.s.scoring && nc.s.scoring.reliability_floor ? +(100 * nc.s.scoring.reliability_floor).toFixed(1) : 98) + "% of lookups correctly, had enough lookups to judge, was not stopped during the test, and did not rewrite answers for domains that do not exist. The limits are set in Settings > Limits and scoring. Each line below gives the reason." : "" }
    Repeater { model: nc.part === "unranked" ? nc.notRanked : []
               delegate: Para { required property var modelData; small: true
                                text: modelData.label + ": " + (modelData.why_not || modelData.disabled || (modelData.eligible ? "Shown for reference only." : "Too few correct answers to rank.")) } }
    Text { visible: nc.part === "notes" && !!nc.s && (nc.s.dead_names || []).length > 0; text: "Domains with no answer"; color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text)
           font.weight: Font.DemiBold; Layout.fillWidth: true; wrapMode: Text.Wrap }
    Para { visible: nc.part === "notes" && !!nc.s && (nc.s.dead_names || []).length > 0; small: true
           text: nc.s ? (nc.s.dead_names || []).map(function (d) { return d.q }).join(", ") + ". No server returned an address for these domains, so they were excluded from every score. Settings > Domains marks them so you can remove them." : "" }
    Text { visible: nc.part === "notes" && nc.cache.length > 0; text: "Shared caches"; color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold; Layout.fillWidth: true; wrapMode: Text.Wrap }
    Repeater { model: nc.part === "notes" ? nc.cache : []
               delegate: Para { required property var modelData; small: true
                                // a summary written before the note was saved: the finding alone
                                text: modelData.note || (modelData.operator + ": lookups of a domain that another " + modelData.operator + " server had already looked up were "
                                      + Math.abs(modelData.effect_ms).toFixed(1) + " ms " + (modelData.effect_ms >= 0 ? "faster." : "slower.")) } }
    Text { visible: nc.part === "notes" && !!nc.s && !!nc.s.excluded_note; text: "Excluded time"; color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold; Layout.fillWidth: true; wrapMode: Text.Wrap }
    Para { small: true; visible: nc.part === "notes" && !!nc.s && !!nc.s.excluded_note; text: nc.s ? (nc.s.excluded_note || "") : "" }
    Text { visible: nc.part === "notes" && !!nc.s && (nc.s.events || []).length > 0; text: "Events during the test"; color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold; Layout.fillWidth: true; wrapMode: Text.Wrap }
    Repeater { model: nc.part === "notes" && nc.s ? (nc.s.events || []).slice(0, 20) : []
               delegate: Para { required property var modelData; small: true; color: modelData.level === "warn" ? theme.c.amb : theme.c.tx2
                                text: (nc.s.started && modelData.t ? Math.max(0, Math.round((modelData.t - nc.s.started) / 60)) + " min: " : "") + modelData.what + (modelData.detail ? ". " + modelData.detail : "") } }
}
