package lumune.android.core

import kotlin.math.abs
import kotlin.math.max

/** Kullanıcının sakladığı bir akış: renkleri ve hızı. */
data class Own(val name: String, val flow: Flow)

/**
 * Kullanıcının adıyla sakladığı akışlar. base: dizili renklerin geldiği takım; üstünde oynandıysa aynı adla yenilenebilsin.
 * Kurallar bilgisayardakiyle aynıdır (app.py).
 */
data class Sets(val own: List<Own> = emptyList(), val base: String = "") {
    /** Dizili akış hangi takım; hiçbiri değilse -1. */
    fun at(flow: Flow): Int {
        val same = own.indices.filter { own[it].flow.run { changed(flow) == null && abs(pace - flow.pace) <= max(0.06, 0.02 * flow.pace) } }
        return same.firstOrNull { own[it].name == base } ?: same.firstOrNull() ?: -1
    }

    /** Ad yazılırken hazır gelen. */
    val suggested get() = base.takeIf { b -> own.any { it.name == b } }.orEmpty()

    /** Kendi takımı dizili ise adını değiştirir, değilse dizili akışı bu adla saklar. Başka bir takımın üstüne yazmaz. */
    fun keep(said: String, flow: Flow): Sets {
        val name = clean(said)
        val mine = at(flow)
        val to = if (mine >= 0) mine else own.indexOfFirst { it.name == name && name == suggested }
        if (name.isEmpty() || to < 0 && own.size >= MOST) return this
        val free = (listOf(name) + (2..MOST + 2).map { "${name.take(NAME - 3).trim()} $it" }).first { n -> own.withIndex().none { (i, o) -> o.name == n && i != to } }
        val new = Own(free, if (mine >= 0) own[mine].flow else flow)
        return Sets(if (to < 0) own + new else own.mapIndexed { i, o -> if (i == to) new else o }, free)
    }

    /** Dizili takımı siler; renkler dizili kalır. */
    fun drop(flow: Flow) = at(flow).let { mine -> if (mine < 0) this else Sets(own.filterIndexed { i, _ -> i != mine }) }

    /** Telefonda saklanan yazı: her satırda ad, hız, renkler. */
    fun text() = own.joinToString("\n") { "${it.name}\t${it.flow.pace}\t${Flow.write(it.flow.colors)}" }

    companion object {
        const val MOST = 12
        const val NAME = 24   // adı kaç harf olur

        fun of(text: String, base: String) = Sets(text.lines().mapNotNull { line ->
            val (name, pace, colors) = line.split("\t").takeIf { it.size == 3 } ?: return@mapNotNull null
            Own(clean(name).ifEmpty { return@mapNotNull null }, Flow(Flow.read(colors) ?: return@mapNotNull null,
                pace.toDoubleOrNull()?.takeIf { !it.isNaN() }?.coerceIn(Flow.FASTEST, Flow.SLOWEST) ?: return@mapNotNull null))
        }.distinctBy { it.name }.take(MOST), base)

        private fun clean(text: String) = text.map { if (it.isISOControl() || it.category in HIDDEN) ' ' else it }.joinToString("").trim().replace(Regex("\\s+"), " ")
            .take(NAME).let { if (it.lastOrNull()?.isHighSurrogate() == true) it.dropLast(1) else it }.trim()
        private val HIDDEN = setOf(CharCategory.FORMAT, CharCategory.LINE_SEPARATOR, CharCategory.PARAGRAPH_SEPARATOR, CharCategory.PRIVATE_USE, CharCategory.UNASSIGNED)
    }
}
