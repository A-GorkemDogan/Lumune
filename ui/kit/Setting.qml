import QtQuick

// Ad solda, değer sağda, altında kontrol.
Column {
    id: root
    property string name
    property string value
    width: parent ? parent.width : 300
    spacing: 2
    Item {
        width: parent.width
        height: 20
        Label { id: title; text: root.name; color: Theme.faint }
        Label {
            text: root.value
            anchors { left: title.right; right: parent.right; leftMargin: 16 }
            horizontalAlignment: Text.AlignRight
            elide: Text.ElideRight
        }
    }
}
