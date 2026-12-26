package lumune.android.core

import java.io.IOException
import java.util.concurrent.ArrayBlockingQueue
import java.util.concurrent.TimeUnit
import kotlin.concurrent.thread

enum class LinkState { NONE, CONNECTING, CONNECTED, UNREACHABLE }

/**
 * Seçili ampulle açık duran tek bağlantı: durumunu dinler, ışığını değiştirir. Telefonda hiçbir kapı açmaz.
 *
 * Ampul bu bağlantıdan dakikada 60 komut kabul eder. Parmak kayarken yalnızca en son istenen renk yollanır,
 * sınıra yaklaştıkça aralık açılır ve geçişler uzar; ışık yine de akar.
 *
 * Bilgisayardaki Lumune ekranı izlerken ampul "music" kipindedir ve değişenleri bildirmez. Telefondan bir ışık
 * istenince önce o kip bitirilir; bilgisayar bunu görüp lambayı bırakır, sonrasında iki taraf birbirini anında duyar.
 *
 * Akışı lamba kendi başına sürdürür ve sürerken rengini söylemez; o an nerede olduğu buradaki Player ile hesaplanır.
 */
class Link(
    private val net: Net,
    private val port: Int = PORT,
    private val onState: (ip: String, LinkState) -> Unit,
    private val onProps: (ip: String, Props) -> Unit,
    private var player: Player? = null,      // süren akış; uygulama kapanıp açılınca da kaldığı yerden hesaplanır
    private val onPlay: (ip: String, Player?) -> Unit = { _, _ -> },
) {
    private sealed interface Mail
    private class Said(val message: Map<*, *>) : Mail
    private object Gone : Mail
    private object Nudge : Mail

    private val lock = Object()
    private var ip: String? = null           // null: bağlantı istenmiyor
    private var paint: Look? = null          // yollanmayı bekleyen ışık
    private var last = false                 // parmak kalktı: bekleyen ışık son hâlidir, hemen gitsin
    private var power: Boolean? = null       // bekleyen aç / kapat
    private var scene: Look? = null          // bu ışıkla yan
    private var inbox: ArrayBlockingQueue<Mail>? = null
    private var worker: Thread? = null
    private var said: LinkState? = null

    fun open(to: String) = synchronized(lock) {
        if (ip != to) { paint = null; power = null; scene = null }
        ip = to
        if (worker == null) worker = thread(name = "lumune-link", isDaemon = true) { work() }
        wake()
    }

    /** Bağlantıyı bırakır; yollanmayı bekleyen son renk önce yollanır. Lamba olduğu gibi kalır. */
    fun close() = synchronized(lock) { ip = null; wake() }

    /** done: parmak kalktı, bu son hâli. */
    fun paint(look: Look, done: Boolean = false) = synchronized(lock) { paint = look; last = done; wake() }

    /** look verilirse lamba doğrudan o ışıkla yanar. */
    fun power(on: Boolean, look: Look? = null) = synchronized(lock) {
        power = on
        scene = look.takeIf { on }
        paint = null
        wake()
    }

    private fun wake() { lock.notifyAll(); inbox?.offer(Nudge) }

    private fun say(ip: String, state: LinkState) { if (said != state) { said = state; onState(ip, state) } }

    private fun work() {
        while (true) {
            val to = synchronized(lock) {
                while (ip == null) { said = null; lock.wait() }
                ip!!
            }
            if (said != LinkState.UNREACHABLE) say(to, LinkState.CONNECTING)
            var worked = false
            try {
                Wire(net, to, port).use { wire -> talk(wire, to) { worked = true } }
            } catch (e: IOException) {
                if (synchronized(lock) { ip != to }) continue
                if (!worked) say(to, LinkState.UNREACHABLE)
                synchronized(lock) { if (ip == to) lock.wait(if (worked) 300 else 3000) }   // kurulu bağlantı koptuysa hemen yeniden dene
            }
        }
    }

    private fun talk(wire: Wire, to: String, worked: () -> Unit) {
        val box = ArrayBlockingQueue<Mail>(256)
        synchronized(lock) { inbox = box }
        val reader = thread(name = "lumune-ear", isDaemon = true) {
            try {
                while (true) box.put(Said(wire.next()))
            } catch (e: IOException) {
                box.clear()
                box.offer(Gone)
            } catch (e: InterruptedException) {
            }
        }
        val pace = Pace()
        val known = HashMap<String, String>()        // lambanın bildiğimiz hâli; yolladıklarımız hemen işlenir
        val waiting = LinkedHashMap<Int, Long>()     // cevabı beklenen sorular ve ne zaman soruldukları
        var asked = -1                               // bekleyen get_prop
        var turn = false                             // renk yollandı, sıra parlaklıkta
        var fresh = false                            // lamba bilgisayardan yeni devralındı: rengi beklemeden gitsin
        var playing: Look? = null                    // başlattığımız akış
        var clean = 0L                               // akışın kısaltılmamış hâli ne zaman yollanacak
        var pollAt = 0L
        var settled = 0L                             // bu ana kadar lambanın bildirdikleri kendi emrimizin yankısıdır
        try {
            while (true) {
                val now = System.nanoTime() / 1_000_000
                var next = now + 60_000

                val leaving: Boolean
                val hurry: Boolean
                val (order, look, light) = synchronized(lock) {
                    leaving = ip != to
                    hurry = last
                    Triple(power, scene, paint)
                }
                if (leaving && order == null && light == null && clean == 0L) {   // son emrin ulaştığından emin ol, sonra bırak
                    if (waiting.values.none { now - it < 500 }) return
                    next = now + 50
                }
                if (order != null) {
                    synchronized(lock) { power = null; scene = null }
                    waiting[if (look != null) wire.scene(look, known) else wire.send("set_power", if (order) "on" else "off", "smooth", 400)] = now
                    pace.used(now)
                    settled = now + 1200   // lamba yumuşakça yansın ya da sönsün, sonra sor
                    pollAt = settled
                    known["power"] = if (order) "on" else "off"
                    clean = 0
                    if (look != null) { if (look.flowing) playing = look else player = null; onPlay(to, player) }
                } else if (light != null) {
                    if (known["music_on"] == "1") {
                        waiting[wire.send("set_music", 0)] = now
                        known["music_on"] = "0"
                        known -= setOf("rgb", "ct", "bright", "flowing")   // lambanın o anki rengi bilinmiyor: ekranda görünenin tamamı yollansın
                        fresh = true
                    }
                    val left = if (fresh) 0 else pace.wait(now, hurry)
                    fresh = false
                    if (left > 0 && !leaving) next = now + left
                    else {
                        if (light.flowing) {
                            val same = known["flowing"] == "1" && (light == playing && known["flow_params"] == player?.params || light.adopt(Props.of(known)) == light)
                            if (same) synchronized(lock) { if (paint == light) paint = null }
                            else {
                                waiting[wire.flow(light, known, quick = true)] = now   // önce sonucu hemen göster
                                playing = light
                                clean = now + 1200                                     // ayar bitince ilk adımı kısaltılmamış hâliyle sürsün
                                pace.used(now)
                                settled = now + 1200
                                pollAt = settled + 200
                                onPlay(to, player)
                            }
                            continue
                        }
                        clean = 0
                        val color = !shows(light, known)
                        val bright = known["bright"] != light.bright.toString()
                        if (!color && !bright) synchronized(lock) { if (paint == light) paint = null }
                        else {
                            val smooth = if (hurry) 300 else pace.smooth(now)
                            turn = color && !(turn && bright)            // ikisi birden değişiyorsa sırayla
                            waiting[if (turn) wire.color(light, known, smooth) else wire.bright(light, known, smooth)] = now
                            pace.used(now)
                            settled = now + 1200
                            pollAt = settled
                            if (player != null) { player = null; onPlay(to, null) }
                        }
                        continue
                    }
                } else if (clean > 0) {
                    val mine = playing
                    if (mine == null || known["flowing"] != "1" || known["flow_params"] != player?.params) clean = 0   // bu arada başkası değiştirmiş
                    else if (now >= clean || leaving) {
                        waiting[wire.flow(mine, known, quick = false)] = now
                        clean = 0
                        pace.used(now)
                        settled = now + 1200
                        pollAt = settled
                        onPlay(to, player)
                    } else next = minOf(next, clean)
                    if (clean == 0L) continue
                }
                if (now >= pollAt && asked < 0 && !leaving) {
                    asked = wire.send("get_prop", *Props.NAMES.toTypedArray())
                    waiting[asked] = now
                    pace.used(now)
                }
                if (asked < 0 && !leaving) next = minOf(next, pollAt)
                waiting.values.firstOrNull()?.let { since ->
                    if (now - since > 4000) throw IOException("ampul cevap vermedi")
                    next = minOf(next, since + 4001)
                }

                when (val mail = box.poll((next - now).coerceAtLeast(1), TimeUnit.MILLISECONDS)) {
                    is Gone -> throw IOException("ampul bağlantıyı kapattı")
                    is Said -> {
                        val message = mail.message
                        val id = Wire.idOf(message)
                        val time = System.nanoTime() / 1_000_000
                        if (id != null) {
                            val since = waiting.remove(id) ?: continue
                            val result = Wire.result(message)
                            if (id == asked) {
                                asked = -1
                                if (result == null || result.size < 7) throw IOException("beklenmeyen cevap")
                                worked()
                                say(to, LinkState.CONNECTED)
                                // Ampul müzik modundayken (bilgisayar yönetirken) değişiklikleri kendiliğinden bildirmez.
                                pollAt = time + 25_000
                                if (since >= settled && time >= settled || known.isEmpty()) {
                                    known += Props.NAMES.zip(result)
                                    hear(to, Props.of(known))
                                } else pollAt = maxOf(settled, time + 200)
                                if (known["music_on"] == "1") pollAt = minOf(pollAt, maxOf(settled, time + 3000))
                            } else if (result == null) {   // emri kabul etmedi: gerçekte ne hâlde olduğunu sor
                                pace.rest(time)
                                pollAt = time + 1200
                                settled = pollAt
                            }
                        } else if (message["method"] == "props" && time >= settled && known.isNotEmpty()) {
                            for ((name, value) in message["params"] as? Map<*, *> ?: continue) if (name in Props.NAMES) known[name as String] = Wire.plain(value)
                            hear(to, Props.of(known))
                            pollAt = time + 1000   // yalnızca değişen gelir, tamamı az sonra sorulur
                        }
                    }
                    else -> {}
                }
            }
        } finally {
            synchronized(lock) { inbox = null }
            wire.close()
            reader.interrupt()
        }
    }

    /** Lambanın anlattığı: akışı başkası başlattıysa ya da durdurduysa hesap ona göre sürer. */
    private fun hear(to: String, props: Props) {
        if (props.flow != player?.params) {
            val now = clock()
            val seen = player?.at(now)
            val before = player?.let { Flow.decode(it.params)?.flow }
            player = props.flow?.let { said ->
                Flow.decode(said)?.let { new -> Player(said, new.steps, now, seen, seen?.place.takeIf { before?.changed(new.flow) == null }) }   // aynı renklerse durduğu yerden
            }
            onPlay(to, player)
        }
        onProps(to, props)
    }

    /** Akışı başlatır. Akıyorsa durduğu yerden sürer; bir renk değiştiyse önce o renk görünür. */
    private fun Wire.flow(look: Look, known: MutableMap<String, String>, quick: Boolean, scene: Boolean = false): Int {
        val now = clock()
        val before = Props.of(known).flow.takeIf { it != null && it == player?.params }?.let(Flow::decode)?.flow
        val seen = if (before != null) player?.at(now) else seen(known)
        val place = before?.changed(look.flow)?.toDouble() ?: seen?.place ?: 0.0
        val steps = look.flow.steps(look.bright, place, quick)
        val params = Flow.encode(steps)
        player = Player(params.take(Flow.ROOM), steps, now, seen, place.takeIf { before != null && before.changed(look.flow) == null })
        known["flowing"] = "1"
        known["flow_params"] = params.take(Flow.ROOM)
        val expression = params.substringAfter(',').substringAfter(',')
        return if (scene) send("set_scene", "cf", 0, 1, expression) else send("start_cf", 0, 1, expression)
    }

    /** Akmayan lambanın o anki ışığı. */
    private fun seen(known: Map<String, String>): Player.Light? {
        val look = Props.of(known)
        val color = when (look.mode) { 1 -> rgbOf(look.rgb ?: return null); 2 -> rgbOf(White.tint(look.ct ?: return null).lampRgb); else -> return null }
        return Player.Light(color, (look.bright ?: return null).toDouble())
    }

    /** Lamba zaten bu renkte ya da bu beyazda mı? */
    private fun shows(look: Look, known: Map<String, String>) =
        if (known["flowing"] == "1") false
        else if (look.white) known["color_mode"] == "2" && known["ct"] == look.kelvin.toString()
        else known["color_mode"] == "1" && known["rgb"] == look.lampRgb.toString()

    private fun Wire.color(look: Look, known: MutableMap<String, String>, smooth: Int): Int {
        note(look, known)
        return if (look.white) send("set_ct_abx", look.kelvin, "smooth", smooth) else send("set_rgb", look.lampRgb, "smooth", smooth)
    }

    private fun Wire.bright(look: Look, known: MutableMap<String, String>, smooth: Int): Int {
        known["bright"] = look.bright.toString()
        return send("set_bright", look.bright, "smooth", smooth)
    }

    private fun Wire.scene(look: Look, known: MutableMap<String, String>): Int {
        if (look.flowing) return flow(look, known, quick = false, scene = true)
        note(look, known)
        known["bright"] = look.bright.toString()
        return if (look.white) send("set_scene", "ct", look.kelvin, look.bright) else send("set_scene", "color", look.lampRgb, look.bright)
    }

    private fun note(look: Look, known: MutableMap<String, String>) {
        if (known["flowing"] == "1") known -= "bright"   // akışın parlaklığı kendi içindeydi: yeniden söylensin
        known["flowing"] = "0"
        known["color_mode"] = if (look.white) "2" else "1"
        if (look.white) known["ct"] = look.kelvin.toString() else known["rgb"] = look.lampRgb.toString()
    }
}

/** Dakikada 60 komut sınırı için ağırdan alma: önce sık, sınıra yaklaştıkça seyrek. */
class Pace {
    private val times = ArrayDeque<Long>()
    private var restUntil = 0L

    private fun recent(now: Long): Int {
        while (times.isNotEmpty() && now - times.first() >= 60_000) times.removeFirst()
        return times.size
    }

    private fun gap(now: Long) = 200 + 63L * (recent(now) - 16).coerceAtLeast(0)

    fun used(now: Long) { times.addLast(now) }
    fun rest(now: Long) { restUntil = now + 2000 }

    /** Sıradaki renk için kaç ms beklenmeli. Son birkaç hak açma kapama ve durum sorma için saklanır. */
    fun wait(now: Long, hurry: Boolean = false): Long {
        val used = recent(now)
        val last = times.lastOrNull() ?: return maxOf(0, restUntil - now)
        val turn = if (used >= MOST) times[used - MOST] + 60_000 else last + if (hurry) 120 else gap(now)
        return maxOf(turn, restUntil) - now
    }

    fun smooth(now: Long) = (gap(now) + 120).toInt()

    companion object { const val MOST = 56 }
}
