package lumune.android

import java.io.IOException
import java.net.DatagramSocket
import java.net.Inet4Address
import java.net.InetAddress
import java.net.ServerSocket
import java.net.Socket
import java.util.concurrent.CopyOnWriteArrayList
import kotlin.concurrent.thread
import lumune.android.core.Json
import lumune.android.core.Lamp
import lumune.android.core.Net
import lumune.android.core.Saved
import lumune.android.core.Store

/** Gerçek ampul gibi JSON konuşan sahte lamba. */
class FakeLamp(val ip: String = "127.0.0.1", port: Int = 0, vararg state: Pair<String, String>) : AutoCloseable {
    val state = java.util.concurrent.ConcurrentHashMap(mapOf("power" to "on", "bright" to "29", "color_mode" to "2", "ct" to "4000", "rgb" to "255",
        "hue" to "240", "sat" to "100", "music_on" to "0", "name" to "",
        "flowing" to "0", "flow_params" to "0,1,3000,1,255,50") + state)   // eski akışın dizisi durunca da kalır
    val heard = CopyOnWriteArrayList<Pair<String, List<Any?>>>()
    val times = CopyOnWriteArrayList<Long>()
    private val conns = CopyOnWriteArrayList<Socket>()
    private val server = ServerSocket(port, 50, InetAddress.getByName(ip))
    val port = server.localPort

    init { thread(isDaemon = true) { try { while (true) serve(server.accept()) } catch (e: IOException) { } } }

    fun orders(vararg names: String) = heard.filter { it.first in names }
    fun tell(vararg changed: Pair<String, Any>) {   // başka bir uygulama lambayı değiştirdi
        for ((k, v) in changed) state[k] = v.toString()
        say("""{"method":"props","params":${Json.write(changed.toMap())}}""")
    }
    fun cut() { conns.forEach { it.close() }; conns.clear() }
    private fun say(text: String) = conns.forEach { runCatching { it.getOutputStream().write((text + "\r\n").toByteArray()) } }

    private fun serve(conn: Socket) = thread(isDaemon = true) {
        conns += conn
        try {
            conn.getInputStream().bufferedReader().forEachLine { line ->
                val m = Json.read(line) as Map<*, *>
                val method = m["method"] as String
                val p = m["params"] as List<*>
                heard += method to p
                times += System.nanoTime() / 1_000_000
                val answer = apply(method, p)
                if (method != "get_prop") say("""{"method":"props","params":{"power":"${state["power"]}","bright":${state["bright"]},"flowing":${state["flowing"]},"flow_params":"${state["flow_params"]}"}}""")
                conn.getOutputStream().write((Json.write(mapOf("id" to (m["id"] as Double).toInt()) + answer) + "\r\n").toByteArray())
            }
        } catch (e: IOException) {
        }
    }

    private fun n(v: Any?) = (v as Double).toInt().toString()
    private fun apply(method: String, p: List<*>): Map<String, Any> {
        if (method == "get_prop") return mapOf("result" to p.map { state[it] ?: "" })
        if (method == "set_music") state["music_on"] = n(p[0])
        if (state["power"] == "off" && method !in listOf("set_power", "set_scene", "set_music")) return mapOf("error" to mapOf("code" to -1, "message" to "client quota or state error"))
        if (method in listOf("set_rgb", "set_ct_abx", "set_bright", "stop_cf", "set_scene")) state["flowing"] = "0"   // elle verilen her ışık akışı durdurur
        if (method == "start_cf" || method == "set_scene" && p[0] == "cf") {
            state += mapOf("power" to "on", "flowing" to "1", "flow_params" to (p.drop(p.size - 3).joinToString(",") { if (it is String) it else n(it) }).take(255))
            return mapOf("result" to listOf("ok"))
        }
        when (method) {
            "set_power" -> state["power"] = p[0] as String
            "set_rgb" -> state += mapOf("rgb" to n(p[0]), "color_mode" to "1")
            "set_ct_abx" -> state += mapOf("ct" to n(p[0]), "color_mode" to "2")
            "set_bright" -> state["bright"] = n(p[0])
            "set_scene" -> state += mapOf("power" to "on", "bright" to n(p[2])) + if (p[0] == "ct") mapOf("ct" to n(p[1]), "color_mode" to "2") else mapOf("rgb" to n(p[1]), "color_mode" to "1")
        }
        return mapOf("result" to listOf("ok"))
    }

    override fun close() { server.close(); cut() }
}

/** Bağlanınca hep aynı şeyi söyleyen, Yeelight olmayan ya da bozuk aygıt. */
class Stranger(private val answer: ByteArray, private val times: Int = 1, val ip: String = "127.0.0.1", port: Int = 0) : AutoCloseable {
    private val server = ServerSocket(port, 50, InetAddress.getByName(ip))
    val port = server.localPort
    init {
        thread(isDaemon = true) {
            try {
                while (true) server.accept().let { conn ->
                    thread(isDaemon = true) { try { conn.use { repeat(times) { conn.getOutputStream().write(answer) }; conn.getInputStream().readBytes() } } catch (e: IOException) { } }
                }
            } catch (e: IOException) { }
        }
    }
    override fun close() = server.close()
}

class Loopback(address: String? = "127.0.0.1") : Net {
    override var mine: Inet4Address? = address?.let { InetAddress.getByName(it) as Inet4Address }
    override fun bind(socket: Socket) { if (mine == null) throw IOException("ağ yok") }
    override fun bind(socket: DatagramSocket) {}
}

class Memory(var saved: Saved = Saved()) : Store {
    override fun load() = saved
    override fun save(saved: Saved) { this.saved = saved }
}

fun lampAt(fake: FakeLamp, id: String = "") = Lamp(fake.ip, id = id)

/** Koşul sağlanana kadar bekler; sağlanmazsa testi durdurur. */
fun until(what: String, seconds: Double = 6.0, check: () -> Boolean) {
    val end = System.nanoTime() + (seconds * 1e9).toLong()
    while (!check()) {
        if (System.nanoTime() > end) throw AssertionError("olmadı: $what")
        Thread.sleep(5)
    }
}
