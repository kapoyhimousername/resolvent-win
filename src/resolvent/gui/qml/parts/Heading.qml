// A card heading: a small eyebrow line above the title, and an optional help button on the right.
import QtQuick
import QtQuick.Layouts

RowLayout {
    id: hd
    property string eyebrow: ""
    property string title: ""
    property string helpTitle: ""
    property string helpBody: ""
    Layout.fillWidth: true
    spacing: 8
    ColumnLayout {
        spacing: 2
        Layout.fillWidth: true
        Text { visible: hd.eyebrow !== ""; text: hd.eyebrow.toUpperCase(); color: theme.c.tx3
               font.pixelSize: Math.round(11 * theme.text); font.weight: Font.DemiBold; font.letterSpacing: 0.6
               Layout.fillWidth: true; elide: Text.ElideRight }
        Text { text: hd.title; color: theme.c.tx; font.pixelSize: Math.round(18 * theme.text); font.weight: Font.DemiBold
               Layout.fillWidth: true; wrapMode: Text.Wrap }
    }
    Help { visible: hd.helpBody !== ""; title: hd.helpTitle || hd.title; body: hd.helpBody; Layout.alignment: Qt.AlignTop }
}
