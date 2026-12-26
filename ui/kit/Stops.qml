import QtQuick
import QtQuick.Templates as T

// Çizgi üstünde numaralı duraklar: kaç ekran bağlıysa o kadar. Halka seçilen durağa kayar.
Item {
    id: root
    property var names: []
    property int current: 0
    property int over: -1     // üstüne gelinen durak
    signal picked(int index)

    readonly property int size: 28
    readonly property real gap: names.length > 1 ? Math.min((width - size) / (names.length - 1), 78) : 0
    implicitWidth: 300
    implicitHeight: size + 8

    Repeater {   // çizgi numaraların arasında durur, altından geçmez
        model: Math.max(root.names.length - 1, 0)
        Rectangle {
            required property int index
            x: index * root.gap + root.size
            anchors.verticalCenter: parent.verticalCenter
            width: Math.max(root.gap - root.size, 0)
            height: 2
            color: Theme.line
        }
    }
    Repeater {
        model: root.names.length
        T.AbstractButton {
            id: stop
            required property int index
            readonly property bool chosen: root.current === index
            readonly property bool hot: hovered || visualFocus
            x: index * root.gap
            anchors.verticalCenter: parent.verticalCenter
            width: root.size
            height: root.size
            hoverEnabled: true
            onHotChanged: root.over = hot ? index : root.over === index ? -1 : root.over
            onClicked: root.picked(index)
            Accessible.role: Accessible.RadioButton
            Accessible.name: root.names[index] ?? ""
            Accessible.checked: chosen
            HoverHandler { cursorShape: Qt.PointingHandCursor }
            Rectangle {
                anchors.centerIn: parent
                width: stop.hot ? 40 : root.size
                height: width
                radius: width / 2
                color: Theme.light
                opacity: stop.hot ? 0.16 : 0
                Behavior on width { NumberAnimation { duration: Theme.quick; easing.type: Easing.OutCubic } }
                Behavior on opacity { NumberAnimation { duration: Theme.quick } }
            }
            Label {
                anchors.centerIn: parent
                text: stop.index + 1
                font { family: Theme.display; pixelSize: 14 }
                color: stop.chosen || stop.hot ? Theme.text : Theme.faint
                Behavior on color { ColorAnimation { duration: Theme.quick } }
            }
        }
    }
    Rectangle {
        x: Math.max(root.current, 0) * root.gap
        anchors.verticalCenter: parent.verticalCenter
        width: root.size
        height: root.size
        radius: width / 2
        color: "transparent"
        border { width: 2.5; color: Theme.light }
        Behavior on x { NumberAnimation { duration: Theme.slow; easing.type: Easing.OutCubic } }
    }
}
