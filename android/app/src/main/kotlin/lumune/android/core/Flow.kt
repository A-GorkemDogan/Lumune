package lumune.android.core

import kotlin.math.abs
import kotlin.math.ln
import kotlin.math.max
import kotlin.math.min
import kotlin.math.pow
import kotlin.math.roundToInt

/** Bir renk: ton ve canlılık, ikisi de 0-1. */
data class Tint(val hue: Double, val sat: Double) {
    /** Lambaya giden renk: göz ile lamba parlaklığı aynı ölçmez, o yüzden 2.2 üssü. */
    val lampRgb: Int
        get() = hsv(hue, sat).map { it.pow(2.2) }.run {
            ((r * 255).roundToInt() shl 16) or ((g * 255).roundToInt() shl 8) or (b * 255).roundToInt()
        }

    /** Arayüzdeki hâli: aynı ton, ama hiçbir zaman patlak ya da karanlık değil. */
    val tone: Rgb get() = hsl(hue, 0.60 * sat, 0.74)

    /** Buradan oraya giderken yolun k kadarındaki ton, renk çemberinin kısa yanından. */
    fun toward(to: Tint, k: Double) = Tint((hue + turn(to) * k).mod(1.0), sat + (to.sat - sat) * k)

    /** Renk çemberinin kısa yanından ne kadar dönülecek. */
    fun turn(to: Tint) = (to.hue - hue + 0.5).mod(1.0) - 0.5

    companion object {
        fun of(rgb: Int) = of(rgbOf(rgb))
        fun of(c: Rgb): Tint = max(c.top, 1e-9).let { top -> hueSat(c.map { (it / top).pow(1 / 2.2) }) }.let { (h, s) -> Tint(h, s) }
    }
}

/**
 * ms içinde bu renge varılır. place: renkler arasındaki yeri; 1.5, ikinci ile üçüncü rengin ortası.
 * note: bekleme adımıysa lambanın bakmadığı iki sayı; ışık olduğu gibi kalır.
 */
data class Stop(val ms: Int, val rgb: Int, val bright: Int, val place: Double, val note: Pair<Int, Int>? = null)

/**
 * Akış: ışığın seçilen renkler arasında kendiliğinden dolaşması. pace: bir renkten ötekine kaç saniye.
 *
 * Işık her renkte bekler. Sonraki renk uzaksa ona parlakken karışmaz, çünkü arada istenmeyen bir renk doğar (kırmızı ile mavi arasında mor):
 * önce kendi renginde kısılır, rengini loşken ağır ağır değiştirir, yeni renginde açılır. Yakınsa doğrudan ona süzülür.
 *
 * Geçişi lamba kendi başına sürdürür, telefon kapansa da durmaz. Lambaya giden dizi aynı zamanda habercidir: bilgisayardaki
 * Lumune onu okuyup aynı renkleri, aynı hızı gösterir. Lamba dizinin yalnızca başını geri okuttuğu için her bekleme adımının
 * lambanın bakmadığı iki sayısına bir not konur: üç sonraki renk ve "kaç renk var, kaçıncısındayız".
 * Kuralların aynısı bilgisayarda flow.py içindedir; biri değişirse öteki de değişmeli.
 */
data class Flow(val colors: List<Tint> = PALETTES[0], val pace: Double = 8.0) {
    /** Hangi hazır takım; hiçbiri değilse -1. */
    val palette: Int get() = colors.map { it.lampRgb }.let { mine -> PALETTES.indexOfFirst { p -> p.map { it.lampRgb } == mine } }

    /** Hız çubuğundaki yeri: 0 en ağır, 1 en hızlı. */
    val speed get() = 1 - ln(pace) / ln(SLOWEST)
    fun withSpeed(speed: Double) = copy(pace = SLOWEST.pow(1 - speed.coerceIn(0.0, 1.0)))

    fun tune(i: Int, to: Tint) = copy(colors = colors.toMutableList().also { it[i] = to })
    fun drop(i: Int) = if (colors.size > FEWEST) copy(colors = colors.toMutableList().also { it.removeAt(i) }) else this

    /** Sona bir renk ekler: sonuncu ile ilkin arasındaki tonda, ikisi aynıysa biraz ötesinde. */
    fun grow(): Flow {
        if (colors.size >= MOST) return this
        val a = colors.last()
        val mid = a.toward(colors[0], 0.5)
        val near = abs(a.turn(colors[0])) < 0.06
        return copy(colors = colors + Tint(if (near) (mid.hue + 0.12).mod(1.0) else mid.hue, max(mid.sat, 0.5)))
    }

    /** Bu akıştan ötekine geçilince hangi renk önce görünmeli: değişen renk. Renkler aynıysa null. */
    fun changed(to: Flow): Int? {
        val a = colors.map { it.lampRgb }
        val b = to.colors.map { it.lampRgb }
        return if (a == b) null else if (b.size > a.size && b.take(a.size) == a) b.lastIndex else b.indices.firstOrNull { a.getOrNull(it) != b[it] } ?: 0
    }

    /** Hangi renkten sonra kısılarak geçilir. Dizi lambaya sığmayacaksa en yakın renkler doğrudan geçer. */
    fun dips(bright: Int): List<Boolean> {
        val rgbs = colors.map { it.lampRgb }
        val gaps = rgbs.indices.map { gap(rgbs[it], rgbs[(it + 1) % rgbs.size]) }
        val dips = gaps.map { it > FAR }.toMutableList()
        while (dips.any { it } && encode(path(rgbs, dips, bright)).length > LONGEST) dips[dips.indices.filter { dips[it] }.minBy { gaps[it] }] = false
        return dips
    }

    /** Bir tur: ilk renge varış, bekleme, sonrakine geçiş... */
    private fun path(rgbs: List<Int>, dips: List<Boolean>, bright: Int): List<Stop> {
        val n = rgbs.size
        val whole = ((pace * 20 + 0.5).toInt() * 50).coerceIn(1000, 300_000)
        return rgbs.flatMapIndexed { i, a ->
            val b = rgbs[(i + 1) % n]
            val note = rgbs[(i + 3) % n] to n * 10 + i
            val end = ((i + 1) % n).toDouble()
            if (dips[i]) {
                val low = max(bright / 4, 1)
                val move = min(whole * 42 / 1000 * 10, 4000)
                val turn = move * 31 / 1000 * 10
                val down = (move - turn) * 48 / 1000 * 10
                listOf(Stop(whole - move, a, bright, i.toDouble(), note), Stop(down, a, low, i + down / move.toDouble()),
                    Stop(turn, b, low, i + (down + turn) / move.toDouble()), Stop(move - turn - down, b, bright, end))
            } else {
                val move = whole / 20 * 10
                listOf(Stop(whole - move, a, bright, i.toDouble(), note), Stop(move, b, bright, end))
            }
        }.let { it.takeLast(1) + it.dropLast(1) }
    }

    /** Işık place'teyken yollanacak adımlar. quick: ilk adım, oradaki rengi hemen gösterir. */
    fun steps(bright: Int, place: Double = 0.0, quick: Boolean = false): List<Stop> {
        val path = path(colors.map { it.lampRgb }, dips(bright), bright)
        val at = place.mod(colors.size.toDouble())
        val i = at.toInt()
        val here = path.indexOfFirst { it.note == null && it.place == i.toDouble() }
        val there = (here + 1..path.lastIndex).firstOrNull { path[it].note == null && path[it].place == i + 1.0 } ?: path.size
        val next = (here + 2 until there).firstOrNull { path[it].place > at } ?: there
        val from = when {
            at - i < 0.001 || quick && (if (there == here + 2) at - i < 0.5 else next == here + 2) -> here
            quick -> there
            else -> next
        }
        val turned = path.drop(from) + path.take(from)
        return if (quick) turned.hurried() else turned
    }

    /** Lambanın bildirdiği dizinin karşılığı. */
    class Read(val flow: Flow, val bright: Int, val steps: List<Stop>)

    companion object {
        const val FEWEST = 2
        const val MOST = 6
        const val FASTEST = 1.0
        const val SLOWEST = 300.0
        const val ROOM = 255          // lamba dizinin ancak bu kadarını geri okutur
        const val LONGEST = 431       // gerçek lambanın kabul ettiği görülen en uzun dizi
        const val FAR = 43            // tonlar renk çemberinde bu kadar dereceden uzaksa kısılarak geçilir
        const val QUICK = 300         // ayar değişince ilk adım kısa sürer: sonucu hemen görülsün

        val PALETTES = listOf(
            listOf(Tint(0.42, 0.90), Tint(0.50, 0.85), Tint(0.72, 0.80), Tint(0.86, 0.70)),   // kuzey ışığı
            listOf(Tint(0.09, 0.95), Tint(0.02, 0.90), Tint(0.93, 0.75), Tint(0.78, 0.70)),   // gün batımı
            listOf(Tint(0.47, 0.75), Tint(0.52, 0.85), Tint(0.58, 0.92), Tint(0.64, 0.90)),   // okyanus
            listOf(Tint(0.01, 1.00), Tint(0.06, 0.95), Tint(0.10, 0.88), Tint(0.04, 0.98)),   // köz
        )

        /** Saklanan yazı: "ton,canlılık;..." */
        fun write(colors: List<Tint>) = colors.joinToString(";") { "${it.hue},${it.sat}" }
        fun read(text: String?): List<Tint>? = text.orEmpty().split(";").map { pair ->
            val (h, s) = pair.split(",").map { it.toDoubleOrNull()?.takeIf { x -> x in 0.0..1.0 } }.takeIf { it.size == 2 } ?: return null
            Tint(h ?: return null, s ?: return null)
        }.takeIf { it.size in FEWEST..MOST }

        private fun List<Stop>.hurried() = listOf(first().copy(ms = QUICK)) + drop(1)

        /** İki rengin çemberdeki uzaklığı, derece; biri beyaza yakınsa arada yabancı ton doğmaz. */
        private fun gap(a: Int, b: Int): Int {
            val from = Tint.of(a)
            val to = Tint.of(b)
            return if (min(from.sat, to.sat) >= 0.15) (abs(from.turn(to)) * 360 + 0.5).toInt() else 0
        }

        fun encode(steps: List<Stop>) = "0,1," + steps.joinToString(",") { s ->
            s.note?.let { (value, level) -> "${s.ms},7,$value,$level" } ?: "${s.ms},1,${s.rgb},${s.bright}"
        }

        /** Lambanın bildirdiği dizinin eksiksiz kısmı ya da null. */
        private fun whole(params: String): List<Long>? {
            val numbers = params.take(4096).split(",").filter { it.isNotBlank() }.map { it.trim().toLongOrNull() ?: return null }
            val kept = if (params.length >= ROOM && numbers.size > 2) numbers.take(2 + (numbers.size - 3) / 4 * 4) else numbers   // sonu kesilmiş: yarım kalan son adımı at
            return kept.takeIf { it.size >= 6 && (it.size - 2) % 4 == 0 }
        }

        /** Diziyi Lumune yazdıysa: notlardan akış kurulur, aynı diziyi yazıyorsa odur. */
        private fun own(numbers: List<Long>): Read? {
            val raw = numbers.drop(2).chunked(4)
            val waits = raw.indices.filter { raw[it][1] == 7L }
            if (waits.size < 2 || waits[0] !in 1..3) return null
            val lead = waits[0] - 1
            val n = raw[waits[0]][3] / 10
            if (n !in FEWEST..MOST) return null
            val colors = sortedMapOf<Long, Long>()
            for (i in waits) (raw[i][3] % 10).let { at ->
                colors[at] = raw[i - 1][2]
                colors.getOrPut((at + 3) % n) { raw[i][2] }
            }
            if (colors.keys.toList() != (0 until n).toList() || colors.values.any { it !in 0..0xFFFFFF }) return null
            val pace = raw.subList(waits[0], waits[1]).sumOf { it[0].coerceIn(0, 1_000_000) } / 1000.0
            if (pace !in FASTEST..SLOWEST || raw[lead][3] !in 1..100) return null
            val wish = Flow(colors.values.map { Tint.of(it.toInt()) }, pace)
            val bright = raw[lead][3].toInt()
            val path = wish.steps(bright, (raw[waits[0]][3] % 10).toDouble())
            return listOf(path.takeLast(lead) + path.dropLast(lead), path.hurried())
                .firstOrNull { whole(encode(it))?.take(numbers.size) == numbers }?.let { Read(wish, bright, it) }
        }

        /** Lambanın sürdürdüğü akış. Yeelight'ta kurulmuş olan da okunur. Anlaşılmıyorsa null. */
        fun decode(params: String): Read? {
            val numbers = whole(params) ?: return null
            own(numbers)?.let { return it }
            var rgb = -1
            var bright = 60
            val steps = ArrayList<Stop>()
            for ((ms, mode, value, level) in numbers.drop(2).chunked(4)) {   // her adım bir renktir, bekleme adımları önceki rengi sürdürür
                if (mode !in listOf(1L, 2L, 7L) || ms !in 1..86_400_000) return null
                if (mode != 7L) {
                    rgb = if (mode == 1L) value.coerceIn(0, 0xFFFFFF).toInt() else White.tint(value.coerceIn(1000, 10000).toInt()).lampRgb
                    if (level > 0) bright = level.coerceAtMost(100).toInt()
                }
                if (rgb >= 0) steps += Stop(ms.toInt(), rgb, bright, steps.lastOrNull()?.let { it.place + if (mode == 7L) 0 else 1 } ?: 0.0)
            }
            if (steps.isEmpty()) return null
            val count = steps.last().place.toInt() + 1
            val colors = (0 until min(count, MOST)).map { i -> Tint.of(steps.first { it.place == i.toDouble() }.rgb) }
            val pace = steps.sumOf { it.ms.toLong() } / count.toDouble() / 1000
            return Read(Flow(if (count < FEWEST) colors + colors else colors, pace.coerceIn(FASTEST, SLOWEST)), steps[0].bright, steps)
        }
    }
}

/** Telefonun saati, milisaniye. */
fun clock() = System.currentTimeMillis()

/** Lambanın akarken o an ne gösterdiği: lamba bunu söylemez, hesaplanır. started: saat (milisaniye). */
class Player(val params: String, private val steps: List<Stop>, val started: Long, start: Light? = null, from: Double? = null) {
    /** color: lambanın kendi değerleri, 0-1. place: renkler arasındaki yeri. */
    data class Light(val color: Rgb, val bright: Double, val place: Double = 0.0) {
        val tone get() = Tint.of(color).tone
    }

    private val length = steps.sumOf { it.ms.toLong() }
    private val count = steps.maxOf { it.place }.toInt() + 1.0
    private val first = (start ?: light(steps.last())).copy(place = from ?: steps[0].place)

    private fun light(s: Stop) = Light(rgbOf(s.rgb), s.bright.toDouble(), s.place)

    fun at(now: Long): Light {
        val since = max(now - started, 0)
        var gone = since % length
        var i = 0
        while (gone > steps[i].ms && i < steps.lastIndex) gone -= steps[i++].ms
        val k = min(gone / steps[i].ms.toDouble(), 1.0)
        val a = if (since < length && i == 0) first else light(steps[(i + steps.size - 1) % steps.size])
        val b = light(steps[i])
        fun mix(x: Double, y: Double) = x + (y - x) * k
        var way = (b.place - a.place).mod(count)
        if (since < length && i == 0 && way > count / 2) way -= count   // az önce ayrıldığı renge geri dönüyor
        return Light(Rgb(mix(a.color.r, b.color.r), mix(a.color.g, b.color.g), mix(a.color.b, b.color.b)), mix(a.bright, b.bright), (a.place + way * k).mod(count))
    }
}
