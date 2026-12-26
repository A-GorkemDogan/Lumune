import QtQuick
import QtQuick.Templates as T

T.Slider {
    id: root
    property color tone: Theme.light
    property Gradient stops: null   // verilirse çizginin kendisi seçenekleri gösterir
    implicitWidth: 300
    implicitHeight: 30
    background: Item {
        Rectangle { y: parent.height / 2 - 1; width: parent.width; height: 2; radius: 1; color: Theme.line; gradient: root.stops }
        Rectangle { visible: !root.stops; y: parent.height / 2 - 1; width: root.handle.x + 4; height: 2; radius: 1; color: root.tone }
    }
    handle: Ring {
        tone: root.tone
        x: root.visualPosition * (root.width - width)
        y: (root.height - height) / 2
        hot: root.hovered || root.pressed
        focused: root.visualFocus
    }
}
