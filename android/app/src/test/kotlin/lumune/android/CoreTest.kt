package lumune.android

import java.io.IOException
import java.util.concurrent.CopyOnWriteArrayList
import kotlin.math.abs
import lumune.android.core.*
import org.junit.Assert.*
import org.junit.Test

class LightTest {
    @Test fun sameNumbersAsDesktop() {
        assertEquals(16740386, Look(hue = 0.08, sat = 0.6).lampRgb)
        assertEquals(29951, Look(hue = 0.55, sat = 1.0).lampRgb)
        assertEquals(16741568, Look(hue = 0.9, sat = 0.3).lampRgb)
        assertEquals(listOf(1700, 2293, 6500), listOf(0.0, 0.35, 1.0).map(White::kelvin))
        for ((t, phase) in listOf(0.0 to 1.50240272355004, 1.7e9 to 0.10504966417962956, 1.8e9 to 0.4657636768922708, 1893456000.0 to 1.7654960242248814))
            assertEquals(phase, Moon.phase(t), 1e-6)
    }

    @Test fun adoptsWhatTheLampSays() {
        for (h in 0..19) for (s in listOf(0.1, 0.5, 1.0)) {
            val mine = Look(hue = h / 20.0, sat = s, bright = 40)
            assertEquals(mine, mine.adopt(Props(mode = 1, rgb = mine.lampRgb, bright = 40)))   // kendi rengimiz: oynamaz
            val seen = Look(white = true).adopt(Props(mode = 1, rgb = mine.lampRgb, bright = 40))
            assertFalse(seen.white)
            assertTrue("$mine $seen", abs((seen.hue - mine.hue + 1.5) % 1 - 0.5) < 0.03 && abs(seen.sat - s) < 0.03)
        }
        assertEquals(Look(white = true, cool = White.cool(4000), bright = 7), Look().adopt(Props(mode = 2, ct = 4000, bright = 7)).copy(hue = 0.08, sat = 0.6))
        assertEquals(240 / 360.0, Look().adopt(Props(mode = 3, hue = 240, sat = 100)).hue, 0.01)
    }

    @Test fun brokenValuesAreIgnored() {
        val p = Props.of(mapOf("power" to "belki", "bright" to "NaN", "ct" to "1e999", "rgb" to "-5", "hue" to "9999", "color_mode" to "7", "sat" to "x"))
        assertEquals(Props(), p)
        assertEquals(Look(), Look().adopt(p))
        assertEquals(Look(), Look().adopt(Props(mode = 1, rgb = 0)))
        assertEquals(Look(), Look().adopt(Props(mode = 2)))
    }

    @Test fun tone() {
        for (h in 0..10) for (s in 0..4) Look(hue = h / 10.0, sat = s / 4.0).tone.run { assertTrue(low >= 0.55 && top <= 0.91) }
        for (c in 0..10) Look(white = true, cool = c / 10.0).tone.run { assertTrue(low > 0.3 && top < 1.0) }
    }
}

class FlowTest {
    private fun Flow.sent(bright: Int, place: Double = 0.0, quick: Boolean = false) = Flow.encode(steps(bright, place, quick))
    private fun Flow.rgbs() = colors.map { it.lampRgb }

    @Test fun sameWordsAsTheComputer() {   // tests/test_app.py ile harfi harfine aynı
        assertEquals("0,1,1210,1,196425,60,4000,7,16716484,40,4000,1,327679,60,4640,7,196425,41,1110,1,327679,15,1040,1,2951167,15,1210,1,2951167,60,4640,7,327679,42,1110,1,2951167,15,1040,1,16716484,15,1210,1,16716484,60,4640,7,2951167,43,1110,1,16716484,15,1040,1,196425,15", Flow().sent(60))
        assertEquals("0,1,300,1,2951167,60,4640,7,327679,42,1110,1,2951167,15,1040,1,16716484,15,1210,1,16716484,60,4640,7,2951167,43,1110,1,16716484,15,1040,1,196425,15,1210,1,196425,60,4000,7,16716484,40,4000,1,327679,60,4640,7,196425,41,1110,1,327679,15,1040,1,2951167,15", Flow().sent(60, 1.4, true))
        assertEquals("0,1,300,1,16736770,5,500,7,16719872,42,500,1,16715008,5,500,7,16736770,43,500,1,16711936,5,500,7,16715008,40,500,1,16719872,5,500,7,16711936,41", Flow(Flow.PALETTES[3], 1.0).sent(5, 2.0, true))
        val crowded = Flow(List(6) { Tint(if (it % 2 == 0) 0.93 else 0.07, 0.5) }, 200.0)
        assertEquals("0,1,1240,1,16742455,25,1440,1,16742455,100,196000,7,16725880,63,1320,1,16742455,25,1240,1,16725880,25,1440,1,16725880,100,196000,7,16742455,64,1320,1,16725880,25,1240,1,16742455,25,1440,1,16742455,100,196000,7,16725880,65,1320,1,16742455,25,1240,1,16725880,25,1440,1,16725880,100,100000,7,16742455,60,100000,1,16742455,100,100000,7,16725880,61,100000,1,16725880,100,196000,7,16742455,62,1320,1,16725880,25", crowded.sent(100, 2.5))
    }

    @Test fun everyFlowReadsBackTheSame() {
        val pick = kotlin.random.Random(1)
        repeat(1500) {
            val n = pick.nextInt(Flow.FEWEST, Flow.MOST + 1)
            val wish = Flow(List(n) { Tint(pick.nextDouble(), pick.nextDouble()) }, Math.pow(300.0, pick.nextDouble()))
            val bright = pick.nextInt(1, 101)
            val steps = wish.steps(bright, pick.nextDouble() * n, pick.nextBoolean())
            val sent = Flow.encode(steps)
            assertTrue(sent, sent.length <= Flow.LONGEST)
            val read = Flow.decode(sent.take(Flow.ROOM))!!        // lamba gerisini geri okutmaz
            assertEquals(sent, wish.rgbs(), read.flow.rgbs())
            assertEquals(steps, read.steps)
            assertEquals(bright, read.bright)
            assertEquals(wish.pace, read.flow.pace, 0.026)
            val look = Look(flowing = true, flow = wish, bright = bright)
            assertEquals(look, look.adopt(Props(flow = sent.take(Flow.ROOM))))    // kendi akışımız: seçim oynamaz
        }
    }

    @Test fun otherFlowsAreUnderstoodAndNonsenseRefused() {
        val yeelight = Flow.decode("0,1,3000,1,16711680,22,3000,1,65280,22,3000,1,255,22,3000,1,9055202,22")!!
        assertEquals(listOf(4, 3.0, 22, listOf(0.0, 1.0, 2.0, 3.0)), listOf(yeelight.flow.colors.size, yeelight.flow.pace, yeelight.bright, yeelight.steps.map { it.place }))
        val waits = Flow.decode("0,0,1000,2,2700,100,500,7,0,0,1000,1,255,1")!!
        assertEquals(listOf(listOf(0.0, 0.0, 1.0), 2, 1.25), listOf(waits.steps.map { it.place }, waits.flow.colors.size, waits.flow.pace))
        assertEquals(13, Flow.decode(("0,1," + List(14) { "1500,1,16734720,22" }.joinToString(",")).take(255))!!.steps.size)
        for (bad in listOf("", "0", "a,b", "0,1,5", "0,1,0,1,1,1", "0,1,3000,9,1,1", "0,1,3000,7,0,0", "0,1," + "9".repeat(9000), "0,1,-5,1,2,3", ",,,,", "null"))
            assertNull(bad.take(20), Flow.decode(bad))
        val pick = kotlin.random.Random(2)
        val words = listOf(0, 1, 2, 7, 10, 50, 300, 301, 302, 1001, 1002, 1_000_000_000, -1)
        repeat(3000) {   // ne gelirse gelsin çökmez
            val read = Flow.decode(List(pick.nextInt(2, 41)) { words.random(pick) }.joinToString(",")) ?: return@repeat
            assertTrue(read.flow.colors.size in Flow.FEWEST..Flow.MOST && read.flow.pace in Flow.FASTEST..Flow.SLOWEST)
            Player("", read.steps, 0).at(pick.nextLong(100_000))
        }
        val mine = Look(flowing = true)
        assertEquals(mine, mine.adopt(Props(flow = "bozuk")))
    }

    @Test fun colorsComeAndGo() {
        var flow = Flow()
        repeat(9) { flow = flow.grow() }
        assertEquals(Flow.MOST, flow.colors.size)                 // sınır
        assertEquals(5, flow.copy(colors = flow.colors.dropLast(1)).changed(flow))
        assertEquals(2, flow.changed(flow.tune(2, Tint(0.3, 0.3))))
        repeat(9) { flow = flow.drop(0) }
        assertEquals(Flow.FEWEST, flow.colors.size)
        assertNull(flow.changed(flow.withSpeed(0.2)))
        assertEquals(listOf(0, -1), listOf(Flow().palette, flow.palette))
        for (s in 0..10) assertEquals(s / 10.0, flow.withSpeed(s / 10.0).speed, 1e-9)
    }

    @Test fun playerFollowsTheSteps() {
        val steps = Flow(listOf(Tint(0.0, 1.0), Tint(0.05, 1.0), Tint(0.1, 1.0)), 2.0).steps(50, 0.4)
        val player = Player("", steps, 100_000, Player.Light(Rgb(0.0, 0.0, 1.0), 10.0), 0.4)
        assertEquals(Player.Light(Rgb(0.0, 0.0, 1.0), 10.0, 0.4), player.at(100_000))
        for ((at, place) in listOf(500L to 0.7, 1000L to 1.0, 1900L to 1.0, 2500L to 1.5, 3500L to 2.0, 4500L to 2.5, 5500L to 0.0, 6500L to 0.5, 6_006_500L to 0.5))
            assertEquals(place, player.at(100_000 + at).place, 0.01)
        assertEquals(50.0, player.at(103_000).bright, 0.0)
        val far = Flow(listOf(Tint(0.0, 1.0), Tint(0.5, 1.0)), 4.0)
        val back = Player("", far.steps(80, 0.2, true), 0, Player.Light(Rgb(0.5, 0.0, 0.0), 40.0), 0.2)   // kısılmaya yeni başlamış: kendi rengine döner
        assertEquals(0.1, back.at(150).place, 0.01)
        assertEquals(Player.Light(Rgb(1.0, 0.0, 0.0), 80.0, 0.0), back.at(350))
        Player("", far.steps(80), 0).at(610 + 2320 + 550 + 260).run {   // loşken, dönüşün ortası
            assertTrue(bright < 25 && place in 0.4..0.6 && color.r > 0.4 && color.g > 0.4)
        }
    }
}

class SetsTest {
    private val mine = Flow(listOf(Tint(0.1, 0.9), Tint(0.6, 0.5)), 12.0)

    @Test fun keepsNamesAndForgetsAFlow() {
        var sets = Sets().keep("  Film \n gecesi ", mine)
        assertEquals(listOf(Own("Film gecesi", mine)), sets.own)
        assertEquals(listOf(0, -1, -1), listOf(sets.at(mine), sets.at(mine.copy(pace = 20.0)), sets.at(Flow())))
        val changed = mine.tune(1, Tint(0.3, 1.0))
        assertEquals("Film gecesi", sets.suggested)
        assertEquals(listOf(Own("Film gecesi", changed)), sets.keep("Film gecesi", changed).own)     // üstünde oynanan takım aynı adla yenilenir
        assertEquals(listOf("Film gecesi", "Film gecesi 2"), sets.copy(base = "").keep("Film gecesi", changed).own.map { it.name })   // başkasının üstüne yazmaz
        sets = sets.keep("Salon", changed)
        assertEquals(listOf(Own("Film gecesi", mine), Own("Uyku", changed)), sets.keep("Uyku", changed).own)      // seçiliyken adı değişir
        assertEquals("Film gecesi 2", sets.keep("Film gecesi", changed).own[1].name)
        assertEquals(listOf(Own("Salon", changed)), sets.drop(mine).own)
        assertEquals(sets, sets.drop(Flow()))
        assertEquals(sets, sets.keep(" \u200B\t ", Flow()))
        repeat(20) { sets = sets.copy(base = "").keep("a".repeat(60), Flow().tune(0, Tint(it / 20.0, 1.0))) }
        assertEquals(Sets.MOST, sets.own.size)
        assertTrue(sets.own.map { it.name }.distinct().size == Sets.MOST)
        assertEquals(sets, Sets.of(sets.text(), sets.base))                                            // saklanıp okununca aynısı
    }

    @Test fun brokenStorageIsSkipped() {
        assertEquals(listOf("iyi"), Sets.of("\n\t\t\niyi\t5\t0.1,1;0.2,1\nx\tNaN\t0.1,1;0.2,1\ny\t5\t0.1,1\nz\t5\t9,9;1,1\niyi\t6\t0.1,1;0.2,1\n" + "9".repeat(5000), "yok").own.map { it.name })
        assertEquals("", Sets.of("", "yok").suggested)
        assertEquals(300.0, Sets.of("a\t1e999\t0,1;1,1", "").own[0].flow.pace, 0.0)
    }
}

class SafetyTest {
    @Test fun onlyHomeAddresses() {
        for (ip in listOf("192.168.1.20", "10.0.0.4", "172.16.0.1", "172.31.255.255", "169.254.3.3", "127.0.0.1")) assertTrue(ip, Home.has(ip))
        for (ip in listOf("8.8.8.8", "172.32.0.1", "192.169.1.1", "100.64.0.1", "", "ornek.com", "10.0.0", "10.0.0.256", "10.0.0.1.2", "10.0.0.-1", "010.0.0.0001", "١٠.0.0.1", "::1", "10.0.0.1 "))
            assertFalse(ip, Home.has(ip))
        for (ip in listOf("8.8.8.8", "ornek.com")) assertThrows(IOException::class.java) { Wire(Loopback(), ip, 55443) }
        assertEquals(emptyList<Lamp>(), Search(Loopback("8.8.8.8")).run())
        assertEquals(emptyList<Lamp>(), Search(Loopback(null)).run())
    }

    @Test fun json() {
        val said = Json.read(""" {"id":1,"result":["on","",-2.5e1,true,null],"a":{"b":"\u0131\n\"\\"}} """) as Map<*, *>
        assertEquals(listOf("on", "", -25.0, true, null), said["result"])
        assertEquals(mapOf("b" to "ı\n\"\\"), said["a"])
        assertEquals(said, Json.read(Json.write(said)))
        for (bad in listOf("", "{", "{\"a\"}", "[1,]", "[1 2]", "\"a", "nul", "1e999", "--1", "{\"a\":1}x", "\"\\x\"", "\"\\u12\"", "[".repeat(100_000), "{\"a\":".repeat(100_000)))
            assertThrows(bad.take(20), JsonError::class.java) { Json.read(bad) }
    }

    @Test fun strangersDoNoHarm() {
        val answers = listOf("HTTP/1.1 400 Bad Request\r\n\r\n", "[1,2,3]\r\n", "null\r\n", "[".repeat(50_000) + "\r\n", "{\"id\":1,\"result\":\"on\"}\r\n",
            "{\"id\":1,\"result\":[\"on\"]}\r\n", "{\"id\":1,\"result\":[1,2,3]}\r\n", "{\"id\":1,\"error\":{}}\r\n", "{\"id\":1,\"result\":[{},[],null]}\r\n").map { it.toByteArray() to 1 } +
            (ByteArray(65536) { 'a'.code.toByte() } to 2000) + (ByteArray(9) { 0xFF.toByte() } to 1)
        val all = answers.map { (text, times) -> Stranger(text, times) }
        val seen = all.map { s -> java.util.concurrent.CompletableFuture.supplyAsync { Search(Loopback(), s.port).describe(s.ip) } }.map { it.get() }
        assertEquals(List(all.size) { null }, seen)
        all.forEach { s ->
            val states = CopyOnWriteArrayList<LinkState>()
            val link = Link(Loopback(), s.port, { _, state -> states += state }, { _, _ -> fail("özellik gelmemeliydi") })
            link.open(s.ip)
            until("ulaşılamadı") { LinkState.UNREACHABLE in states }
            assertFalse(LinkState.CONNECTED in states)
            link.close()
            s.close()
        }
    }

    @Test fun namesAreTidied() {
        assertEquals("Salon lambası", Search.tidy("  Salon \n\u202E lambası\u0000 "))
        assertEquals(60, Search.tidy("a".repeat(5000)).length)
        FakeLamp(state = arrayOf("name" to "x\r\ny ".repeat(300))).use { assertEquals(60, Search(Loopback(), it.port).describe(it.ip)!!.name.length) }
    }
}

class LinkTest {
    private val seen = CopyOnWriteArrayList<Props>()
    private val states = CopyOnWriteArrayList<LinkState>()
    private fun link(lamp: FakeLamp) = Link(Loopback(), lamp.port, { _, s -> states += s }, { _, p -> seen += p }).also { it.open(lamp.ip) }

    @Test fun connectsReadsAndHears() = FakeLamp().use { lamp ->
        val link = link(lamp)
        until("ilk hâl") { seen.isNotEmpty() }
        assertEquals(listOf(LinkState.CONNECTING, LinkState.CONNECTED), states.toList())
        assertEquals(4000, seen[0].ct)
        lamp.tell("bright" to 77)
        until("başkasının değişikliği") { seen.last().bright == 77 }
        lamp.cut()
        until("yeniden bağlanma") { states.count { it == LinkState.CONNECTED } == 2 }
        assertFalse(LinkState.UNREACHABLE in states)
        link.close()
    }

    @Test fun draggingStaysUnderTheLimitAndEndsAtTheLastColor() = FakeLamp().use { lamp ->
        val link = link(lamp)
        until("ilk hâl") { seen.isNotEmpty() }
        var look = Look()
        repeat(300) { look = Look(hue = it / 300.0, sat = 0.8, bright = 20 + it / 10); link.paint(look); Thread.sleep(10) }
        link.paint(look, true)
        until("son renk", 0.6) { lamp.state["rgb"] == look.lampRgb.toString() && lamp.state["bright"] == look.bright.toString() }
        val sent = lamp.orders("set_rgb", "set_bright").size
        assertTrue("$sent komut", sent in 10..20)
        assertTrue(lamp.orders("set_rgb").size > 4 && lamp.orders("set_bright").size > 2)
        Thread.sleep(1500)
        assertEquals(look.bright, seen.last().bright)       // iş bitince lambanın gerçek hâli soruldu
        assertEquals(sent, lamp.orders("set_rgb", "set_bright").size)
        link.close()
    }

    @Test fun powerGoesAtOnceAndLastWishSurvivesLeaving() = FakeLamp().use { lamp ->
        val link = link(lamp)
        until("ilk hâl") { seen.isNotEmpty() }
        link.power(false)
        until("söndü", 0.3) { lamp.state["power"] == "off" }
        link.power(true, Look(hue = 0.5, sat = 1.0, bright = 33))
        until("yandı", 0.3) { lamp.state["power"] == "on" && lamp.state["bright"] == "33" }
        assertEquals(1, lamp.orders("set_scene").size)
        link.paint(Look(white = true, cool = 1.0, bright = 90))
        link.close()                                          // uygulama kapanırken
        until("son istek") { lamp.state["ct"] == "6500" && lamp.state["bright"] == "90" }
    }

    @Test fun unreachableThenBack() {
        val first = FakeLamp()
        val port = first.port
        val link = link(first)
        until("ilk hâl") { seen.isNotEmpty() }
        first.close()
        until("koptu", 12.0) { states.last() == LinkState.UNREACHABLE }
        FakeLamp(port = port).use {
            until("geri geldi", 12.0) { states.last() == LinkState.CONNECTED }
            link.close()
        }
    }

    @Test fun paceNeverPassesTheLimit() {
        val pace = Pace()
        var now = 0L
        val sent = ArrayList<Long>()
        while (now < 300_000) {
            val left = pace.wait(now)
            if (left > 0) { now += left; continue }
            pace.used(now); sent += now
        }
        for (i in sent.indices) assertTrue(sent.count { it >= sent[i] && it < sent[i] + 60_000 } <= 56)
        assertTrue("ilk saniyeler akıcı", sent.count { it < 3000 } >= 14)
        assertTrue("sonra da durmaz", sent.zipWithNext { a, b -> b - a }.max() < 2700)
    }
}

class SearchTest {
    @Test fun findsLampsAmongStrangers() {
        val port = java.net.ServerSocket(0).use { it.localPort }
        val lamps = listOf(FakeLamp("127.0.0.7", port, "name" to "Salon"), FakeLamp("127.0.0.9", port, "rgb" to ""))
        val web = Stranger("HTTP/1.1 400\r\n\r\n".toByteArray(), 1, "127.0.0.5", port)
        val found = Search(Loopback("127.0.0.1"), port).run()
        assertEquals(listOf(Lamp("127.0.0.7", "Salon"), Lamp("127.0.0.9", color = false)), found)
        (lamps + web).forEach(AutoCloseable::close)
    }
}

class RemoteTest {
    private fun remote(lamp: FakeLamp?, store: Memory = Memory(), net: Loopback = Loopback(), allowed: () -> Boolean = { true }, find: () -> List<Lamp>) =
        Remote(net, store, lamp?.port ?: 1, allowed, 20, find)

    @Test fun firstLaunchWithOneLamp() = FakeLamp().use { lamp ->
        val store = Memory()
        val r = remote(lamp, store) { listOf(lampAt(lamp, "0x1"), Lamp("127.0.0.3", color = false)) }
        val steps = CopyOnWriteArrayList<Step?>()
        val watch = kotlin.concurrent.thread(isDaemon = true) { while (true) { val s = r.view.value.step; if (steps.lastOrNull() != s || steps.isEmpty()) steps += s } }
        r.start()
        assertEquals(Step.HELLO, r.view.value.step)
        assertTrue(lamp.heard.isEmpty())                      // dokunulmadan hiçbir yere bağlanmaz
        r.tap()
        until("ana ekran") { r.view.value.step == null }
        assertTrue("$steps", steps.containsAll(listOf(Step.HELLO, Step.CONNECT, Step.DONE)))
        assertTrue(store.saved.welcomed && store.saved.lamp?.id == "0x1")
        assertTrue(r.view.value.on == true && r.view.value.look.white)
        assertTrue(lamp.orders("set_rgb", "set_ct_abx", "set_power", "set_scene", "set_bright").isEmpty())   // bağlanmak ışığı değiştirmez
        r.stop()
    }

    @Test fun firstLaunchChoices() = FakeLamp().use { lamp ->
        var found = listOf<Lamp>()
        val r = remote(lamp) { found }
        r.start(); r.tap()
        until("bulunamadı") { r.view.value.step == Step.FAIL }
        assertEquals(Trouble.NOT_FOUND, r.view.value.trouble)
        found = listOf(Lamp("127.0.0.3", color = false))
        r.tap()
        until("renksiz") { r.view.value.trouble == Trouble.NO_COLOR }
        found = listOf(lampAt(lamp), Lamp("127.0.0.4"), found[0])
        r.tap()
        until("seçim") { r.view.value.step == Step.CHOOSE }
        r.choose(found[2])                                    // renk değiştiremeyen seçilemez
        assertEquals(Step.CHOOSE, r.view.value.step)
        r.choose(found[0])
        until("bitti") { r.view.value.step == null }
        assertEquals(LinkState.CONNECTED, r.view.value.link)
        r.stop()
    }

    @Test fun noWifiNoPermissionAndSkip() {
        val store = Memory()
        val r = remote(null, store, Loopback(null)) { emptyList() }
        r.start(); r.tap()
        until("ağ yok") { r.view.value.trouble == Trouble.NO_WIFI }
        r.denied()
        assertEquals(Trouble.NO_PERMISSION, r.view.value.trouble)
        r.finish()
        assertTrue(store.saved.welcomed && r.view.value.step == null && r.view.value.lamp == null)
        val closed = remote(null, Memory(Saved(true, Lamp("127.0.0.1"))), allowed = { false }) { throw AssertionError("izin yokken aranmaz") }
        closed.start()
        assertEquals(Trouble.NO_PERMISSION, closed.view.value.trouble)
    }

    private fun ready(lamp: FakeLamp, store: Memory = Memory(Saved(true, lampAt(lamp, "0x1"))), find: () -> List<Lamp> = { emptyList() }) =
        remote(lamp, store, find = find).also { r -> r.start(); until("bağlandı") { r.view.value.on != null } }

    @Test fun switchesAndPaints() = FakeLamp().use { lamp ->
        val store = Memory(Saved(true, lampAt(lamp)))
        val r = ready(lamp, store)
        r.edit(r.view.value.look.copy(white = false, hue = 0.6, sat = 1.0, bright = 80))
        until("boyandı") { lamp.state["bright"] == "80" && lamp.state["rgb"] == r.view.value.look.lampRgb.toString() }
        r.tap()
        assertEquals(false, r.view.value.on)
        until("söndü") { lamp.state["power"] == "off" }
        r.tap()
        until("yandı") { lamp.state["power"] == "on" }
        assertEquals(0, lamp.orders("set_scene").size)        // ışık değişmediyse kendi ışığıyla yanar
        r.tap()
        until("yine söndü") { lamp.state["power"] == "off" }
        val before = lamp.heard.size
        r.edit(r.view.value.look.copy(hue = 0.1))
        r.edit(r.view.value.look.copy(bright = 15))
        Thread.sleep(1600)
        assertTrue(lamp.heard.drop(before).all { it.first == "get_prop" })   // kapalı lambaya renk yollanmaz
        assertEquals(15, r.view.value.look.bright)            // ama seçim durur
        r.tap()
        until("seçilen ışıkla yandı") { lamp.state["bright"] == "15" && lamp.state["rgb"] == r.view.value.look.lampRgb.toString() }
        Thread.sleep(1600)
        assertEquals(15, r.view.value.look.bright)
        r.stop()
        assertEquals(0.1, store.saved.look.hue, 1e-9)
    }

    @Test fun everyChangeReachesTheLamp() = FakeLamp(state = arrayOf("color_mode" to "1", "rgb" to "16740386", "bright" to "62")).use { lamp ->
        val r = ready(lamp)
        fun matches() = r.view.value.look.run {
            lamp.state["bright"] == bright.toString() && if (white) lamp.state["color_mode"] == "2" && lamp.state["ct"] == kelvin.toString()
            else lamp.state["color_mode"] == "1" && lamp.state["rgb"] == lampRgb.toString()
        }
        val steps = listOf<(Look) -> Look>({ it.copy(white = true) }, { it.copy(bright = 40) }, { it.copy(cool = 0.9) }, { it.copy(white = false) },
            { it.copy(hue = 0.7) }, { it.copy(white = true, bright = 9) }, { it.copy(sat = 0.2, white = false) })
        for (rest in listOf(0L, 1500L)) for ((i, step) in steps.withIndex()) {      // peş peşe ve lamba durulduktan sonra
            if (rest > 0 && i == 0) { r.tap(); Thread.sleep(50); r.tap() }
            if (i < 3) Thread.sleep(rest)
            val wish = step(r.view.value.look)
            r.edit(wish)
            until("adım $i, $wish, lamba ${lamp.state}", 2.0) { matches() }
            assertEquals(wish, r.view.value.look)
        }
        r.stop()
    }

    @Test fun followsOtherApps() = FakeLamp().use { lamp ->
        val r = ready(lamp)
        lamp.tell("power" to "off")
        until("başkası söndürdü") { r.view.value.on == false }
        lamp.tell("power" to "on", "rgb" to 0xFF0000, "color_mode" to 1, "bright" to 5)
        until("başkası boyadı") { r.view.value.run { on == true && !look.white && look.sat > 0.99 && look.bright == 5 } }
        r.stop()
        assertEquals(LinkState.NONE, r.view.value.link)
        val heard = lamp.heard.size
        Thread.sleep(300)
        assertEquals(heard, lamp.heard.size)                  // arka planda konuşmaz
        r.start()
        until("yeniden bağlandı") { r.view.value.on == true }
        r.stop()
    }

    @Test fun takesTheLampFromTheComputerWhenAColorIsPicked() = FakeLamp(state = arrayOf("music_on" to "1", "color_mode" to "1", "rgb" to "65280")).use { lamp ->
        val r = ready(lamp)
        until("bilgisayarın rengi") { r.view.value.look.run { !white && sat > 0.99 } }
        lamp.state["rgb"] = "255"                              // ekran değişti; bu kipte lamba haber vermez
        until("sorarak öğrendi", 4.0) { r.view.value.look.hue > 0.6 }
        Thread.sleep(300)
        assertTrue(lamp.orders("set_music").isEmpty())         // yalnız bakmak lambayı devralmaz
        val look = r.view.value.look.copy(bright = 64)
        val began = System.nanoTime()
        r.edit(look)
        until("devraldı", 0.5) { lamp.state["bright"] == "64" }
        assertTrue((System.nanoTime() - began) / 1_000_000 < 450)
        assertEquals(listOf("set_music", "set_rgb", "set_bright"), lamp.heard.map { it.first }.filter { it != "get_prop" })
        assertEquals("0", lamp.state["music_on"])
        r.edit(look.copy(bright = 20))
        until("sonrası sıradan") { lamp.state["bright"] == "20" }
        assertEquals(1, lamp.orders("set_music").size)
        r.stop()
    }

    @Test fun flowsLikeTheComputer() = FakeLamp(state = arrayOf("color_mode" to "1", "rgb" to "255")).use { lamp ->
        val store = Memory(Saved(true, lampAt(lamp)))
        val r = ready(lamp, store)
        r.edit(r.view.value.look.copy(flowing = true, bright = 60))
        until("başladı", 0.5) { lamp.state["flowing"] == "1" }
        assertTrue(lamp.state["flow_params"]!!.startsWith("0,1,300,1,196425,60,"))         // önce ilk renk
        until("arayüz de biliyor") { r.view.value.play != null }
        val began = r.view.value.play!!
        assertEquals(1.0, began.at(began.started).color.b, 0.01)                            // yanan maviden kalkar
        until("yerine oturdu") { lamp.orders("start_cf").size == 2 }
        val steps = Flow.decode(lamp.state["flow_params"]!!)!!
        assertEquals(steps.steps.map { it.rgb }.toSet(), Flow().steps(60).map { it.rgb }.toSet())
        Thread.sleep(1600)
        assertEquals(2, lamp.orders("start_cf").size)                                       // değişmedikçe yeniden yollanmaz
        assertTrue(r.view.value.look.run { flowing && flow == Flow() && bright == 60 })
        val place = r.view.value.play!!.at(clock()).place
        r.edit(r.view.value.look.copy(flow = Flow().withSpeed(0.9)))                         // hız: durduğu yerden sürer
        until("hızlandı", 0.6) { lamp.orders("start_cf").size == 3 }
        assertEquals(place, r.view.value.play!!.at(clock()).place, 0.1)
        r.edit(r.view.value.look.copy(flow = r.view.value.look.flow.tune(2, Tint(0.1, 1.0))))   // renk: önce o görünür
        until("renk değişti", 0.8) { lamp.state["flow_params"]!!.startsWith("0,1,300,1,${Tint(0.1, 1.0).lampRgb},60,") }
        r.stop()                                                                             // uygulama kapanırken dizi düzgün hâliyle kalır
        until("bırakmadan düzeltti", 1.0) { Flow.decode(lamp.state["flow_params"]!!)!!.steps[0].ms != Flow.QUICK }
        until("yeri saklandı", 1.0) { store.saved.play!!.params == lamp.state["flow_params"] }
        val again = remote(lamp, store) { emptyList() }                                      // yeniden açılınca hesap kaldığı yerden sürer
        again.start()
        until("yeniden bağlandı") { again.view.value.on == true }
        assertEquals(store.saved.play!!.started, again.view.value.play!!.started)
        val sent = lamp.orders("start_cf").size
        again.edit(again.view.value.look.copy(flowing = false, hue = 0.6, sat = 1.0))
        until("tek renge döndü", 1.0) { lamp.state["flowing"] == "0" && lamp.state["bright"] == "60" && lamp.state["rgb"] == again.view.value.look.lampRgb.toString() }
        assertNull(again.view.value.play)
        Thread.sleep(1600)
        assertFalse(again.view.value.look.flowing)
        assertEquals(sent, lamp.orders("start_cf").size)
        again.stop()
    }

    @Test fun aSavedFlowComesBackWithItsSpeed() = FakeLamp().use { lamp ->
        val store = Memory(Saved(true, lampAt(lamp)))
        val r = ready(lamp, store)
        val mine = Flow(listOf(Tint(0.0, 1.0), Tint(0.5, 1.0)), 3.0)
        r.edit(r.view.value.look.copy(flowing = true, flow = mine))
        r.name("Film")
        r.pick(3)
        until("köz") { Flow.decode(lamp.state["flow_params"]!!)?.flow?.palette == 3 }
        assertEquals(3.0, r.view.value.look.flow.pace, 0.0)                                  // hazır takım hıza dokunmaz
        r.edit(r.view.value.look.copy(flow = r.view.value.look.flow.copy(pace = 40.0)))
        r.pick(4)
        until("kendi takımı") { Flow.decode(lamp.state["flow_params"]!!)?.flow?.run { changed(mine) == null && pace == 3.0 } == true }
        until("saklandı", 1.0) { store.saved.sets == Sets(listOf(Own("Film", mine)), "Film") }
        until("yerine oturdu") { Flow.decode(lamp.state["flow_params"]!!)!!.steps[0].ms != Flow.QUICK }
        lamp.tell("flowing" to 1, "flow_params" to Flow.encode(Flow().steps(50)))
        until("başka yerden değişti") { r.view.value.look.flow.palette == 0 }
        assertEquals("", r.view.value.sets.suggested)
        r.drop()                                                                             // seçili değilken bir şey silinmez
        assertEquals(1, r.view.value.sets.own.size)
        r.stop()
    }

    @Test fun followsAFlowStartedElsewhere() = FakeLamp().use { lamp ->
        val r = ready(lamp)
        val wish = Flow(Flow.PALETTES[1], 20.0)
        lamp.tell("flowing" to 1, "flow_params" to Flow.encode(wish.steps(35)))
        until("bilgisayarın akışı") { r.view.value.run { look.flowing && look.flow.palette == 1 && look.bright == 35 && play != null } }
        assertEquals(20.0, r.view.value.look.flow.pace, 0.1)
        assertTrue(lamp.heard.all { it.first == "get_prop" })                                // geri yollanmaz
        val fast = Flow(Flow.PALETTES[1], 2.0)
        lamp.tell("flowing" to 1, "flow_params" to Flow.encode(fast.steps(35, 1.0, true)))   // bilgisayar önce kısa hâlini, sonra düzgününü yollar
        until("hızlandı") { r.view.value.look.flow.pace < 3 }
        Thread.sleep(1200)
        val at = r.view.value.play!!.at(clock()).place
        lamp.tell("flow_params" to Flow.encode(fast.steps(35, at)))
        until("düzgünü geldi") { r.view.value.play!!.params == lamp.state["flow_params"] }
        assertEquals(at, r.view.value.play!!.at(clock()).place, 0.1)                         // ay geri sıçramaz
        r.tap()
        until("söndü") { lamp.state["power"] == "off" }
        lamp.state["flowing"] = "0"
        r.tap()
        until("akarak yandı") { lamp.state["power"] == "on" && lamp.state["flowing"] == "1" }
        Thread.sleep(1500)
        lamp.tell("flowing" to 0, "color_mode" to 2, "ct" to 3000, "bright" to 12)
        until("başkası beyaza geçti") { r.view.value.run { !look.flowing && look.white && look.bright == 12 && play == null } }
        assertEquals(1, lamp.heard.count { it.first == "set_scene" })
        r.stop()
    }

    @Test fun flowTakesTheLampFromTheComputer() = FakeLamp(state = arrayOf("music_on" to "1", "color_mode" to "1", "rgb" to "65280")).use { lamp ->
        val r = ready(lamp)
        r.edit(r.view.value.look.copy(flowing = true))
        until("devraldı", 0.6) { lamp.state["flowing"] == "1" }
        assertEquals(listOf("set_music", "start_cf"), lamp.heard.map { it.first }.filter { it != "get_prop" })
        r.stop()
    }

    @Test fun draggingInAFlowStaysUnderTheLimit() = FakeLamp().use { lamp ->
        val r = ready(lamp)
        r.edit(r.view.value.look.copy(flowing = true))
        repeat(300) { r.edit(r.view.value.look.copy(flow = r.view.value.look.flow.tune(1, Tint(it / 300.0, 0.8))), false); Thread.sleep(10) }
        r.edit(r.view.value.look)
        until("son hâli", 0.6) { Tint(299 / 300.0, 0.8).lampRgb.toString() in lamp.state["flow_params"]!! }
        assertTrue("${lamp.orders("start_cf").size} komut", lamp.orders("start_cf").size in 8..20)
        r.stop()
    }

    @Test fun findsTheSameLampAtItsNewAddress() = FakeLamp("127.0.0.2").use { lamp ->
        val store = Memory(Saved(true, Lamp("127.0.0.250", id = "0x7")))
        val r = remote(lamp, store) { listOf(Lamp("127.0.0.3", id = "0x9"), lampAt(lamp, "0x7")) }
        r.start()
        until("yeni adreste bulundu", 12.0) { r.view.value.link == LinkState.CONNECTED && r.view.value.on != null }
        assertEquals("127.0.0.2", store.saved.lamp?.ip)
        r.stop()
    }

    @Test fun neverSwitchesToAStrangersLamp() = FakeLamp("127.0.0.2").use { lamp ->
        val store = Memory(Saved(true, Lamp("127.0.0.250", id = "0x7")))
        val r = remote(lamp, store) { listOf(lampAt(lamp, "0x9")) }
        r.start()
        until("listelendi", 12.0) { r.view.value.lamps.isNotEmpty() && r.view.value.link == LinkState.UNREACHABLE }
        assertEquals("127.0.0.250", store.saved.lamp?.ip)
        assertTrue(lamp.heard.isEmpty())
        r.stop()
    }
}

/** Bildirim panelindeki düğme. */
class SwitchTest {
    private fun switch(lamp: FakeLamp, find: () -> List<Lamp> = { throw AssertionError("aranmamalıydı") }) = Switch(Loopback(), lamp.port, find)

    @Test fun readsAndFlips() = FakeLamp().use { lamp ->
        val s = switch(lamp)
        assertEquals(true, s.read(lampAt(lamp))?.on)
        assertTrue(lamp.heard.all { it.first == "get_prop" })     // yalnız bakmak ışığa dokunmaz
        assertEquals(false, s.flip(lampAt(lamp), true)?.on)
        assertEquals("off", lamp.state["power"])
        assertEquals(true, s.flip(lampAt(lamp), null)?.on)        // bilinmiyorsa önce sorar
        assertEquals("on", lamp.state["power"])
        assertEquals(2, lamp.orders("set_power").size)
    }

    @Test fun findsTheLampAtItsNewAddressButNeverAnother() = FakeLamp("127.0.0.2").use { lamp ->
        val old = Lamp("127.0.0.250", id = "0x7")
        assertEquals("127.0.0.2", switch(lamp) { listOf(Lamp("127.0.0.3", id = "0x9"), lampAt(lamp, "0x7")) }.flip(old, null)?.lamp?.ip)
        assertEquals("off", lamp.state["power"])
        val heard = lamp.heard.size
        assertNull(switch(lamp) { listOf(lampAt(lamp, "0x9")) }.flip(old, null))
        assertNull(switch(lamp).flip(Lamp("127.0.0.250"), null))
        assertNull(switch(lamp) { emptyList() }.flip(Lamp("8.8.8.8", id = "0x7"), true))
        assertEquals(heard, lamp.heard.size)
    }

    @Test fun strangersAreNotSwitched() = Stranger("{\"id\":1,\"result\":[\"belki\"]}\r\n".toByteArray()).use { assertNull(Switch(Loopback(), it.port) { emptyList() }.flip(Lamp(it.ip), null)) }
}
