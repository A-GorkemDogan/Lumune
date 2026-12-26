import QtQuick

// Bütün kontrollerin tutamacı: küçük bir hâle.
Item {
    id: root
    property bool lit: true
    property color tone: Theme.light
    property bool hot: false      // üzerine gelindi ya da tutuldu
    property bool focused: false
    implicitWidth: 18
    implicitHeight: 18

    Rectangle {
        anchors.centerIn: parent
        width: root.hot || root.focused ? 34 : 18
        height: width
        radius: width / 2
        color: root.tone
        opacity: root.hot || root.focused ? 0.16 : 0
        Behavior on width { NumberAnimation { duration: Theme.quick; easing.type: Easing.OutCubic } }
        Behavior on opacity { NumberAnimation { duration: Theme.quick } }
    }
    Rectangle {
        anchors.fill: parent
        radius: width / 2
        color: Theme.ground
        border.width: 2.5
        border.color: root.lit ? root.tone : Theme.faint
    }
}
