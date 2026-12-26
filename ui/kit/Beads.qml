import QtQuick
import QtQuick.Templates as T

// Akışın renkleri: ışığın geçtiği yolun üstüne dizilmiş halkalar. Küçük bir ışık, lambanın o an nerede olduğunu gösterir.
Item {
    id: root
    property var tones: []       // halkaların rengi
    property var line: []        // yolun tonları, renk başına dört
    property var names: []       // ekran okuyucu için
    property int picked: -1      // rengi değiştirilen halka
    property real place: -1      // ışığın yeri: 1.5, ikinci ile üçüncünün ortası; -1 akmıyor
    readonly property int count: tones.length
    signal tapped(int index)
    implicitWidth: 300
    implicitHeight: 34

    function spot(place) { return (place + 0.5) / Math.max(count, 1) * width }

    Canvas {
        id: path
        width: parent.width * 2
        height: 4
        y: parent.height / 2 - 1
        scale: 0.5
        transformOrigin: Item.TopLeft
        property var ink: root.line
        onInkChanged: requestPaint()
        onPaint: {
            const c = getContext("2d"), g = c.createLinearGradient(0, 0, width, 0)
            c.reset()
            if (ink.length < 2)
                return
            ink.forEach((tone, i) => g.addColorStop(i / (ink.length - 1), tone))
            c.fillStyle = g
            c.roundedRect(0, 0, width, 4, 2, 2)
            c.fill()
        }
    }

    // Işık: son renkten ilkine geçerken çizginin bir ucundan çıkar, öbür ucundan girer.
    Rectangle {
        property real at: root.spot((root.place + 0.5) % Math.max(root.count, 1) - 0.5)
        property real last: at
        Behavior on last { enabled: Math.abs(spark.at - spark.last) < root.width / 3; NumberAnimation { duration: 120 } }
        id: spark
        x: last - width / 2
        anchors.verticalCenter: parent.verticalCenter
        width: 7
        height: 7
        radius: 3.5
        color: Theme.text
        opacity: root.place >= 0 ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: Theme.slow } }
        Rectangle { anchors.centerIn: parent; width: 21; height: 21; radius: 10.5; color: Theme.light; opacity: 0.22 }
    }

    Repeater {
        model: root.count   // renk değişince halkalar yeniden yaratılmaz
        T.AbstractButton {
            id: bead
            required property int index
            readonly property real away: Math.abs((root.place - index + root.count * 1.5) % root.count - root.count / 2)
            x: root.spot(index) - width / 2
            width: 34
            height: root.height
            hoverEnabled: true
            onClicked: root.tapped(index)
            Accessible.role: Accessible.RadioButton
            Accessible.name: root.names[index] ?? ""
            Accessible.checked: root.picked === index
            HoverHandler { cursorShape: Qt.PointingHandCursor }
            Behavior on x { NumberAnimation { duration: Theme.slow; easing.type: Easing.OutCubic } }
            Ring {
                anchors.centerIn: parent
                tone: root.tones[bead.index] ?? Theme.light
                hot: bead.hovered || root.picked === bead.index || root.place >= 0 && bead.away < 0.12
                focused: bead.visualFocus
                Rectangle {   // seçilen halka dolunay olur
                    anchors.centerIn: parent
                    width: root.picked === bead.index ? 9 : 0
                    height: width
                    radius: width / 2
                    color: parent.tone
                    Behavior on width { NumberAnimation { duration: Theme.quick; easing.type: Easing.OutCubic } }
                }
            }
        }
    }
}
