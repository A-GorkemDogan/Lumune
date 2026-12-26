import QtQuick

// Renk çizgisinin tonları.
Gradient {
    orientation: Gradient.Horizontal
    GradientStop { position: 0; color: Qt.hsla(0, 0.6, 0.74, 1) }
    GradientStop { position: 1 / 6; color: Qt.hsla(1 / 6, 0.6, 0.74, 1) }
    GradientStop { position: 2 / 6; color: Qt.hsla(2 / 6, 0.6, 0.74, 1) }
    GradientStop { position: 3 / 6; color: Qt.hsla(3 / 6, 0.6, 0.74, 1) }
    GradientStop { position: 4 / 6; color: Qt.hsla(4 / 6, 0.6, 0.74, 1) }
    GradientStop { position: 5 / 6; color: Qt.hsla(5 / 6, 0.6, 0.74, 1) }
    GradientStop { position: 1; color: Qt.hsla(0, 0.6, 0.74, 1) }
}
