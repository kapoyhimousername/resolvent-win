// A number with its label, the range it may take, and the reason when the typed value is outside it.
// The value is checked as you type (the engine checks it again on save). With a guide (settingsrules
// FIELD_GUIDE), it also says whether the setting is worth changing, how much it matters, what it controls,
// and what raising or lowering it does.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: nf
    property string label: ""
    property string help: ""
    property real value: 0
    property real from: 0
    property real to: 100
    property int decimals: 0
    property string unit: ""
    property string error: ""         // a problem the caller found (for example from the engine's rules)
    property var guide: null          // {advice, impact, what, higher, lower, advise}
    property string approved: ""      // the approved (default) value as text, shown with the guide
    property string approvedName: "Default"   // what that value is called ("Standard test" for Custom)
    readonly property bool valid: own === "" && error === ""
    // a short shake when a value becomes invalid, the way a login box shakes its head at a wrong password
    transform: Translate { id: nudge }
    onValidChanged: if (!valid && motion.on) shake.restart()
    SequentialAnimation {
        id: shake
        NumberAnimation { target: nudge; property: "x"; to: -7; duration: 45; easing.type: Easing.OutQuad }
        NumberAnimation { target: nudge; property: "x"; to: 6; duration: 70; easing.type: Easing.InOutQuad }
        NumberAnimation { target: nudge; property: "x"; to: -4; duration: 60; easing.type: Easing.InOutQuad }
        NumberAnimation { target: nudge; property: "x"; to: 2; duration: 55; easing.type: Easing.InOutQuad }
        NumberAnimation { target: nudge; property: "x"; to: 0; duration: 50; easing.type: Easing.OutQuad }
    }
    readonly property string own: {
        var t = field.text.trim()
        if (t === "" || isNaN(Number(t))) return "Enter a number."
        var v = Number(t)
        if (decimals === 0 && v !== Math.round(v)) return "Enter a whole number."
        if (v < from - 1e-9 || v > to + 1e-9) return "Enter a value from " + fmt(from) + " to " + fmt(to) + (unit ? " " + unit : "") + "."
        return ""
    }
    signal changed(real v)
    function fmt(v) { v = Number(v) || 0; return decimals === 0 ? String(Math.round(v)) : String(Number(v.toFixed(decimals))) }
    function reset(v) { field.text = fmt(v) }
    Component.onCompleted: field.text = fmt(value)
    // A NaN value is this field's own report of an invalid entry: the typed text stays for the user to fix.
    onValueChanged: if (!isNaN(value) && !field.activeFocus && Number(field.text) !== value) field.text = fmt(value)
    Layout.fillWidth: true
    // in a two-column grid the shorter field of a row sits at the top, level with its neighbor's label
    Layout.alignment: Qt.AlignTop
    spacing: 4
    Text { text: nf.label; color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold
           Layout.fillWidth: true; wrapMode: Text.Wrap }
    // the advice and impact tags on a row of their own, so fields side by side keep their inputs level
    Flow {
        visible: !!nf.guide
        Layout.fillWidth: true
        spacing: 6
        Tag { visible: !!nf.guide
              text: !nf.guide ? "" : ({leave: "Best left as is", adjust: "Worth adjusting", care: "Change with care"})[nf.guide.advice] || ""
              tone: !nf.guide ? "mute" : nf.guide.advice === "adjust" ? "acc" : nf.guide.advice === "care" ? "warn" : "mute"
              tip: !nf.guide ? "" : nf.guide.advise }
        Tag { visible: !!nf.guide
              text: !nf.guide ? "" : ({low: "Low impact", medium: "Medium impact", high: "High impact"})[nf.guide.impact] || ""
              tone: "mute"
              tip: !nf.guide ? "" : nf.guide.impact === "high" ? "Changes the results or the test length a lot" : nf.guide.impact === "medium" ? "Changes the results or the test length somewhat" : "Changes little" }
    }
    RowLayout {
        Layout.fillWidth: true
        spacing: 8
        TextField {
            id: field
            Layout.preferredWidth: Math.ceil(110 * theme.text)
            font.pixelSize: Math.round(13 * theme.text)
            color: theme.c.tx
            selectByMouse: true
            inputMethodHints: Qt.ImhFormattedNumbersOnly
            Accessible.name: nf.label
            background: Rectangle { radius: 4; color: theme.c.card2
                                    border.color: !nf.valid ? theme.c.red : field.activeFocus ? theme.c.acc : theme.c.stroke2
                                    border.width: !nf.valid || field.activeFocus ? 2 : 1 }
            // A field that holds no valid number reports NaN, so the form's checks keep Save off until it is fixed.
            onTextEdited: nf.changed(nf.own === "" ? (nf.decimals === 0 ? Math.round(Number(text)) : Number(text)) : NaN)
        }
        Text { text: (nf.unit ? nf.unit + ", " : "") + nf.fmt(nf.from) + " to " + nf.fmt(nf.to); color: theme.c.tx3
               font.pixelSize: Math.round(12 * theme.text); Layout.fillWidth: true; wrapMode: Text.Wrap }
    }
    Text { visible: !nf.valid; text: nf.own || nf.error; color: theme.c.red; font.pixelSize: Math.round(12 * theme.text)
           Layout.fillWidth: true; wrapMode: Text.Wrap }
    Text { visible: nf.help !== "" || !!nf.guide
           text: nf.guide ? nf.guide.what + (nf.approved !== "" ? " " + nf.approvedName + ": " + nf.approved + (nf.unit ? " " + nf.unit : "") + "." : "") : nf.help
           color: theme.c.tx3; font.pixelSize: Math.round(12 * theme.text)
           Layout.fillWidth: true; wrapMode: Text.Wrap; lineHeight: 1.3 }
    // what raising and lowering it does, as two short lines with arrows
    Repeater {
        model: nf.guide ? [{g: "\uE70E", t: "Higher: " + nf.guide.higher}, {g: "\uE70D", t: "Lower: " + nf.guide.lower}] : []
        delegate: RowLayout {
            required property var modelData
            Layout.fillWidth: true
            spacing: 6
            Glyph { code: modelData.g; size: 10; color: theme.c.tx3; Layout.alignment: Qt.AlignTop; Layout.topMargin: 3 }
            Text { text: modelData.t; color: theme.c.tx3; font.pixelSize: Math.round(12 * theme.text); Layout.fillWidth: true; wrapMode: Text.Wrap; lineHeight: 1.3 }
        }
    }
}
