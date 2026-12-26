import QtQuick

// Sağdaki ayar sayfası: seçilince süzülerek gelir, ötekine geçince kaybolur.
Column {
    id: root
    property bool shown: true
    property real slide: shown ? 0 : 16
    width: 300
    spacing: 30
    opacity: shown ? 1 : 0
    visible: opacity > 0
    enabled: shown
    transform: Translate { x: root.slide }
    Behavior on opacity { NumberAnimation { duration: Theme.slow; easing.type: Easing.OutCubic } }
    Behavior on slide { NumberAnimation { duration: Theme.slow; easing.type: Easing.OutCubic } }
}
