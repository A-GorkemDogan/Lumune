package lumune.android.core

import java.util.concurrent.Executors
import java.util.concurrent.ScheduledFuture
import java.util.concurrent.TimeUnit
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow

/** İlk açılışın adımları. */
enum class Step { HELLO, SEARCH, CHOOSE, CONNECT, DONE, FAIL }

enum class Trouble { NO_WIFI, NO_PERMISSION, NOT_FOUND, NO_COLOR, NO_ANSWER }

/** Telefonda saklananların hepsi bu kadar. */
data class Saved(val welcomed: Boolean = false, val lamp: Lamp? = null, val look: Look = Look(), val play: Player? = null, val sets: Sets = Sets())

interface Store {
    fun load(): Saved
    fun save(saved: Saved)
}

/** Ekranda görünen her şey. */
data class View(
    val step: Step? = null,
    val trouble: Trouble? = null,
    val link: LinkState = LinkState.NONE,
    val on: Boolean? = null,          // lamba yanıyor mu; bilinmiyorsa null
    val look: Look = Look(),
    val lamp: Lamp? = null,
    val lamps: List<Lamp> = emptyList(),
    val searching: Boolean = false,
    val play: Player? = null,         // lamba akıyorsa o an ne gösterdiği
    val sets: Sets = Sets(),          // kullanıcının sakladığı akışlar
)

/** Uygulamanın aklı: arayüzün isteklerini lambaya, lambanın hâlini arayüze taşır. Android'i bilmez. */
class Remote(
    private val net: Net,
    private val store: Store,
    port: Int = PORT,
    private val allowed: () -> Boolean = { true },
    private val hurry: Int = 1,       // testlerde bekleme sürelerini kısaltır
    private val find: () -> List<Lamp> = Search(net, port)::run,
) {
    private val saved = store.load()
    private val _view = MutableStateFlow(View(
        step = if (saved.welcomed) null else Step.HELLO, look = saved.look, lamp = saved.lamp, play = saved.play, sets = saved.sets,
    ))
    val view: StateFlow<View> get() = _view

    private val clock = Executors.newScheduledThreadPool(1) { Thread(it, "lumune-clock").apply { isDaemon = true } }
    private val link = Link(net, port, ::onLink, ::onProps, saved.play, ::onPlay)
    private var awake = false             // uygulama ekranda mı
    private var edited = false            // ışık, lamba kapalıyken değiştirildi: yakınca bununla yansın
    private var looked = false            // ulaşılamayan ampul bir kez arandı
    private var connectingAt = 0L
    private var saving: ScheduledFuture<*>? = null

    private var now: View
        get() = _view.value
        set(value) { _view.value = value }

    private fun later(ms: Long, what: () -> Unit) = clock.schedule({ synchronized(this) { what() } }, ms / hurry, TimeUnit.MILLISECONDS)

    private fun keep(soon: Boolean = false) {
        saving?.cancel(false)
        val write = { store.save(Saved(now.step == null, now.lamp, now.look, now.play, now.sets)) }
        saving = if (soon) later(600, write) else { write(); null }
    }

    // --- uygulama ekrana geldi, gitti ---
    @Synchronized fun start() {
        awake = true
        looked = false
        val lamp = now.lamp ?: return
        if (now.step == null || now.step == Step.CONNECT) connect(lamp)
    }

    @Synchronized fun stop() {
        awake = false
        link.close()
        keep()
        if (now.step == null) now = now.copy(link = LinkState.NONE, on = null, trouble = null)
    }

    private fun connect(lamp: Lamp) {
        if (!awake) return
        if (allowed()) link.open(lamp.ip) else {
            link.close()
            now = now.copy(link = LinkState.UNREACHABLE, on = null, trouble = Trouble.NO_PERMISSION)
        }
    }

    /** Telefon kablosuz ağa bağlandı ya da ağdan çıktı. */
    @Synchronized fun netChanged() {
        val lamp = now.lamp
        if (awake && lamp != null && (now.step == null || now.step == Step.CONNECT) && now.link != LinkState.CONNECTED) connect(lamp)
    }

    // --- arayüzden ---
    /** Aya dokunuldu. */
    @Synchronized fun tap() {
        when (now.step) {
            Step.HELLO, Step.FAIL -> { now = now.copy(step = Step.SEARCH, trouble = null); seek(2) }
            Step.DONE -> finish()
            null -> when {
                now.lamp == null || now.link == LinkState.UNREACHABLE -> { now.lamp?.let(::connect); seek() }
                now.link == LinkState.CONNECTED -> toggle()
            }
            else -> {}
        }
    }

    private fun toggle() {
        val on = now.on != true
        now = now.copy(on = on)
        link.power(on, now.look.takeIf { edited || it.flowing })   // akış baştan başlasın ki nerede olduğu bilinsin
        edited = false
    }

    /** Kullanıcı ışığı değiştirdi. done: parmağını kaldırdı ya da tek dokunuştu. */
    @Synchronized fun edit(look: Look, done: Boolean = true) {
        if (look == now.look && !done) return
        val same = look == now.look && !edited
        now = now.copy(look = look)
        if (now.link == LinkState.CONNECTED && now.on == true) link.paint(look, done) else edited = edited || !same
        keep(soon = true)
    }

    // Akış takımları: önce hazır olanlar, ardından kullanıcının sakladıkları
    @Synchronized fun pick(i: Int) {
        val own = now.sets.own.getOrNull(i - Flow.PALETTES.size)
        now = now.copy(sets = now.sets.copy(base = own?.name.orEmpty()))
        edit(now.look.copy(flow = own?.flow ?: now.look.flow.copy(colors = Flow.PALETTES[i.coerceIn(Flow.PALETTES.indices)])))
    }

    /** Dizili akışı bu adla saklar; saklanmışsa adını değiştirir. */
    @Synchronized fun name(name: String) = sets(now.sets.keep(name, now.look.flow))
    @Synchronized fun drop() = sets(now.sets.drop(now.look.flow))
    private fun sets(sets: Sets) {
        now = now.copy(sets = sets)
        keep(soon = true)
    }

    @Synchronized fun choose(lamp: Lamp) {
        if (!lamp.color) return
        use(lamp)
        if (now.step != null) hold()
    }

    /** İlk açılışı bitirir ya da geçer. */
    @Synchronized fun finish() {
        if (now.step == null) return
        now = now.copy(step = null, trouble = null)
        keep()
    }

    @Synchronized fun seek() = seek(1)

    /** Ağ izni verilmedi. */
    @Synchronized fun denied() {
        now = if (now.step != null) now.copy(step = Step.FAIL, trouble = Trouble.NO_PERMISSION)
              else now.copy(link = if (now.lamp == null) LinkState.NONE else LinkState.UNREACHABLE, trouble = Trouble.NO_PERMISSION)
    }

    // --- arama ---
    private fun seek(rounds: Int) {
        if (now.searching) return
        now = now.copy(searching = true, trouble = null)
        Thread({
            var found = emptyList<Lamp>()
            for (round in 1..rounds) {   // kablosuz ağda ilk arama ampulü kaçırabilir
                found = try { find() } catch (e: Exception) { emptyList() }
                if (found.isNotEmpty()) break
            }
            onFound(found)
        }, "lumune-seek").apply { isDaemon = true }.start()
    }

    @Synchronized private fun onFound(found: List<Lamp>) {
        now = now.copy(searching = false, lamps = found)
        val mine = now.lamp
        val usable = found.filter { it.color }
        val same = mine?.let { m -> found.find { m.id.isNotEmpty() && it.id == m.id } ?: found.find { it.ip == m.ip && (m.id.isEmpty() || it.id.isEmpty()) } }
        if (same != null && same != mine) use(same.copy(id = same.id.ifEmpty { mine.id }))   // modem başka adres vermiş ya da adı değişmiş olabilir
        val trouble = when {
            net.mine == null -> Trouble.NO_WIFI
            found.isEmpty() -> Trouble.NOT_FOUND
            usable.isEmpty() -> Trouble.NO_COLOR
            else -> null
        }
        if (now.step == Step.SEARCH) {
            when {
                same != null -> hold()
                usable.size == 1 -> { use(usable[0]); hold() }
                trouble == null -> now = now.copy(step = Step.CHOOSE)
                else -> now = now.copy(step = Step.FAIL, trouble = trouble)
            }
        } else if (now.lamp == null && usable.size == 1) use(usable[0])
        else if (now.link != LinkState.CONNECTED) now = now.copy(trouble = trouble ?: Trouble.NO_ANSWER.takeIf { now.link == LinkState.UNREACHABLE })
    }

    private fun use(lamp: Lamp) {
        val other = lamp.ip != now.lamp?.ip
        now = now.copy(lamp = lamp)
        if (other || now.link == LinkState.NONE) {
            now = now.copy(on = null, link = LinkState.CONNECTING, trouble = null, play = now.play.takeIf { !other })
            edited = false
            connect(lamp)
        }
        keep()
    }

    /** Bağlanma adımı: bağlanmak göz açıp kapayana dek sürse de ne olduğu görülsün. */
    private fun hold() {
        connectingAt = System.nanoTime()
        now = now.copy(step = Step.CONNECT, trouble = null)
        now.lamp?.let(::connect)
        if (now.link == LinkState.CONNECTED && now.on != null) done()
    }

    private fun done() {
        val left = 1200 - (System.nanoTime() - connectingAt) / 1_000_000 * hurry
        connectingAt = Long.MAX_VALUE
        later(left.coerceAtLeast(0)) {
            if (now.step == Step.CONNECT) {
                now = now.copy(step = Step.DONE)
                later(2600) { if (now.step == Step.DONE) finish() }
            }
        }
    }

    // --- lambadan ---
    @Synchronized private fun onLink(ip: String, state: LinkState) {
        if (ip != now.lamp?.ip || !awake) return
        now = now.copy(link = state, on = now.on.takeIf { state == LinkState.CONNECTED },
                       trouble = if (state != LinkState.UNREACHABLE) null else if (net.mine == null) Trouble.NO_WIFI else Trouble.NO_ANSWER)
        if (state == LinkState.UNREACHABLE) {
            if (now.step == Step.CONNECT) now = now.copy(step = Step.FAIL)
            else if (now.step == null && !looked && net.mine != null) { looked = true; seek(1) }
        }
    }

    @Synchronized private fun onPlay(ip: String, play: Player?) {
        if (ip != now.lamp?.ip) return
        now = now.copy(play = play)
        keep(soon = true)
    }

    @Synchronized private fun onProps(ip: String, props: Props) {
        if (ip != now.lamp?.ip || !awake || props.on == null) return
        val look = if (edited && !props.on) now.look else now.look.adopt(props)
        if (props.on) edited = false
        if (look != now.look) keep(soon = true)
        val sets = if (look.flow.changed(now.look.flow) == null) now.sets else now.sets.copy(base = "")   // başka yerden gelen renkler kullanıcının takımı değildir
        now = now.copy(on = props.on, look = look, sets = sets)
        if (now.step == Step.CONNECT && connectingAt != Long.MAX_VALUE) done()
    }
}
