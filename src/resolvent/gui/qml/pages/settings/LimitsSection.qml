// Speed limits, the Custom test length, and how tests are scored.
// Speed limits can go down as far as a test can still finish, and up by at most 20% over the approved
// values. Scoring changes judge every test again the next time it is opened, so all tests stay comparable.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../parts"

ColumnLayout {
    id: sec
    property var page: null
    property var lim: ({household: {}, mobile: {}})
    property var custom: ({})
    property var scoring: ({})
    property var dirty: ({household: false, mobile: false, custom: false, scoring: false})
    Layout.fillWidth: true
    spacing: 16
    readonly property var st: page ? page.st : null
    readonly property bool twoCols: !!page && page.inner >= 620 * theme.text
    function load(part) {
        if (!st) return
        var d = Object.assign({}, dirty)
        if (!part || part === "household") { lim = Object.assign({}, lim, {household: Object.assign({}, st.limits.household.values)}); d.household = false }
        if (!part || part === "mobile") { lim = Object.assign({}, lim, {mobile: Object.assign({}, st.limits.mobile.values)}); d.mobile = false }
        if (!part || part === "custom") { custom = JSON.parse(JSON.stringify(st.custom || st.custom_template)); d.custom = false }
        if (!part || part === "scoring") { scoring = Object.assign({}, st.analysis); d.scoring = false }
        dirty = d
        refreshFields()
    }
    signal refreshFields()
    Connections { target: sec.page; function onStChanged() {
        if (!sec.st) return
        ["household", "mobile", "custom", "scoring"].forEach(function (p) { if (!sec.dirty[p]) sec.load(p) }) } }
    Component.onCompleted: load()
    function mark(part) { var d = Object.assign({}, dirty); d[part] = true; dirty = d }
    function setLim(b, k, v) { var l = Object.assign({}, lim); l[b] = Object.assign({}, l[b]); l[b][k] = v; lim = l; mark(b) }
    function setCustom(k, v) { var c = Object.assign({}, custom); c[k] = v; custom = c; mark("custom") }
    function setScoring(k, v) { var s = Object.assign({}, scoring); s[k] = v; scoring = s; mark("scoring") }
    function problems(kind, value, extra) { return st ? backend.checkSetting(kind, value, extra) : [] }
    function errorFor(list, f) { return list.filter(function (p) { return p.field === f }).map(function (p) { return p.error }).join(" ") }
    readonly property var setIds: st ? st.sets.map(function (s) { return s.id }) : []
    readonly property var customProblems: problems("custom", custom, setIds)
    readonly property var scoringProblems: problems("analysis", scoring, null)

    component Limits: Card {
        id: lc
        property var s: null
        property string budget: "household"
        property string title: ""
        property string help: ""
        readonly property var info: lc.s.st ? lc.s.st.limits[budget] : null
        readonly property var approved: {
            var a = {}
            if (info) for (var k in info.ranges) a[k] = info.ranges[k].approved
            return a
        }
        readonly property var probs: info ? lc.s.problems("limits", lc.s.lim[budget], approved) : []
        Layout.fillWidth: true
        Heading { eyebrow: "Speed limits"; title: lc.title; helpBody: lc.help }
        GridLayout {
            Layout.fillWidth: true
            columns: lc.s.twoCols ? 2 : 1
            columnSpacing: 20; rowSpacing: 12
            Repeater {
                model: lc.info ? ["total_qps", "per_unit_qps", "per_zone_uncached_qps", "connect_probe_qps"] : []
                delegate: NumField {
                    id: f
                    required property var modelData
                    readonly property var r: lc.info.ranges[modelData]
                    label: r.label
                    from: r.min; to: r.max; decimals: 1; unit: "per second"
                    value: lc.s.lim[lc.budget][modelData] !== undefined ? lc.s.lim[lc.budget][modelData] : r.approved
                    help: "Approved: " + r.approved
                    error: lc.s.errorFor(lc.probs, modelData)
                    onChanged: function (v) { lc.s.setLim(lc.budget, modelData, v) }
                    Connections { target: lc.s; function onRefreshFields() { f.reset(lc.s.lim[lc.budget][f.modelData]) } }
                }
            }
        }
        BtnRow {
            Btn { text: "Save the limits"; accent: true; glyph: "\uE74E"; enabled: lc.s.dirty[lc.budget] && lc.probs.length === 0
                  tip: "Tests from now on keep to these limits"
                  onClicked: lc.s.page.apply("limits_save", {budget: lc.budget, values: lc.s.lim[lc.budget]}, function (ok) { if (ok) lc.s.load(lc.budget) }) }
            Btn { text: "Undo my edits"; enabled: lc.s.dirty[lc.budget]; tip: "Go back to what is saved"; onClicked: lc.s.load(lc.budget) }
            Btn { visible: !!lc.info && lc.info.changed; text: "Put back the approved limits"; tip: "Your limits are deleted"
                  onClicked: lc.s.page.apply("limits_save", {budget: lc.budget, reset: true}, function () { lc.s.load(lc.budget) }) }
        }
    }

    Limits { s: sec; budget: "household"; title: "On home internet"
             help: "How fast a test may ask on fiber or DSL. Lower limits are kinder to the resolvers and to others on the network, and make a test take longer. Limits can go up by at most 20% over the approved values, so a test never loads a resolver or your network much more than agreed. A resolver that answers errors under load is paused by the test either way." }
    Limits { s: sec; budget: "mobile"; title: "On mobile data and hotspots"
             help: "The same limits for mobile data, a phone hotspot or a pocket Wi-Fi. They start at half the home values, because mobile networks are shared by many more people and data costs money." }

    Card {
        Layout.fillWidth: true
        Heading { eyebrow: "Test length"; title: "Custom"
                  helpBody: "Quick, Standard, Thorough and Overnight stay fixed, so tests of one length can always be compared. Custom is your own length. Its tests show on the Results page and can be compared, but Decide does not count them, because their length differs from test to test." }
        Para { small: true; text: sec.st && sec.st.custom_saved ? "Custom is on the Test page." : "Save to add Custom to the Test page. It starts from the Standard length." }
        GridLayout {
            Layout.fillWidth: true
            columns: sec.twoCols ? 2 : 1
            columnSpacing: 20; rowSpacing: 12
            Repeater {
                model: sec.st ? ["sample_names", "repeats", "uncached", "fresh_connections", "rounds", "round_interval_min"] : []
                delegate: NumField {
                    id: cf
                    required property var modelData
                    readonly property var r: sec.st.custom_ranges[modelData]
                    visible: modelData !== "round_interval_min" || Number(sec.custom.rounds) > 1
                    label: r[2]; from: r[0]; to: r[1]; decimals: 0
                    unit: modelData === "round_interval_min" ? "minutes" : ""
                    value: sec.custom[modelData] || 0
                    error: sec.errorFor(sec.customProblems, modelData)
                    onChanged: function (v) { sec.setCustom(modelData, v) }
                    Connections { target: sec; function onRefreshFields() { cf.reset(sec.custom[cf.modelData] || 0) } }
                }
            }
        }
        Text { text: "Lists of names"; color: theme.c.tx; font.weight: Font.DemiBold; font.pixelSize: Math.round(13 * theme.text); Layout.fillWidth: true }
        Para { small: true; text: "None picked means the lists used by default." }
        Flow {
            Layout.fillWidth: true; spacing: 8
            Repeater {
                model: sec.st ? sec.st.sets : []
                delegate: CheckChip { required property var modelData; title: modelData.description; sub: modelData.names.length + " names"
                                      on: (sec.custom.domain_sets || []).indexOf(modelData.id) >= 0; tip: "Look up the names in this list"
                                      onFlip: { var a = (sec.custom.domain_sets || []).slice(), i = a.indexOf(modelData.id)
                                                if (i >= 0) a.splice(i, 1); else a.push(modelData.id); sec.setCustom("domain_sets", a) } }
            }
        }
        Flow {
            Layout.fillWidth: true; spacing: 8
            CheckChip { title: "Check the answers"; sub: "Which server each address leads to"; on: !!sec.custom.answer_quality
                        tip: "Times a connection to the address each resolver answered with"; onFlip: sec.setCustom("answer_quality", !sec.custom.answer_quality) }
            CheckChip { title: "Time the websites"; sub: "Over HTTPS, after the lookups"; on: !!sec.custom.http_probes
                        tip: "Opens the websites in Settings at each resolver's address"; onFlip: sec.setCustom("http_probes", !sec.custom.http_probes) }
            CheckChip { visible: !!sec.custom.http_probes; title: "Small requests only"; sub: "For a slow or metered connection"; on: !!sec.custom.http_light_only
                        tip: "Every website gets only a small request"; onFlip: sec.setCustom("http_light_only", !sec.custom.http_light_only) }
        }
        Repeater {
            model: sec.customProblems.filter(function (p) { return ["domain_sets", "answer_quality", "http_probes", "http_light_only", "ip_policy"].indexOf(p.field) >= 0 })
            delegate: Para { required property var modelData; small: true; color: theme.c.red; text: modelData.error }
        }
        BtnRow {
            Btn { text: sec.st && sec.st.custom_saved ? "Save Custom" : "Add Custom to the Test page"; accent: true; glyph: "\uE74E"
                  enabled: (sec.dirty.custom || (!!sec.st && !sec.st.custom_saved)) && sec.customProblems.length === 0
                  tip: "Custom shows on the Test page with these settings"
                  onClicked: sec.page.apply("custom_save", {profile: sec.custom}, function (ok) { if (ok) sec.load("custom") }) }
            Btn { text: "Undo my edits"; enabled: sec.dirty.custom; tip: "Go back to what is saved"; onClicked: sec.load("custom") }
            Btn { visible: !!sec.st && sec.st.custom_saved; text: "Remove Custom"; tip: "Custom leaves the Test page. Its tests stay on the Results page."
                  onClicked: sec.page.apply("custom_save", {remove: true}, function () { sec.load("custom") }) }
        }
    }

    Card {
        Layout.fillWidth: true
        Heading { eyebrow: "Scoring"; title: "How tests are scored"
                  helpBody: "These decide each resolver's score and rank. When you change them, every test is judged again by the new values the next time you open it, so all tests are ranked by the same rules. The approved values suit a household: change them only with a reason." }
        GridLayout {
            Layout.fillWidth: true
            columns: sec.twoCols ? 2 : 1
            columnSpacing: 20; rowSpacing: 12
            Repeater {
                model: sec.st ? ["popular_weight", "reliability_floor", "failure_cost_ms", "min_samples"] : []
                delegate: NumField {
                    id: sf
                    required property var modelData
                    readonly property var r: sec.st.analysis_ranges[modelData]
                    label: r[2]; from: r[0]; to: r[1]
                    decimals: modelData === "min_samples" ? 0 : modelData === "failure_cost_ms" ? 0 : modelData === "reliability_floor" ? 3 : 2
                    unit: modelData === "failure_cost_ms" ? "ms" : ""
                    value: sec.scoring[modelData] || 0
                    help: "Approved: " + sec.st.analysis_defaults[modelData]
                    error: sec.errorFor(sec.scoringProblems, modelData)
                    onChanged: function (v) { sec.setScoring(modelData, v) }
                    Connections { target: sec; function onRefreshFields() { sf.reset(sec.scoring[sf.modelData] || 0) } }
                }
            }
        }
        BtnRow {
            Btn { text: "Save the scoring"; accent: true; glyph: "\uE74E"; enabled: sec.dirty.scoring && sec.scoringProblems.length === 0
                  tip: "Every test is judged again by these the next time it is opened"
                  onClicked: sec.page.apply("analysis_save", {analysis: sec.scoring}, function (ok) { if (ok) sec.load("scoring") }) }
            Btn { text: "Undo my edits"; enabled: sec.dirty.scoring; tip: "Go back to what is saved"; onClicked: sec.load("scoring") }
            Btn { visible: !!sec.st && JSON.stringify(sec.st.analysis) !== JSON.stringify(sec.st.analysis_defaults)
                  text: "Put back the approved scoring"; tip: "Your scoring values are deleted"
                  onClicked: sec.page.apply("analysis_save", {reset: true}, function () { sec.load("scoring") }) }
        }
    }
}
