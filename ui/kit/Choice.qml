import QtQuick
import QtQuick.Templates as T

// Listede bir satır: halka, ad ve sağda ikincil söz.
T.AbstractButton {
    id: root
    property bool chosen: false
    property string note
    width: parent ? parent.width : 300
    implicitHeight: 34
    hoverEnabled: true
    opacity: enabled ? 1 : 0.55
    Accessible.role: Accessible.RadioButton
    Accessible.name: text + ", " + note
    Accessible.checked: chosen
    HoverHandler { cursorShape: Qt.PointingHandCursor }
    contentItem: Item {
        Ring {
            id: mark
            x: 3   // düğmelerin halkasıyla aynı eksende
            anchors.verticalCenter: parent.verticalCenter
            lit: root.chosen
            hot: root.hovered && root.enabled
            focused: root.visualFocus
        }
        Label {
            anchors { left: mark.right; leftMargin: 13; right: side.left; rightMargin: 10; verticalCenter: parent.verticalCenter }
            text: root.text
            elide: Text.ElideRight
            color: root.chosen || root.hovered ? Theme.text : Theme.faint
        }
        Label {
            id: side
            anchors { right: parent.right; verticalCenter: parent.verticalCenter }
            text: root.note
            color: Theme.faint
        }
    }
}
