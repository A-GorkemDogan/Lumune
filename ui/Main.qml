import QtQuick
import QtQuick.Window
import kit

Window {
    id: win
    required property QtObject lumune

    readonly property string mode: lumune.state
    readonly property bool busy: mode === "searching" || mode === "connecting" || mode === "stopping"
    readonly property bool on: mode === "on"
    readonly property bool lit: on && !lumune.dark   // lamba gerçekten yanıyor
    readonly property bool lampSeen: on || lumune.lampKnown      // lambanın durumu biliniyor
    readonly property bool lampLit: on ? lit : lumune.lampKnown && lumune.lampOn
    property int page: lumune.manual ? 1 : 0          // 0 ekran, 1 kendi rengim, 2 ampul

    function percent(n) { return qsTr("%%1").arg(n) }
    function hueName(hue, sat) {
        return sat < 0.08 ? qsTr("Beyaz")
             : [qsTr("Kırmızı"), qsTr("Turuncu"), qsTr("Sarı"), qsTr("Yeşil"), qsTr("Yeşil"), qsTr("Yeşil"), qsTr("Turkuaz"), qsTr("Mavi"), qsTr("Mavi"), qsTr("Mor"), qsTr("Pembe"), qsTr("Pembe")][Math.floor(hue * 12 + 0.5) % 12]
    }
    function satName(sat) { return sat < 0.08 ? qsTr("Beyaz") : sat < 0.4 ? qsTr("Pastel") : sat < 0.8 ? qsTr("Canlı") : qsTr("En canlı") }

    // Kaynak saatin yanındaki menüden değişirse sayfa da ona uyar.
    Connections {
        target: win.lumune
        function onSourceChanged() { if (win.page < 2) win.page = win.lumune.manual ? 1 : 0 }
    }

    width: 960
    height: 600
    minimumWidth: 960
    minimumHeight: 600

    // Yerleşim 960x600 için çizildi. Çok büyük ekranda halka ve kontroller biraz daha az büyür,
    // artan yer sola, araya ve sağa aynı oranda dağılır.
    readonly property real fit: Math.min(width / 960, height / 600)
    readonly property real dialZoom: Math.min(fit, 1.6 + (fit - 1.6) * 0.75)
    readonly property real zoom: Math.min(fit, 1.6 + (fit - 1.6) * 0.5)
    readonly property real spare: width - 316 * dialZoom - 300 * zoom
    readonly property real dialX: spare * 0.413 + 158 * dialZoom
    readonly property real panelRight: width - spare * 0.163

    readonly property bool full: visibility === Window.FullScreen
    property int before: Window.Windowed
    function toggleFull() {
        if (full) {
            visibility = before
        } else {
            before = visibility
            visibility = Window.FullScreen
        }
    }
    Shortcut { sequence: "F11"; onActivated: win.toggleFull() }
    Shortcut { sequence: "Escape"; enabled: win.full || tongue.open; onActivated: tongue.open ? tongue.open = false : win.toggleFull() }

    // Tam ekranda fare durunca yazılar silinir, halka ortaya süzülür; fare oynayınca geri gelir.
    property bool awake: true
    readonly property bool quiet: full && lit && !awake && !dragging
    property real calm: 0
    NumberAnimation {
        id: glide
        target: win; property: "calm"; easing.type: Easing.InOutCubic
        onFinished: win.landing = win.hello
    }
    onQuietChanged: slide(quiet ? 1800 : 450)
    function slide(time) {
        glide.stop()
        glide.to = quiet || hello ? 1 : 0
        glide.duration = lumune.motion ? time : 0
        glide.start()
    }

    // İlk açılış: ay ortada durur, karşılar ve ampule bağlanır. Bitince yerine süzülür, kontroller belirir.
    readonly property string step: lumune.step
    readonly property bool hello: step !== ""
    property string lastStep: "hello"    // söz, silinirken değişmesin
    onStepChanged: { if (step) lastStep = step; late.passed = false }
    property real rise: step === "choose" || step === "fail" ? 1 : 0    // altına söz ya da liste sığsın diye ay biraz yükselir
    Behavior on rise { NumberAnimation { duration: win.lumune.motion ? 900 : 0; easing.type: Easing.InOutCubic } }
    readonly property real helloZoom: fit * (1 - 0.2 * rise)
    property bool landing: false    // karşılamadan yerine inene kadar
    readonly property real clear: landing ? Math.max(0, 1 - 2 * calm) : 1 - calm    // kontroller ay yerine yaklaşınca belirsin
    onHelloChanged: if (!hello) slide(1500)
    Component.onCompleted: if (hello) { landing = true; calm = 1 }
    function wake() { awake = true; rest.restart() }
    onFullChanged: wake()
    onLitChanged: wake()
    Timer { id: rest; interval: 4000; onTriggered: win.awake = false }
    HoverHandler {
        cursorShape: win.quiet ? Qt.BlankCursor : Qt.ArrowCursor
        property point last
        onPointChanged: {
            const p = point.position
            if (Math.abs(p.x - last.x) + Math.abs(p.y - last.y) > 3) { last = p; win.wake() }
        }
    }
    title: "Lumune"
    color: Theme.ground
    onClosing: close => { close.accepted = false; lumune.closeWindow() }

    Binding { target: Theme; property: "target"; value: win.lumune.light }

    // Açılış: halka çizilir, ardından kontroller belirir.
    property real intro: lumune.motion ? 0 : 1
    NumberAnimation on intro {
        running: win.lumune.motion && win.visible && win.intro < 1
        to: 1; duration: 1500; easing.type: Easing.InOutCubic
    }

    Halo {
        id: halo
        anchors.fill: parent
        center: Qt.point(win.dialX + (win.width / 2 - win.dialX) * win.calm, win.height * (0.4867 + (0.0133 - 0.135 * win.rise) * win.calm))
        radius: 158 * press * (win.dialZoom + (win.helloZoom * 1.12 - win.dialZoom) * win.calm)
        dustRadius: 158 * (win.full || win.hello ? win.fit * 1.12 : win.dialZoom)
        property real press: dial.pressed || greeting.pressed ? 0.96 : dial.hovered && !win.quiet || greeting.hovered ? 1.02 : 1
        frame: win.full ? 33 : win.active ? 20 : 50
        reveal: win.intro
        energy: win.step === "fail" ? 0 : win.lit ? 1 : win.busy || win.hello ? 0.45 : 0
        target: win.lumune.level / 100
        // Lambanın işareti halkanın kendisidir: lamba sönükse halka da söner, ay yeni aya döner.
        // Lumune dururken hilal; ışık açıkken bu gece gökyüzünde ay hangi evredeyse o.
        // İlk açılışta ay ampule yaklaştıkça dolar.
        phaseTarget: win.hello ? ({ hello: 1, choose: 0.5, connect: 0.5, done: 1 })[win.step] ?? 0.24 : win.lit ? win.lumune.moonPhase : win.busy ? 0.5 : asleep ? 0 : 0.24
        readonly property bool asleep: win.lampSeen && !win.lampLit && !win.busy && !win.hello
        property real wake: asleep ? 0.26 : 1
        Behavior on wake { NumberAnimation { duration: 1100; easing.type: Easing.InOutCubic } }
        tint: Qt.rgba(Theme.light.r * wake, Theme.light.g * wake, Theme.light.b * wake, 1)
        moon: 0.26 + 0.05 * energy + 0.05 * win.calm
        bare: win.landing ? 0 : win.calm
        lively: win.active
        flow: win.lumune.held ? 0.12 : 1
        Behavior on flow { NumberAnimation { duration: 900; easing.type: Easing.InOutCubic } }
        motion: win.lumune.motion
        Behavior on energy { NumberAnimation { duration: 1100; easing.type: Easing.InOutCubic } }
        Behavior on press { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
    }

    // Halkanın kendisi aç/kapat düğmesidir.
    HaloButton {
        id: dial
        x: halo.center.x - width / 2
        y: halo.center.y - height / 2
        width: 290 * win.dialZoom
        height: width
        zoom: win.dialZoom
        quiet: win.quiet
        enabled: win.mode !== "stopping" && !win.hello
        opacity: win.intro * win.clear
        word: ({ off: qsTr("Başlat"), error: qsTr("Yeniden dene"), searching: qsTr("Aranıyor"), connecting: qsTr("Bağlanıyor"),
                 on: win.lumune.dark ? (hovered || visualFocus ? qsTr("Aç") : qsTr("Kapalı")) : hovered || visualFocus ? qsTr("Durdur") : qsTr("Açık"), lost: qsTr("Bekliyor"), stopping: qsTr("Kapanıyor") })[win.mode]
        hint: ({ off: win.lumune.manual ? qsTr("Seçtiğin rengi odana taşı") : qsTr("Ekranın ışığını odana taşı"), error: "", searching: qsTr("Ampul ev ağında aranıyor"),
                 connecting: qsTr("Ampul hazırlanıyor"), on: win.lumune.dark ? qsTr("Tıklayınca yanar") : win.lumune.manual ? (win.lumune.kind === 2 ? qsTr("Renklerin akıyor") : qsTr("Senin rengin")) : win.lumune.held ? qsTr("Renk sabit") : qsTr("Işık ekranı izliyor"), lost: qsTr("Ampule ulaşılamıyor"),
                 stopping: qsTr("Ampul eski ışığına dönüyor") })[win.mode]
        hintColor: win.lit ? Qt.alpha(Theme.text, 0.75) : Theme.faint  // dolunayın üstünde de okunsun
        onClicked: win.lumune.press()
    }

    // Karşılama: önce söz, sonra altındaki tek satır belirir.
    property real greet: lumune.motion ? 0 : 1
    NumberAnimation on greet {
        running: win.lumune.motion && win.hello && win.visible && win.greet < 1
        to: 1; duration: 3600
    }
    property real parting: hello ? 1 : 0
    Behavior on parting { NumberAnimation { duration: win.lumune.motion ? 420 : 0; easing.type: Easing.OutCubic } }
    HaloButton {
        id: greeting
        x: halo.center.x - width / 2
        y: halo.center.y - height / 2
        width: 316 * win.helloZoom
        height: width
        zoom: win.helloZoom
        visible: opacity > 0
        enabled: ["hello", "fail", "done"].includes(win.step) && win.mode !== "stopping"
        focus: win.hello
        opacity: win.parting * Math.min(1, Math.max(0, (win.greet - 0.22) / 0.26))
        word: ({ hello: qsTr("Hoş geldin"), search: qsTr("Aranıyor"), choose: qsTr("Hangisi?"), connect: qsTr("Bağlanıyor"),
                 done: qsTr("Bağlandı"), fail: qsTr("Yeniden dene") })[win.lastStep] ?? ""
        hint: ({ hello: qsTr("Başlamak için tıkla"), search: qsTr("Ampul ev ağında aranıyor"), choose: qsTr("Kullanacağın ampulü seç"),
                 connect: qsTr("Ampul hazırlanıyor"), done: win.lumune.manual ? qsTr("Senin rengin") : qsTr("Işık ekranı izliyor") })[win.lastStep] ?? ""
        hintColor: Qt.alpha(Theme.text, 0.75)
        onClicked: win.lumune.stepOn()
        Keys.onReturnPressed: click()
        Keys.onEnterPressed: click()
    }
    // Ayın altı: o adımda söylenecek bir şey varsa o, seçilecek ampuller ve vazgeçme.
    Column {
        id: under
        x: (win.width - width * win.zoom) / 2
        y: halo.center.y + 177 * win.helloZoom + (42 - 8 * win.rise) * win.zoom
        width: 440
        scale: win.zoom
        transformOrigin: Item.TopLeft
        spacing: win.step === "choose" ? 16 : 22
        visible: win.hello || aside.opacity > 0
        Label {
            id: aside
            readonly property string wish: win.step === "hello" ? qsTr("Yeelight uygulamasında LAN Kontrolü açıksa hazırsın.")
                                         : win.step === "fail" ? qsTr(win.lumune.stepNote)
                                         : win.step === "connect" && late.passed ? qsTr("Windows izin sorarsa onayla") : ""
            onWishChanged: if (wish) text = wish
            Component.onCompleted: text = wish
            property real shown: wish ? 1 : 0
            Behavior on shown { NumberAnimation { duration: win.lumune.motion ? 420 : 0; easing.type: Easing.OutCubic } }
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.WordWrap
            color: win.lastStep === "fail" ? Theme.text : Theme.faint
            visible: win.lastStep !== "choose"
            opacity: shown * Math.min(1, Math.max(0, (win.greet - 0.62) / 0.26))
        }
        Timer {   // bağlanmak uzarsa söyle; çoğu zaman bir saniye sürer
            id: late
            property bool passed: false
            interval: 3000
            running: win.step === "connect"
            onTriggered: passed = true
        }
        ListView {
            id: found
            width: 300
            height: Math.min(contentHeight, 34 * 4.5)   // yarım satır, listenin kaydığını belli eder
            anchors.horizontalCenter: parent.horizontalCenter
            visible: win.step === "choose"
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            model: visible ? win.lumune.lamps : []
            opacity: win.rise
            delegate: Choice {
                required property int index
                required property var modelData
                width: found.width
                text: qsTr(modelData.title)
                note: modelData.color ? modelData.ip : qsTr("renk değiştiremiyor")
                enabled: modelData.color
                onClicked: win.lumune.chooseLamp(index)
            }
        }
        RingButton {
            anchors.horizontalCenter: parent.horizontalCenter
            visible: win.step === "choose" || win.step === "fail"
            opacity: win.rise
            soft: true
            glyph: "next"
            text: qsTr("Şimdi değil")
            onClicked: win.lumune.finishSteps()
        }
    }

    Wordmark {
        id: wordmark
        x: 40 * win.zoom
        y: 36 * win.zoom
        zoom: win.zoom
        opacity: win.intro * win.clear
    }

    Tabs {
        x: wordmark.x + wordmark.width + 42 * win.zoom
        y: 36 * win.zoom
        scale: win.zoom
        transformOrigin: Item.TopLeft
        opacity: panel.opacity
        enabled: panel.enabled
        size: 16
        options: [qsTr("Ekran"), qsTr("Kendi rengim"), qsTr("Ampul")]
        current: win.page
        onPicked: index => {
            win.page = index
            if (index < 2) win.lumune.manual = index === 1   // Ampul sayfası ışığı değiştirmez
        }
    }

    // Köşede iki küçük halka: dil ve tam ekran. Diller ancak istenince, halkanın yanında açılır.
    RingButton {
        id: fullRing
        readonly property real size: win.zoom * 1.12
        x: win.panelRight - width * size
        y: 47 * win.zoom - height * size / 2
        scale: size
        transformOrigin: Item.TopLeft
        opacity: panel.opacity
        enabled: panel.enabled
        soft: true
        glyph: win.full ? "shrink" : "expand"
        spoken: win.full ? qsTr("Tam ekrandan çık") : qsTr("Tam ekran")
        onClicked: win.toggleFull()
    }

    RingButton {
        id: tongue
        property bool open: false
        x: fullRing.x - 38 * fullRing.size
        y: fullRing.y
        scale: fullRing.size
        transformOrigin: Item.TopLeft
        opacity: panel.opacity
        enabled: panel.enabled
        soft: !open
        letters: win.lumune.language.toUpperCase()
        spoken: qsTr("Dil")
        onClicked: open = !open
        onEnabledChanged: open = false
        Timer {
            id: shut
            interval: 5000
            running: tongue.open && !tongueArea.hovered && !tongue.hovered
            onTriggered: tongue.open = false
        }
        Timer { id: chosen; interval: 450; onTriggered: tongue.open = false }   // çizginin kaydığı görülsün
    }

    Tabs {
        id: tongues
        property real shown: tongue.open ? 1 : 0
        Behavior on shown { NumberAnimation { duration: Theme.slow; easing.type: Easing.OutCubic } }
        x: tongue.x - (width + 26 - 14 * (1 - shown)) * win.zoom
        y: 37 * win.zoom
        scale: win.zoom
        transformOrigin: Item.TopLeft
        visible: shown > 0
        opacity: shown * panel.opacity
        enabled: tongue.open
        size: 14
        options: win.lumune.languages.map(l => l.name)
        current: win.lumune.languages.findIndex(l => l.code === win.lumune.language)
        onPicked: index => { win.lumune.language = win.lumune.languages[index].code; chosen.restart() }
        HoverHandler { id: tongueArea }
    }

    Label {
        id: note
        x: halo.center.x - width / 2
        y: halo.center.y + 158 * win.dialZoom + (acts.width > 0 ? 58 : 70) * win.zoom
        width: 440 * win.zoom
        font.pixelSize: 14 * win.zoom
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.WordWrap
        color: win.lumune.message ? Theme.text : Theme.faint
        opacity: win.intro * (win.lumune.message && !win.landing ? 1 : win.clear)
        readonly property string dot: "  ·  "
        text: win.lumune.message ? qsTr(win.lumune.message)
              : (win.lit ? qsTr("Lamba yanıyor") + dot + qsTr("Parlaklık") + " " + win.percent(win.lumune.manual && win.lumune.kind === 2 ? win.lumune.bright : win.lumune.level)
              : win.on ? qsTr("Lamba kapalı") + dot + qsTr("Yakınca kaldığı yerden sürer")
              : win.mode === "off" && win.lumune.linkState === "unreachable" ? qsTr("Ampule ulaşılamıyor. Elektriği açık mı?")
              : win.mode === "off" && win.lampSeen ? (win.lampLit ? qsTr("Lamba yanıyor") + dot + qsTr("Durdurduğunda bu ışığa döner") : qsTr("Lamba kapalı") + dot + qsTr("Başlatınca yanar"))
              : win.mode === "off" ? qsTr("Durdurduğunda ampul eski ışığına döner")
              : win.mode === "connecting" ? qsTr("Windows izin sorarsa onayla") : "")
    }

    // Halkanın altındaki iki düğme: rengi tut, lambayı kapat.
    Row {
        id: acts
        x: halo.center.x - width * win.zoom / 2
        y: note.y + 28 * win.zoom
        scale: win.zoom
        transformOrigin: Item.TopLeft
        spacing: 26
        opacity: win.intro * win.clear
        enabled: win.calm < 0.5
        RingButton {
            visible: win.on && !win.lumune.manual && !win.lumune.message && !win.lumune.dark
            glyph: win.lumune.held ? "play" : "pause"
            text: win.lumune.held ? qsTr("Devam et") : qsTr("Rengi sabitle")
            onClicked: win.lumune.held = !win.lumune.held
        }
        RingButton {
            visible: win.lumune.lampKnown && !win.busy
            glyph: "power"
            text: win.lumune.lampOn ? qsTr("Lambayı kapat") : qsTr("Lambayı aç")
            onClicked: win.lumune.toggleLamp()
        }
    }

    // Sağ taraf: ışığın ekrandan geldiği sayfa ve kullanıcının kendi rengi.
    Item {
        id: panel
        readonly property real shown: Math.max(0, (win.intro - 0.55) / 0.45)
        x: win.panelRight - 300 * win.zoom + 18 * (1 - shown)
        y: win.height / 2 + 14 * win.zoom
        width: 300
        scale: win.zoom
        transformOrigin: Item.TopLeft
        opacity: shown * win.clear
        enabled: win.calm < 0.5

        Page {
            y: -height / 2
            shown: win.page === 0

            Column {
                spacing: 14
                width: parent.width
                Tabs {
                    options: [qsTr("Sakin"), qsTr("Dengeli"), qsTr("Enerjik")]
                    phases: [0.28, 0.5, 1]
                    current: win.lumune.preset
                    size: 20
                    onPicked: index => win.lumune.choosePreset(index)
                }
                Label {
                    width: parent.width
                    height: 40
                    wrapMode: Text.WordWrap
                    color: Theme.faint
                    text: [qsTr("Yavaş geçişler, loş ışık. Film ve gece için."),
                           qsTr("Her şeye uyan ayar."),
                           qsTr("Hızlı tepki, güçlü renk. Hareketli sahneler için.")][win.lumune.preset] ?? qsTr("Kendi ayarın.")
                }
            }

            Setting {
                name: qsTr("Renk")
                value: win.lumune.vivid < 0.35 ? qsTr("Doğal") : win.lumune.vivid < 0.9 ? qsTr("Canlı") : qsTr("En canlı")
                Line {
                    property real shown: win.lumune.vivid
                    Behavior on shown { enabled: !win.dragging; NumberAnimation { duration: Theme.slow; easing.type: Easing.OutCubic } }
                    width: parent.width
                    value: shown
                    stepSize: 0.05
                    Accessible.name: qsTr("Renk canlılığı")
                    onPressedChanged: win.dragging = pressed
                    onMoved: win.lumune.vivid = value
                }
            }

            Setting {
                name: qsTr("Geçiş")
                value: win.lumune.speed < 0.35 ? qsTr("Ağır") : win.lumune.speed < 0.7 ? qsTr("Akıcı") : qsTr("Anında")
                Line {
                    property real shown: win.lumune.speed
                    Behavior on shown { enabled: !win.dragging; NumberAnimation { duration: Theme.slow; easing.type: Easing.OutCubic } }
                    width: parent.width
                    value: shown
                    stepSize: 0.05
                    Accessible.name: qsTr("Geçiş hızı")
                    onPressedChanged: win.dragging = pressed
                    onMoved: win.lumune.speed = value
                }
            }

            Setting {
                name: qsTr("Parlaklık")
                value: win.percent(win.lumune.low) + " – " + win.percent(win.lumune.high)
                LineRange {
                    property real shownLow: win.lumune.low
                    property real shownHigh: win.lumune.high
                    Behavior on shownLow { enabled: !win.dragging; NumberAnimation { duration: Theme.slow; easing.type: Easing.OutCubic } }
                    Behavior on shownHigh { enabled: !win.dragging; NumberAnimation { duration: Theme.slow; easing.type: Easing.OutCubic } }
                    width: parent.width
                    from: 1
                    to: 100
                    stepSize: 1
                    first.value: shownLow
                    second.value: shownHigh
                    Accessible.name: qsTr("Parlaklık aralığı")
                    first.onPressedChanged: win.dragging = first.pressed
                    second.onPressedChanged: win.dragging = second.pressed
                    first.onMoved: win.lumune.low = Math.round(first.value)
                    second.onMoved: win.lumune.high = Math.round(second.value)
                }
            }

            Setting {
                visible: win.lumune.screens.length > 1
                name: qsTr("İzlenen ekran")
                value: win.lumune.screens[stops.over] ?? win.lumune.screens[win.lumune.screen] ?? ""
                Stops {
                    id: stops
                    width: parent.width
                    names: win.lumune.screens
                    current: win.lumune.screen
                    onPicked: index => win.lumune.screen = index
                }
            }

            Toggle {
                visible: win.lumune.canAutostart
                width: parent.width
                text: qsTr("Windows ile birlikte başlasın")
                checked: win.lumune.autostart
                onToggled: win.lumune.autostart = checked
            }
        }

        Page {
            y: -(height + colorPart.height - parts.height + about.implicitHeight - about.height) / 2   // Renk, Beyaz, Akış değişince başlıklar yerinde kalır
            shown: win.page === 1

            Column {
                spacing: 14
                width: parent.width
                Tabs {
                    options: [qsTr("Renk"), qsTr("Beyaz"), qsTr("Akış")]
                    current: win.lumune.kind
                    size: 20
                    onPicked: index => win.lumune.kind = index
                }
                Label {
                    id: about
                    width: parent.width
                    wrapMode: Text.WordWrap
                    color: Theme.faint
                    text: qsTr("Ekran izlenmez. Işık burada seçtiğin renkte ve parlaklıkta kalır.")
                    height: win.lumune.kind === 2 ? 0.01 : implicitHeight   // akışın sayfası sözsüz anlaşılır; sıfır olsa sıradan çıkar, sayfa zıplar
                    opacity: win.lumune.kind === 2 ? 0 : 1
                    Behavior on height { NumberAnimation { duration: Theme.slow; easing.type: Easing.OutCubic } }
                    Behavior on opacity { NumberAnimation { duration: Theme.quick } }
                }
            }

            Item {   // bölümler aynı yerde durur, biri sönerken öteki belirir
                id: parts
                width: parent.width
                height: [colorPart, whitePart, flowPart][win.lumune.kind].height
                Behavior on height { NumberAnimation { duration: Theme.slow; easing.type: Easing.OutCubic } }

                Column {
                    id: colorPart
                    width: parent.width
                    spacing: 30
                    opacity: win.lumune.kind === 0 ? 1 : 0
                    visible: opacity > 0
                    enabled: win.lumune.kind === 0
                    Behavior on opacity { NumberAnimation { duration: Theme.slow; easing.type: Easing.OutCubic } }

                    Setting {
                        name: qsTr("Renk")
                        value: win.hueName(win.lumune.hue, win.lumune.sat)
                        Line {
                            property real shown: win.lumune.hue
                            Behavior on shown { enabled: !win.dragging; NumberAnimation { duration: Theme.slow; easing.type: Easing.OutCubic } }
                            width: parent.width
                            value: shown
                            stepSize: 0.005
                            tone: win.lumune.ownLight
                            Accessible.name: qsTr("Işığın rengi")
                            onPressedChanged: win.dragging = pressed
                            onMoved: win.lumune.hue = value
                            stops: Hues {}
                        }
                    }

                    Setting {
                        name: qsTr("Canlılık")
                        value: win.satName(win.lumune.sat)
                        Line {
                            property real shown: win.lumune.sat
                            Behavior on shown { enabled: !win.dragging; NumberAnimation { duration: Theme.slow; easing.type: Easing.OutCubic } }
                            width: parent.width
                            value: shown
                            stepSize: 0.02
                            tone: win.lumune.ownLight
                            Accessible.name: qsTr("Işığın canlılığı")
                            onPressedChanged: win.dragging = pressed
                            onMoved: win.lumune.sat = value
                            stops: Gradient {
                                orientation: Gradient.Horizontal
                                GradientStop { position: 0; color: Qt.hsla(0, 0, 0.74, 1) }
                                GradientStop { position: 1; color: Qt.hsla(win.lumune.hue, 0.6, 0.74, 1) }
                            }
                        }
                    }
                }

                Setting {
                    id: whitePart
                    opacity: win.lumune.kind === 1 ? 1 : 0
                    visible: opacity > 0
                    enabled: win.lumune.kind === 1
                    Behavior on opacity { NumberAnimation { duration: Theme.slow; easing.type: Easing.OutCubic } }
                    name: qsTr("Sıcaklık")
                    value: win.lumune.cool < 0.2 ? qsTr("Mum ışığı") : win.lumune.cool < 0.55 ? qsTr("Sıcak") : win.lumune.cool < 0.8 ? qsTr("Doğal") : win.lumune.cool < 0.93 ? qsTr("Gün ışığı") : qsTr("Soğuk")
                    Line {
                        property real shown: win.lumune.cool
                        Behavior on shown { enabled: !win.dragging; NumberAnimation { duration: Theme.slow; easing.type: Easing.OutCubic } }
                        width: parent.width
                        value: shown
                        stepSize: 0.01
                        tone: win.lumune.ownLight
                        Accessible.name: qsTr("Beyazın sıcaklığı")
                        onPressedChanged: win.dragging = pressed
                        onMoved: win.lumune.cool = value
                        stops: Gradient {
                            orientation: Gradient.Horizontal
                            GradientStop { position: 0; color: win.lumune.whites[0] }
                            GradientStop { position: 0.25; color: win.lumune.whites[1] }
                            GradientStop { position: 0.5; color: win.lumune.whites[2] }
                            GradientStop { position: 0.75; color: win.lumune.whites[3] }
                            GradientStop { position: 1; color: win.lumune.whites[4] }
                        }
                    }
                }

                Column {
                    id: flowPart
                    property int picked: -1    // rengi değiştirilen halka
                    readonly property var tune: win.lumune.flowColors[picked] ?? null
                    property var shown: ({ hue: 0, sat: 1, tone: Theme.moon })   // sürgüler silinirken değişmesin
                    onTuneChanged: if (tune) shown = tune
                    onEnabledChanged: picked = -1
                    width: parent.width
                    spacing: 26
                    opacity: win.lumune.kind === 2 ? 1 : 0
                    visible: opacity > 0
                    enabled: win.lumune.kind === 2
                    Behavior on opacity { NumberAnimation { duration: Theme.slow; easing.type: Easing.OutCubic } }

                    Column {
                        width: parent.width
                        spacing: 14
                        Sets {
                            width: parent.width
                            names: [qsTr("Kuzey ışığı"), qsTr("Gün batımı"), qsTr("Okyanus"), qsTr("Köz")].concat(win.lumune.ownSets)
                            tones: win.lumune.setTones
                            current: win.lumune.palette
                            suggested: win.lumune.setName
                            onPicked: index => { flowPart.picked = -1; win.lumune.choosePalette(index) }
                            onSaved: name => win.lumune.saveSet(name)
                            onDropped: win.lumune.dropSet()
                        }
                        Row {
                            width: parent.width
                            spacing: 14
                            Beads {
                                width: parent.width - 38
                                tones: win.lumune.flowColors.map(c => c.tone)
                                line: win.lumune.flowLine
                                names: win.lumune.flowColors.map(c => win.hueName(c.hue, c.sat))
                                picked: flowPart.picked
                                place: win.lit && win.lumune.manual ? win.lumune.flowPlace : -1
                                onTapped: index => flowPart.picked = flowPart.picked === index ? -1 : index
                            }
                            RingButton {   // bir renk seçiliyken onu çıkarır, değilken yenisini ekler
                                readonly property bool out: flowPart.picked >= 0
                                anchors.verticalCenter: parent.verticalCenter
                                glyph: out ? "cut" : "link"
                                spoken: out ? qsTr("Rengi çıkar") : qsTr("Renk ekle")
                                soft: true
                                enabled: out ? win.lumune.flowColors.length > 2 : win.lumune.flowColors.length < 6
                                opacity: enabled ? 1 : 0.35
                                onClicked: {
                                    if (!out)
                                        return flowPart.picked = win.lumune.addColor()
                                    const gone = flowPart.picked
                                    flowPart.picked = -1
                                    win.lumune.dropColor(gone)
                                }
                            }
                        }
                    }

                    Item {   // renk seçiliyken onun ayarları, değilken hız
                        width: parent.width
                        height: flowPart.picked >= 0 ? tuning.height : speed.height
                        Behavior on height { NumberAnimation { duration: Theme.slow; easing.type: Easing.OutCubic } }
                        Setting {
                            id: speed
                            opacity: flowPart.picked >= 0 ? 0 : 1
                            visible: opacity > 0
                            enabled: flowPart.picked < 0
                            Behavior on opacity { NumberAnimation { duration: Theme.slow; easing.type: Easing.OutCubic } }
                            name: qsTr("Hız")
                            value: win.lumune.flowSpeed < 0.25 ? qsTr("Çok ağır") : win.lumune.flowSpeed < 0.5 ? qsTr("Ağır") : win.lumune.flowSpeed < 0.7 ? qsTr("Akıcı") : win.lumune.flowSpeed < 0.86 ? qsTr("Hızlı") : qsTr("Çok hızlı")
                            Line {
                                property real shown: win.lumune.flowSpeed
                                Behavior on shown { enabled: !win.dragging; NumberAnimation { duration: Theme.slow; easing.type: Easing.OutCubic } }
                                width: parent.width
                                value: shown
                                stepSize: 0.01
                                Accessible.name: qsTr("Akışın hızı")
                                onPressedChanged: win.dragging = pressed
                                onMoved: win.lumune.flowSpeed = value
                            }
                        }
                        Column {
                            id: tuning
                            width: parent.width
                            spacing: 26
                            opacity: flowPart.picked >= 0 ? 1 : 0
                            visible: opacity > 0
                            enabled: flowPart.picked >= 0
                            Behavior on opacity { NumberAnimation { duration: Theme.slow; easing.type: Easing.OutCubic } }
                            Setting {
                                name: qsTr("Renk")
                                value: win.hueName(flowPart.shown.hue, flowPart.shown.sat)
                                Line {
                                    property real shown: flowPart.shown.hue
                                    Behavior on shown { enabled: !win.dragging; NumberAnimation { duration: Theme.slow; easing.type: Easing.OutCubic } }
                                    width: parent.width
                                    value: shown
                                    stepSize: 0.005
                                    tone: flowPart.shown.tone
                                    Accessible.name: qsTr("Işığın rengi")
                                    onPressedChanged: win.dragging = pressed
                                    onMoved: win.lumune.tuneColor(flowPart.picked, value, flowPart.shown.sat)
                                    stops: Hues {}
                                }
                            }
                            Setting {
                                name: qsTr("Canlılık")
                                value: win.satName(flowPart.shown.sat)
                                Line {
                                    property real shown: flowPart.shown.sat
                                    Behavior on shown { enabled: !win.dragging; NumberAnimation { duration: Theme.slow; easing.type: Easing.OutCubic } }
                                    width: parent.width
                                    value: shown
                                    stepSize: 0.02
                                    tone: flowPart.shown.tone
                                    Accessible.name: qsTr("Işığın canlılığı")
                                    onPressedChanged: win.dragging = pressed
                                    onMoved: win.lumune.tuneColor(flowPart.picked, flowPart.shown.hue, value)
                                    stops: Gradient {
                                        orientation: Gradient.Horizontal
                                        GradientStop { position: 0; color: Qt.hsla(0, 0, 0.74, 1) }
                                        GradientStop { position: 1; color: Qt.hsla(flowPart.shown.hue, 0.6, 0.74, 1) }
                                    }
                                }
                            }
                        }
                    }
                }
            }

            Setting {
                name: qsTr("Parlaklık")
                value: win.percent(win.lumune.bright)
                Line {
                    property real shown: win.lumune.bright
                    Behavior on shown { enabled: !win.dragging; NumberAnimation { duration: Theme.slow; easing.type: Easing.OutCubic } }
                    width: parent.width
                    from: 1
                    to: 100
                    value: shown
                    stepSize: 1
                    tone: win.lumune.kind === 2 ? Theme.light : win.lumune.ownLight
                    Accessible.name: qsTr("Işığın parlaklığı")
                    onPressedChanged: win.dragging = pressed
                    onMoved: win.lumune.bright = Math.round(value)
                }
            }

            Toggle {
                visible: win.lumune.canAutostart
                opacity: flowPart.picked >= 0 ? 0 : 1   // rengin sürgülerine yer açar
                enabled: opacity === 1
                Behavior on opacity { NumberAnimation { duration: Theme.slow; easing.type: Easing.OutCubic } }
                width: parent.width
                text: qsTr("Windows ile birlikte başlasın")
                checked: win.lumune.autostart
                onToggled: win.lumune.autostart = checked
            }
        }

        Page {
            y: -height / 2
            shown: win.page === 2
            readonly property string link: win.lumune.linkState

            Column {
                width: parent.width
                spacing: 6
                Label {
                    width: parent.width
                    elide: Text.ElideRight
                    text: win.lumune.lampName ? qsTr(win.lumune.lampName) : qsTr("Ampul seçilmedi")
                    font { family: Theme.display; pixelSize: 20 }
                }
                Row {
                    spacing: 8
                    Phase {
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.verticalCenterOffset: 1
                        phase: ({ connected: 1, connecting: 0.5 })[win.lumune.linkState] ?? 0
                        color: Theme.faint
                    }
                    Label {
                        color: Theme.faint
                        text: ({ connected: qsTr("Bağlı"), connecting: qsTr("Bağlanıyor"), unreachable: qsTr("Ulaşılamıyor"),
                                 closed: qsTr("Bağlantı kesik"), none: qsTr("Bağlı değil") })[win.lumune.linkState]
                              + (win.lumune.lampIp ? "  ·  " + win.lumune.lampIp : "")
                              + (win.lumune.linkState === "connected" ? "  ·  " + win.lumune.ping + " ms" : "")
                    }
                }
            }

            RingButton {
                readonly property bool linked: ["connected", "connecting", "unreachable"].includes(win.lumune.linkState)
                visible: win.lumune.lampIp !== ""
                glyph: linked ? "cut" : "link"
                text: linked ? qsTr("Bağlantıyı kes") : qsTr("Bağlan")
                onClicked: win.lumune.toggleLink()
            }

            Column {
                width: parent.width
                spacing: 8
                Label { text: qsTr("Evdeki ampuller"); color: Theme.faint }
                Repeater {
                    model: win.lumune.lamps
                    Choice {
                        required property int index
                        required property var modelData
                        text: qsTr(modelData.title)
                        note: modelData.color ? modelData.ip : qsTr("renk değiştiremiyor")
                        chosen: modelData.ip === win.lumune.lampIp
                        enabled: modelData.color
                        onClicked: win.lumune.chooseLamp(index)
                    }
                }
                RingButton {
                    glyph: "search"
                    enabled: !win.lumune.searching
                    text: win.lumune.searching ? qsTr("Aranıyor") : win.lumune.lamps.length ? qsTr("Yeniden ara") : qsTr("Ampul ara")
                    onClicked: win.lumune.searchLamps()
                }
            }

            Label {
                width: parent.width
                wrapMode: Text.WordWrap
                color: Theme.faint
                text: qsTr("Renkli Yeelight ve Yeelight uyumlu Xiaomi ampulleriyle çalışır. Yeelight uygulamasında “LAN Kontrolü” açık olmalı.")
            }
        }
    }

    property bool dragging: false
}
