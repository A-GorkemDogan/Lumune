package lumune.android.core

import java.io.IOException

/** Uygulama açılmadan yakıp söndürmek için: lambayla bir an konuşur, bırakır. Adresi değişmişse kimliğinden bir kez arar. */
class Switch(private val net: Net, private val port: Int = PORT, private val find: () -> List<Lamp> = Search(net, port)::run) {
    /** lamp: cevap veren ampul; adresi yenilenmiş olabilir. */
    class Answer(val lamp: Lamp, val on: Boolean)

    /** Yanıyor mu? Ulaşılamazsa null. */
    fun read(lamp: Lamp) = reach(lamp, ::isOn)

    /** Yanıyorsa söndürür, sönükse yakar. seen: bilinen son hâli; bilinmiyorsa önce sorulur. Yakınca son ışığıyla yanar. */
    fun flip(lamp: Lamp, seen: Boolean?) = reach(lamp) { wire ->
        val to = !(seen ?: isOn(wire))
        wire.ask("set_power", if (to) "on" else "off", "smooth", 400)
        to
    }

    private fun isOn(wire: Wire) = when (wire.ask("get_prop", "power").firstOrNull()) {
        "on" -> true
        "off" -> false
        else -> throw IOException("ampul değil")
    }

    private fun reach(lamp: Lamp, talk: (Wire) -> Boolean): Answer? {
        fun at(ip: String) = try { Wire(net, ip, port, 2000).use(talk) } catch (e: IOException) { null }
        at(lamp.ip)?.let { return Answer(lamp, it) }
        if (lamp.id.isEmpty()) return null
        val moved = find().find { it.id == lamp.id } ?: return null
        return at(moved.ip)?.let { Answer(moved, it) }
    }
}
