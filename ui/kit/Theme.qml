pragma Singleton
import QtQuick

// Tasarım dili: üç sabit renk + tek ışık. Bütün kontroller bir çizgi ve bir halkadan oluşur.
QtObject {
    readonly property color ground: "#14151A"   // gece
    readonly property color line: "#33353F"     // sönük çizgi
    readonly property color text: "#EAE6DD"     // kemik
    readonly property color faint: Qt.alpha(text, 0.58)
    readonly property color moon: "#C4D0E6"     // ışık kapalıyken ay ışığı

    property color light: moon                  // o anki tek vurgu rengi
    property color target: moon                 // gitmekte olduğu renk; geçişi Halo'nun saati yürütür
    readonly property bool settled: Math.abs(light.r - target.r) + Math.abs(light.g - target.g) + Math.abs(light.b - target.b) < 0.004
    function step(dt) {
        const k = settled ? 1 : 1 - Math.exp(-dt / 0.18)
        light = Qt.rgba(light.r + (target.r - light.r) * k, light.g + (target.g - light.g) * k, light.b + (target.b - light.b) * k, 1)
    }

    // "Variable" yazılar Windows 11 ile gelir; Windows 10'da aynı ailenin eskisi kullanılır.
    readonly property var fonts: Qt.fontFamilies()
    function font(name, older) { return fonts.includes(name) ? name : older }
    readonly property string display: font("Segoe UI Variable Display", "Segoe UI")
    readonly property string displayLight: font("Segoe UI Variable Display Light", "Segoe UI Light")
    readonly property string body: font("Segoe UI Variable Text", "Segoe UI")
    readonly property int quick: 160
    readonly property int slow: 340
}
