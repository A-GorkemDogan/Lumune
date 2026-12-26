import QtQuick
import QtQuick.Window

// Bütün pencereyi kaplar: zemin de ışık da burada çizilir.
ShaderEffect {
    id: root
    property real energy: 0
    property real level: 0.5
    property real reveal: 1
    property real radius: 150
    property point center: Qt.point(width / 2, height / 2)
    property color ground: Theme.ground
    property color tint: Theme.light
    property int frame: 33        // iki çizim arası, ms: ekran hızında çizmek oyunun ekran kartını yer
    property bool lively: true    // kapalıyken de kıpırdasın
    property bool motion: true    // Windows'ta animasyonlar kapalıysa halka durur
    property real target: 0.5     // ulaşılacak level
    property real flow: 1         // dalgaların hızı; renk sabitken neredeyse durur
    property real time: 0
    property real phase: 0        // ay evresi: 0 yeni ay, 1 dolunay, 2 yine yeni ay; phaseTarget'a yavaşça yürür
    property real phaseTarget: 0.2
    property real moon: 0.15
    property real bare: 0
    // Ay gökyüzündeki gibi ileri yürür: dolar, sonra küçülür. Yalnızca az geride kalan hedefe geri döner.
    readonly property real phaseLeft: {
        const ahead = ((phaseTarget - phase) % 2 + 2) % 2
        return ahead > 1.5 ? ahead - 2 : ahead
    }
    readonly property size res: Qt.size(width, height)

    // Ayın tozu pahalı bir çizimdir ama hiç değişmez: yalnızca boyu değişince yeniden çizilir.
    property real dustRadius: 150   // ayın duracağı yarıçap; büyüyüp küçülürken aynı çizim ölçeklenir
    property variant dust: ShaderEffectSource {
        sourceItem: ShaderEffect {
            visible: false
            property real radius: 0
            width: 2.04 * radius
            height: width
            fragmentShader: Qt.resolvedUrl("dust.frag.qsb")
        }
        live: false
        smooth: true
        mipmap: true    // iki kat büyük çizilip küçültülür: taneler ince kalır
        visible: false
    }
    function grind() {
        const sharp = Screen.devicePixelRatio, size = Math.min(Math.ceil(2.04 * dustRadius * sharp * 2), 2048)
        dust.sourceItem.radius = dustRadius * sharp
        dust.textureSize = Qt.size(size, size)
        dust.scheduleUpdate()
    }
    onDustRadiusChanged: settle.restart()   // pencere sürüklenirken her adımda çizme
    Component.onCompleted: grind()
    Timer { id: settle; interval: 120; onTriggered: root.grind() }
    Connections {   // pencere gizlenip açılınca ya da ekran kartı sıfırlanınca saklanan çizim silinmiş olabilir
        target: root.Window.window
        function onSceneGraphInitialized() { root.grind() }
        function onVisibleChanged() { root.grind() }
        function onScreenChanged() { settle.restart() }
    }

    fragmentShader: Qt.resolvedUrl("halo.frag.qsb")

    // Sürekli değişen her şey (renk, parlaklık, dalga) bu tek saatle ilerler.
    Timer {
        interval: root.frame
        repeat: true
        running: root.visible && (root.lively || root.energy > 0 || !Theme.settled
                                  || Math.abs(root.phaseLeft) > 0.005)
        onTriggered: {
            const dt = interval / 1000
            Theme.step(dt)
            root.level += (root.target - root.level) * (1 - Math.exp(-dt / 0.12))
            root.phase = (root.phase + root.phaseLeft * (1 - Math.exp(-dt / 0.9)) + 2) % 2
            if (root.motion)
                root.time = (root.time + dt * root.flow * (1 + root.energy * 0.8)) % 125.6637 // dalgaların ortak dönemi: atlama olmaz
        }
    }
}
