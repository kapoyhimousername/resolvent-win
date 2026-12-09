// A card heading: a small eyebrow line above the title, and an optional help button on the right. On a
// feature card (level 3) the title is larger, the eyebrow takes the accent color, and a short ruler of
// bearing ticks sits under the eyebrow, like the scale of an instrument.
import QtQuick
import QtQuick.Layouts

RowLayout {
    id: hd
    property string eyebrow: ""
    property string title: ""
    property string helpTitle: ""
    property string helpBody: ""
    property int level: 2
    Layout.fillWidth: true
    spacing: 8
    ColumnLayout {
        spacing: 2
        Layout.fillWidth: true
        Text { visible: hd.eyebrow !== ""; text: hd.eyebrow; color: hd.level >= 3 ? theme.c.acc : theme.c.tx3
               font.pixelSize: Math.round(11 * theme.text); font.weight: Font.DemiBold; font.letterSpacing: 0.8
               font.capitalization: Font.AllUppercase
               Layout.fillWidth: true; wrapMode: Text.Wrap }
        Ticks { visible: hd.level >= 3 && hd.eyebrow !== ""; Layout.topMargin: 2; Layout.bottomMargin: 4 }
        Text { text: hd.title; color: theme.c.tx
               font.pixelSize: Math.round((hd.level >= 3 ? 22 : 16) * theme.text)
               font.weight: hd.level >= 3 ? Font.Bold : Font.DemiBold
               Layout.fillWidth: true; wrapMode: Text.Wrap }
    }
    Help { visible: hd.helpBody !== ""; title: hd.helpTitle || hd.title; body: hd.helpBody; Layout.alignment: Qt.AlignTop }
}
