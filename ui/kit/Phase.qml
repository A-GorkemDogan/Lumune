import QtQuick

// Küçük ay evresi: 0 yeni ay, 0.5 yarım ay, 1 dolunay.
Item {
    id: root
    property real phase: 0.5
    property color color: Theme.text
    implicitWidth: 13
    implicitHeight: 13

    Canvas {
        id: moon
        // Üç kat büyük çizilip küçültülür: tam ekranda da keskin kalır.
        width: root.width * 3
        height: root.height * 3
        scale: 1 / 3
        transformOrigin: Item.TopLeft
        property color ink: root.color
        onInkChanged: requestPaint()
        onPaint: {
            const c = getContext("2d"), m = width / 2, r = m - 3
            c.reset()
            c.translate(m, m)
            c.rotate(-0.42)
            c.strokeStyle = c.fillStyle = ink
            c.lineWidth = 3
            c.beginPath()
            c.arc(0, 0, r, 0, 2 * Math.PI)
            c.stroke()
            const n = 24, edge = Math.cos(Math.PI * root.phase)
            const at = i => -Math.PI / 2 + Math.PI * i / n
            c.beginPath()
            for (let i = 0; i <= n; i++)
                c.lineTo(r * Math.cos(at(i)), r * Math.sin(at(i)))
            for (let i = n; i >= 0; i--)
                c.lineTo(r * edge * Math.cos(at(i)), r * Math.sin(at(i)))
            c.closePath()
            c.fill()
        }
    }
}
