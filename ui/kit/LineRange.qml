import QtQuick
import QtQuick.Templates as T

T.RangeSlider {
    id: root
    implicitWidth: 300
    implicitHeight: 30
    background: Item {
        Rectangle { y: parent.height / 2 - 1; width: parent.width; height: 2; radius: 1; color: Theme.line }
        Rectangle {
            x: root.first.handle.x + 14
            y: parent.height / 2 - 1
            width: Math.max(0, root.second.handle.x + 4 - x)
            height: 2
            color: Theme.light
        }
    }
    first.handle: Ring {
        x: root.first.visualPosition * (root.width - width)
        y: (root.height - height) / 2
        hot: root.first.hovered || root.first.pressed
        focused: root.visualFocus && activeFocus
    }
    second.handle: Ring {
        x: root.second.visualPosition * (root.width - width)
        y: (root.height - height) / 2
        hot: root.second.hovered || root.second.pressed
        focused: root.visualFocus && activeFocus
    }
}
