import QtQuick
import QtQuick.Templates as T

// Halkanın içindeki söz: durumu söyler, tıklanınca eylemi yapar.
T.AbstractButton {
    id: root
    property string word
    property string hint
    property color hintColor: Theme.faint
    property real zoom: 1
    property bool quiet: false   // yalnız ışık kalsın
    hoverEnabled: true
    Accessible.name: word
    containmentMask: QtObject {
        function contains(p: point): bool {
            return Math.hypot(p.x - root.width / 2, p.y - root.height / 2) <= root.width / 2
        }
    }
    HoverHandler { cursorShape: root.quiet ? Qt.BlankCursor : Qt.PointingHandCursor }

    onWordChanged: swap.restart()
    property string shownWord: word
    SequentialAnimation {
        id: swap
        NumberAnimation { target: big; property: "opacity"; to: 0; duration: 90 }
        ScriptAction { script: root.shownWord = root.word }
        NumberAnimation { target: big; property: "opacity"; to: 1; duration: 200 }
    }
    Component.onCompleted: shownWord = word

    contentItem: Item {
        Label {
            id: big
            anchors.centerIn: parent
            anchors.verticalCenterOffset: root.hint ? -12 * root.zoom : 0
            text: root.shownWord
            font { family: Theme.displayLight; pixelSize: 42 * root.zoom }
            font.underline: root.visualFocus
        }
        Label {
            anchors { horizontalCenter: parent.horizontalCenter; top: big.bottom; topMargin: 4 * root.zoom }
            text: root.hint
            font.pixelSize: 14 * Math.min(root.zoom, 2)
            color: root.hintColor
        }
    }
}
