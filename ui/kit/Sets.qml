import QtQuick
import QtQuick.Templates as T

// Akış takımları: her biri kendi renklerini taşıyan küçük bir ay. Yalnızca seçilenin (ya da üstüne gelinenin) adı yazar.
// Adın yanındaki halka dizili akışı saklar; kullanıcının kendi takımı seçiliyken adını değiştirir ya da siler.
Item {
    id: root
    property var names: []         // önce hazır olanlar, ardından kullanıcınınkiler
    property var tones: []         // her takımın renkleri
    property int ready: 4          // kaçı hazır
    property int most: 16
    property int current: -1       // seçili takım; -1 hiçbiri
    property string suggested      // ad yazılırken hazır gelen: üstünde oynanan takımın adı
    property bool naming: false
    property int over: -1          // üstüne gelinen
    readonly property bool own: current >= ready
    signal picked(int index)
    signal saved(string name)
    signal dropped()
    implicitWidth: 300
    implicitHeight: 64

    onCurrentChanged: { naming = false; Qt.callLater(show) }
    onNamesChanged: Qt.callLater(show)
    onEnabledChanged: naming = false
    onNamingChanged: if (naming) {
        field.text = own ? names[current] : suggested
        field.selectAll()
        field.forceActiveFocus()
    }
    function done() {
        if (field.text.trim() !== "")
            saved(field.text)
        naming = false
    }
    function show() {   // seçilen ay görünür kalsın
        if (current >= 0)
            strip.contentX = Math.max(0, Math.min(Math.max((current + 1) * 30 - strip.width, Math.min(strip.contentX, current * 30)), strip.contentWidth - strip.width))
    }

    Item {   // ad
        width: parent.width
        height: 26
        opacity: root.naming ? 0 : 1
        visible: opacity > 0
        enabled: !root.naming
        Behavior on opacity { NumberAnimation { duration: Theme.quick } }
        Label {
            anchors { left: parent.left; right: hint.left; rightMargin: 12; verticalCenter: parent.verticalCenter }
            elide: Text.ElideRight
            text: root.over >= 0 ? root.names[root.over] ?? "" : root.current >= 0 ? root.names[root.current] ?? "" : qsTr("Yeni akış")
            font { family: Theme.display; pixelSize: 16 }
            color: root.current >= 0 && (root.over < 0 || root.over === root.current) ? Theme.text : Theme.faint
            Behavior on color { ColorAnimation { duration: Theme.quick } }
        }
        Label {   // saklanmamış bir akış diziliyse halkanın ne işe yaradığı yanında yazar
            id: hint
            anchors { right: keep.left; rightMargin: 10; verticalCenter: parent.verticalCenter }
            text: root.current < 0 && root.over < 0 && keep.enabled ? qsTr("Sakla") : ""
            color: keep.hovered || tap.hovered ? Theme.text : Qt.alpha(Theme.text, 0.78)
            HoverHandler { id: tap; cursorShape: Qt.PointingHandCursor }
            TapHandler { onTapped: root.naming = true }
        }
        RingButton {
            id: keep
            x: parent.width - 24
            y: -2
            glyph: root.own ? "more" : "keep"
            spoken: root.own ? qsTr("Adını değiştir ya da sil") : qsTr("Sakla")
            soft: root.current >= 0
            enabled: root.own || root.suggested !== "" || root.names.length < root.most
            opacity: enabled ? 1 : 0.35
            onClicked: root.naming = true
        }
    }

    Item {   // adın yazıldığı yer
        width: parent.width
        height: 26
        opacity: root.naming ? 1 : 0
        visible: opacity > 0
        enabled: root.naming
        Behavior on opacity { NumberAnimation { duration: Theme.quick } }
        T.TextField {
            id: field
            width: parent.width - (root.own ? 76 : 38)
            height: parent.height
            verticalAlignment: Text.AlignVCenter
            maximumLength: 24
            selectByMouse: true
            color: Theme.text
            selectionColor: Qt.alpha(Theme.light, 0.35)
            selectedTextColor: Theme.text
            font { family: Theme.display; pixelSize: 16 }
            Accessible.name: ask.text
            onAccepted: root.done()
            Keys.onShortcutOverride: event => event.accepted = event.key === Qt.Key_Escape
            Keys.onEscapePressed: root.naming = false
            HoverHandler { cursorShape: Qt.IBeamCursor }
            Label {
                id: ask
                anchors.verticalCenter: parent.verticalCenter
                visible: field.text === ""
                text: qsTr("Bir ad ver")
                font: field.font
                color: Theme.faint
            }
            background: Item {
                Rectangle { width: parent.width; height: 2; radius: 1; y: parent.height; color: Theme.light }
            }
        }
        RingButton {
            x: parent.width - (root.own ? 62 : 24)
            y: -2
            glyph: "tick"
            spoken: qsTr("Tamam")
            enabled: field.text.trim() !== ""
            opacity: enabled ? 1 : 0.35
            onClicked: root.done()
        }
        RingButton {
            x: parent.width - 24
            y: -2
            visible: root.own
            glyph: "cut"
            spoken: qsTr("Bu akışı sil")
            soft: true
            onClicked: { root.naming = false; root.dropped() }
        }
    }

    Flickable {   // aylar sığmazsa yana kayar
        id: strip
        x: -7
        y: 34
        width: parent.width + 14
        height: 30
        contentWidth: root.names.length * 30
        clip: true
        interactive: contentWidth > width
        boundsBehavior: Flickable.StopAtBounds
        Behavior on contentX { enabled: !strip.moving; NumberAnimation { duration: Theme.slow; easing.type: Easing.OutCubic } }
        WheelHandler {
            acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
            onWheel: event => strip.contentX = Math.max(0, Math.min(strip.contentX - (event.angleDelta.x || event.angleDelta.y) / 2, strip.contentWidth - strip.width))
        }
        Repeater {
            model: root.most   // takım gelip gidince ötekiler yeniden yaratılmaz
            T.AbstractButton {
                id: moon
                required property int index
                readonly property bool chosen: root.current === index
                x: index * 30
                width: 30
                height: 30
                visible: index < root.names.length
                hoverEnabled: true
                onHoveredChanged: if (hovered) root.over = index; else if (root.over === index) root.over = -1
                onClicked: root.picked(index)
                Accessible.role: Accessible.RadioButton
                Accessible.name: root.names[index] ?? ""
                Accessible.checked: chosen
                HoverHandler { cursorShape: Qt.PointingHandCursor }
                Rectangle {   // seçilenin çevresinde halka belirir
                    anchors.centerIn: parent
                    width: moon.chosen ? 26 : moon.hovered || moon.visualFocus ? 24 : 14
                    height: width
                    radius: width / 2
                    color: "transparent"
                    border { width: moon.chosen ? 2 : 1.5; color: moon.chosen || moon.visualFocus ? Theme.light : Theme.faint }
                    opacity: moon.chosen || moon.hovered || moon.visualFocus ? 1 : 0
                    Behavior on width { NumberAnimation { duration: Theme.slow; easing.type: Easing.OutCubic } }
                    Behavior on opacity { NumberAnimation { duration: Theme.quick } }
                }
                Canvas {   // üç kat büyük çizilip küçültülür: tam ekranda da keskin kalır
                    x: 7
                    y: 7
                    width: 48
                    height: 48
                    scale: 1 / 3
                    transformOrigin: Item.TopLeft
                    property var ink: root.tones[moon.index] ?? []
                    onInkChanged: requestPaint()
                    onPaint: {
                        const c = getContext("2d"), n = ink.length, g = c.createLinearGradient(6, 6, 42, 42)
                        c.reset()
                        if (n === 0)
                            return
                        ink.forEach((tone, i) => { g.addColorStop((i + 0.3) / n, tone); g.addColorStop((i + 0.7) / n, tone) })
                        c.fillStyle = g
                        c.ellipse(1, 1, 46, 46)
                        c.fill()
                    }
                }
            }
        }
    }
}
