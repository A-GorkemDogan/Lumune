import QtQuick
import QtQuick.Templates as T

// Küçük bir halka içinde işaret ya da iki harf, istenirse yanında söz.
T.AbstractButton {
    id: root
    property string glyph: "pause"   // pause, play, power, link, cut, keep, more, tick, search, next, expand, shrink
    property string letters          // doluysa işaretin yerine bu yazılır
    property string spoken: text     // yanında söz yoksa ekran okuyucunun söyleyeceği
    property bool soft: false        // sönük: üstüne gelinene kadar göze çarpmasın
    readonly property bool hot: hovered || visualFocus
    implicitWidth: contentItem.implicitWidth
    implicitHeight: 30
    hoverEnabled: true
    Accessible.name: spoken
    HoverHandler { cursorShape: Qt.PointingHandCursor }

    contentItem: Row {
        spacing: 10
        Item {
            width: 24
            height: 24
            anchors.verticalCenter: parent.verticalCenter
            Rectangle {
                anchors.centerIn: parent
                width: root.hovered || root.visualFocus ? 38 : 24
                height: width
                radius: width / 2
                color: Theme.light
                opacity: root.hovered || root.visualFocus ? 0.16 : 0
                Behavior on width { NumberAnimation { duration: Theme.quick; easing.type: Easing.OutCubic } }
                Behavior on opacity { NumberAnimation { duration: Theme.quick } }
            }
            Rectangle {
                anchors.fill: parent
                radius: 12
                color: Theme.ground
                border { width: root.soft && !root.hot ? 1.5 : 2; color: root.soft && !root.hot ? Qt.alpha(Theme.text, 0.32) : Theme.light }
            }
            Label {
                anchors.centerIn: parent
                visible: root.letters !== ""
                text: root.letters
                font { pixelSize: 10; weight: Font.DemiBold }
                opacity: root.soft && !root.hot ? 0.72 : 1
            }
            Canvas {
                id: sign
                visible: root.letters === ""
                opacity: root.soft && !root.hot ? 0.72 : 1
                // Üç kat büyük çizilip küçültülür: tam ekranda da keskin kalır. Ölçüler 24'lük halkaya göre.
                width: 72
                height: 72
                scale: 1 / 3
                transformOrigin: Item.TopLeft
                property string shown: root.glyph
                onShownChanged: requestPaint()
                onPaint: {
                    const c = getContext("2d"), pi = Math.PI
                    c.reset()
                    c.scale(3, 3)
                    c.strokeStyle = c.fillStyle = Theme.text
                    c.lineWidth = 1.6
                    c.lineCap = "round"
                    c.beginPath()
                    switch (shown) {
                    case "pause":
                        c.moveTo(10, 8.8); c.lineTo(10, 15.2); c.moveTo(14, 8.8); c.lineTo(14, 15.2)
                        break
                    case "play":
                        c.moveTo(9.6, 7.2); c.lineTo(17, 12); c.lineTo(9.6, 16.8); c.closePath(); c.fill()
                        return
                    case "power":
                        c.arc(12, 12.4, 4.6, -pi / 2 + 0.75, 1.5 * pi - 0.75)
                        c.moveTo(12, 6.6); c.lineTo(12, 11.4)
                        break
                    case "link":
                        c.moveTo(8, 12); c.lineTo(16, 12); c.moveTo(12, 8); c.lineTo(12, 16)
                        break
                    case "cut":
                        c.moveTo(8, 12); c.lineTo(16, 12)
                        break
                    case "keep":
                        c.lineJoin = "round"
                        c.moveTo(9.2, 8); c.lineTo(14.8, 8); c.lineTo(14.8, 16); c.lineTo(12, 13.6); c.lineTo(9.2, 16); c.closePath()
                        break
                    case "more":
                        for (const x of [8.4, 12, 15.6]) { c.moveTo(x, 12); c.lineTo(x + 0.01, 12) }
                        c.lineWidth = 2
                        break
                    case "tick":
                        c.moveTo(8.4, 12.4); c.lineTo(10.9, 14.9); c.lineTo(15.8, 9.6)
                        break
                    case "expand":
                        for (const [x, y] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) {
                            c.moveTo(12 + x * 4, 12 + y * 1.6); c.lineTo(12 + x * 4, 12 + y * 4); c.lineTo(12 + x * 1.6, 12 + y * 4)
                        }
                        break
                    case "shrink":
                        for (const [x, y] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) {
                            c.moveTo(12 + x * 1.7, 12 + y * 4.6); c.lineTo(12 + x * 1.7, 12 + y * 1.7); c.lineTo(12 + x * 4.6, 12 + y * 1.7)
                        }
                        break
                    case "next":
                        c.moveTo(8, 12); c.lineTo(16, 12); c.moveTo(12.8, 8.8); c.lineTo(16, 12); c.lineTo(12.8, 15.2)
                        break
                    case "search":
                        c.arc(11.2, 11.2, 3.6, 0, 2 * pi)
                        c.moveTo(14, 14); c.lineTo(16.6, 16.6)
                        break
                    }
                    c.stroke()
                }
            }
        }
        Label {
            anchors.verticalCenter: parent.verticalCenter
            visible: text !== ""
            text: root.text
            color: root.hovered || root.visualFocus ? Theme.text : Qt.alpha(Theme.text, 0.78)
            Behavior on color { ColorAnimation { duration: Theme.quick } }
        }
    }
}
