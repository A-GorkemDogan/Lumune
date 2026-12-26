package lumune.android.core

import java.io.Closeable
import java.io.IOException
import java.io.InputStream
import java.net.DatagramSocket
import java.net.Inet4Address
import java.net.Socket

const val PORT = 55443

/** Evin kablosuz ağı. Android'deki hâli bütün bağlantıları bu ağa sabitler; testlerde bilgisayarın kendisidir. */
interface Net {
    /** Telefonun bu ağdaki adresi; ağ yoksa null. */
    val mine: Inet4Address?

    /** Bu ağa bağlı, henüz hiçbir yere bağlanmamış soketler. */
    fun bind(socket: Socket)
    fun bind(socket: DatagramSocket)
}

object Home {
    /** Ev ağının adresi mi? Lumune bunların dışına hiç bağlanmaz: internete ne bir şey sorar ne yollar. */
    fun has(ip: String): Boolean {
        val n = ip.split(".").map { part -> part.takeIf { it.length in 1..3 && it.all { c -> c in '0'..'9' } }?.toInt() ?: return false }
        if (n.size != 4 || n.any { it > 255 }) return false
        return n[0] == 10 || n[0] == 127 || n[0] == 172 && n[1] in 16..31 || n[0] == 192 && n[1] == 168 || n[0] == 169 && n[1] == 254
    }

    /** Adresi isim sorgusu yapmadan çevirir. */
    fun address(ip: String): Inet4Address {
        if (!has(ip)) throw IOException("bu adres ev ağında değil")
        return java.net.InetAddress.getByAddress(ip.split(".").map { it.toInt().toByte() }.toByteArray()) as Inet4Address
    }
}

/** Lambayla konuşulan bağlantı: her satır bir JSON mesajı. */
class Wire(net: Net, ip: String, port: Int = PORT, timeout: Int = 3000) : Closeable {
    private val socket = Socket()
    private val input: InputStream
    private var lastId = 0
    private val buffer = ByteArray(4096)
    private val line = java.io.ByteArrayOutputStream()
    private var from = 0
    private var to = 0

    init {
        try {
            val address = Home.address(ip)
            net.bind(socket)
            socket.connect(java.net.InetSocketAddress(address, port), timeout)
            socket.tcpNoDelay = true
            input = socket.getInputStream()
        } catch (e: Exception) {
            socket.close()
            throw e as? IOException ?: IOException(e)   // izin yoksa Android başka türden hata da atabilir
        }
    }

    fun send(method: String, vararg params: Any): Int {
        val id = ++lastId
        socket.getOutputStream().write((Json.write(mapOf("id" to id, "method" to method, "params" to params.toList())) + "\r\n").toByteArray())
        return id
    }

    /** Sıradaki mesajı bekler. timeout 0 ise süresiz. */
    fun next(timeout: Int = 0): Map<*, *> {
        val end = System.nanoTime() + timeout * 1_000_000L
        while (true) {
            while (from < to) {
                val b = buffer[from++]
                if (b == '\n'.code.toByte()) {
                    val text = line.toString("UTF-8")
                    line.reset()
                    if (text.isBlank()) continue
                    val said = try { Json.read(text) } catch (e: JsonError) { throw IOException(e) }
                    return said as? Map<*, *> ?: throw IOException("anlaşılmayan cevap")   // 55443'ü dinleyen her aygıt Yeelight değildir
                }
                line.write(b.toInt())
                if (line.size() > LONGEST) throw IOException("anlaşılmayan cevap")   // bozuk bir aygıt belleği dolduramasın
            }
            socket.soTimeout = if (timeout == 0) 0 else ((end - System.nanoTime()) / 1_000_000).toInt().coerceAtLeast(1)
            from = 0
            to = maxOf(input.read(buffer).also { if (it < 0) throw IOException("ampul bağlantıyı kapattı") }, 0)
            if (timeout != 0 && System.nanoTime() > end) throw java.net.SocketTimeoutException()
        }
    }

    /** Sorar ve cevabını bekler; hata cevabı ya da beklenmedik biçim IOException olur. */
    fun ask(method: String, vararg params: Any, timeout: Int = 3000): List<String> {
        val id = send(method, *params)
        val end = System.nanoTime() + timeout * 1_000_000L
        while (true) {
            val said = next(((end - System.nanoTime()) / 1_000_000).toInt().coerceAtLeast(1))
            if (idOf(said) == id) return result(said) ?: throw IOException("beklenmeyen cevap")
        }
    }

    override fun close() = socket.close()

    companion object {
        const val LONGEST = 65536
        fun idOf(said: Map<*, *>) = (said["id"] as? Double)?.toInt()
        fun result(said: Map<*, *>) = (said["result"] as? List<*>)?.map(::plain)

        /** Sayı da gelse yazı da gelse aynı yazıya çevirir: 60.0 -> "60". */
        fun plain(value: Any?): String = when (value) {
            is Double -> if (value % 1 == 0.0 && kotlin.math.abs(value) < 1e15) value.toLong().toString() else value.toString()
            is String -> value
            else -> ""
        }
    }
}
