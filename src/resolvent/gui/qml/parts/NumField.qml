// A number with its label, the range it may take, and the reason when the typed value is outside it.
// The value is checked as you type (the engine checks it again on save).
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
    readonly property bool valid: own === "" && error === ""
    readonly property string own: {
        var t = field.text.trim()
        if (t === "" || isNaN(Number(t))) return "Needs a number."
        var v = Number(t)
        if (decimals === 0 && v !== Math.round(v)) return "Needs a whole number."
        if (v < from - 1e-9 || v > to + 1e-9) return "Allowed: " + fmt(from) + " to " + fmt(to) + (unit ? " " + unit : "") + "."
        return ""
    }
    signal changed(real v)
    function fmt(v) { v = Number(v) || 0; return decimals === 0 ? String(Math.round(v)) : String(Number(v.toFixed(decimals))) }
    function reset(v) { field.text = fmt(v) }
    Component.onCompleted: field.text = fmt(value)
    onValueChanged: if (!field.activeFocus && Number(field.text) !== value) field.text = fmt(value)
    Layout.fillWidth: true
    spacing: 4
    Text { text: nf.label; color: theme.c.tx; font.pixelSize: Math.round(13 * theme.text); font.weight: Font.DemiBold
           Layout.fillWidth: true; wrapMode: Text.Wrap }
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
            onTextEdited: if (nf.own === "") nf.changed(Number(text))
        }
        Text { text: (nf.unit ? nf.unit + ", " : "") + nf.fmt(nf.from) + " to " + nf.fmt(nf.to); color: theme.c.tx3
               font.pixelSize: Math.round(12 * theme.text); Layout.fillWidth: true; wrapMode: Text.Wrap }
    }
    Text { visible: !nf.valid; text: nf.own || nf.error; color: theme.c.red; font.pixelSize: Math.round(12 * theme.text)
           Layout.fillWidth: true; wrapMode: Text.Wrap }
    Text { visible: nf.help !== ""; text: nf.help; color: theme.c.tx3; font.pixelSize: Math.round(12 * theme.text)
           Layout.fillWidth: true; wrapMode: Text.Wrap; lineHeight: 1.3 }
}
