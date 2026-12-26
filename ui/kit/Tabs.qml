import QtQuick
import QtQuick.Templates as T

// Kutusuz seçim: seçilen yazının altına ışık çizgisi kayar.
Item {
    id: root
    property var options: []
    property var phases: []      // istenirse her sözün başına ay evresi
    property int current: -1
    property int size: 18
    property int gap: 26
    property int topPadding: 0
    signal picked(int index)

    readonly property Item target: rep.count > 0 && current >= 0 && current < rep.count ? rep.itemAt(current) : null
    implicitWidth: row.width
    implicitHeight: topPadding + row.height + 7

    Row {
        id: row
        y: root.topPadding
        spacing: root.gap
        Repeater {
            id: rep
            model: root.options.length   // yazılar değişince (dil) sekmeler yeniden yaratılmaz, çizgi yerinde kalır
            T.AbstractButton {
                id: tab
                required property int index
                readonly property bool chosen: root.current === index
                text: root.options[index] ?? ""
                implicitWidth: contentItem.implicitWidth
                implicitHeight: contentItem.implicitHeight
                hoverEnabled: true
                Accessible.role: Accessible.RadioButton
                Accessible.name: text
                Accessible.checked: chosen
                contentItem: Row {
                    spacing: 8
                    Phase {
                        visible: tab.index < root.phases.length
                        phase: visible ? root.phases[tab.index] : 0
                        color: word.color
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.verticalCenterOffset: 1
                    }
                    Label {
                        id: word
                        text: tab.text
                        font { family: Theme.display; pixelSize: root.size }
                        color: tab.chosen || tab.hovered || tab.visualFocus ? Theme.text : Theme.faint
                        Behavior on color { ColorAnimation { duration: Theme.quick } }
                    }
                }
                onClicked: root.picked(index)
            }
        }
    }
    Rectangle {
        y: root.height - 2
        x: root.target ? root.target.x : 0
        width: root.target ? root.target.width : 0
        height: 2
        radius: 1
        color: Theme.light
        opacity: root.target ? 1 : 0
        Behavior on x { NumberAnimation { duration: Theme.slow; easing.type: Easing.OutCubic } }
        Behavior on width { NumberAnimation { duration: Theme.slow; easing.type: Easing.OutCubic } }
        Behavior on opacity { NumberAnimation { duration: Theme.quick } }
    }
}
