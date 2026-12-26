import QtQuick
import QtQuick.Templates as T

T.Switch {
    id: root
    implicitWidth: 300
    implicitHeight: 30
    contentItem: Label {
        text: root.text
        verticalAlignment: Text.AlignVCenter
        rightPadding: 56
        elide: Text.ElideRight
    }
    indicator: Item {
        x: root.width - width
        y: (root.height - height) / 2
        width: 42
        height: 18
        Rectangle {
            y: 8; width: parent.width; height: 2; radius: 1
            color: root.checked ? Theme.light : Theme.line
            Behavior on color { ColorAnimation { duration: Theme.quick } }
        }
        Ring {
            x: root.visualPosition * (parent.width - width)
            lit: root.checked
            hot: root.hovered || root.pressed
            focused: root.visualFocus
            Behavior on x { NumberAnimation { duration: Theme.slow; easing.type: Easing.OutCubic } }
        }
    }
}
