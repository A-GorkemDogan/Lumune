package lumune.android.core

import java.io.IOException
import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.InetAddress
import java.net.InetSocketAddress
import java.nio.channels.SelectionKey
import java.nio.channels.Selector
import java.nio.channels.SocketChannel
import java.util.concurrent.Callable
import java.util.concurrent.Executors

/** Ev ağında bulunan bir ampul. id: adresi değişse de aynı ampulü tanımak için, Yeelight'ın verdiği kimlik. */
data class Lamp(val ip: String, val name: String = "", val model: String = "", val color: Boolean = true, val id: String = "")

/** Ev ağındaki bütün Yeelight ampulleri. Kimi ampul Yeelight'ın kendi aramasına cevap vermez, o yüzden ağ ayrıca taranır. */
class Search(private val net: Net, private val port: Int = PORT) {

    fun run(): List<Lamp> {
        val mine = net.mine?.hostAddress ?: return emptyList()
        if (!Home.has(mine)) return emptyList()   // telefon doğrudan internette: komşu adresler ev değildir
        val pool = Executors.newFixedThreadPool(8) { Thread(it, "lumune-search").apply { isDaemon = true } }
        try {
            val asked = pool.submit(Callable { ask() })
            val open = scan(mine.substringBeforeLast('.'))
            val answers = asked.get()
            return (open + answers.keys).distinct()
                .map { ip -> pool.submit(Callable { describe(ip, answers[ip].orEmpty()) }) }
                .mapNotNull { runCatching { it.get() }.getOrNull() }
                .sortedBy { lamp -> lamp.ip.substringAfterLast('.').toInt() }
        } finally {
            pool.shutdownNow()
        }
    }

    /** Bu adresteki ampul; Yeelight değilse ya da cevap vermiyorsa null. */
    fun describe(ip: String, said: Map<String, String> = emptyMap()): Lamp? = try {
        val (power, rgb, name) = Wire(net, ip, port).use { it.ask("get_prop", "power", "rgb", "name") }.also { if (it.size < 3) return null }
        if (power != "on" && power != "off") null else Lamp(
            ip = ip,
            name = tidy(name).ifEmpty { tidy(said["name"].orEmpty()) },
            model = tidy(said["model"].orEmpty()),
            color = said["support"]?.split(" ")?.contains("set_rgb") ?: rgb.isNotEmpty(),
            id = said["id"].orEmpty().takeIf { it.length in 3..40 && it.all { c -> c.isLetterOrDigit() } }.orEmpty(),
        )
    } catch (e: IOException) {
        null
    }

    /** Yeelight'ın kendi araması: cevap verenlerin {adres: başlıklar} sözlüğü. */
    private fun ask(): Map<String, Map<String, String>> {
        val found = HashMap<String, Map<String, String>>()
        try {
            DatagramSocket(null as java.net.SocketAddress?).use { socket ->
                net.bind(socket)
                socket.bind(InetSocketAddress(net.mine, 0))
                val group = InetAddress.getByAddress(byteArrayOf(239.toByte(), 255.toByte(), 255.toByte(), 250.toByte()))
                val text = "M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1982\r\nMAN: \"ssdp:discover\"\r\nST: wifi_bulb\r\n\r\n".toByteArray()
                val packet = DatagramPacket(ByteArray(4096), 4096)
                repeat(3) {   // kablosuz ağda çoklu yayın kolay kaybolur
                    socket.send(DatagramPacket(text, text.size, group, 1982))
                    val end = System.nanoTime() + 700_000_000
                    while (found.size < 64) {
                        socket.soTimeout = ((end - System.nanoTime()) / 1_000_000).toInt().takeIf { it > 0 } ?: break
                        try { socket.receive(packet) } catch (e: java.net.SocketTimeoutException) { break }
                        val ip = packet.address.hostAddress ?: continue
                        if (Home.has(ip)) found[ip] = headers(String(packet.data, 0, packet.length))
                        packet.length = 4096
                    }
                }
            }
        } catch (e: Exception) {   // ağ yok ya da çoklu yayına kapalı: tarama yine de bulabilir
        }
        return found
    }

    private fun headers(text: String) = text.lineSequence().filter { ':' in it }
        .associate { it.substringBefore(':').trim().lowercase() to it.substringAfter(':').trim() }

    /** Ağdaki 254 adresten ampulün kapısı açık olanlar. Aynı anda en çok 85 deneme: kablosuz ağ boğulmasın. */
    private fun scan(prefix: String): List<String> = (1..254).map { "$prefix.$it" }.filter { it != net.mine?.hostAddress }
        .chunked(85).flatMap(::knock)

    private fun knock(ips: List<String>): List<String> {
        val open = ArrayList<String>()
        val channels = ArrayList<SocketChannel>()
        try {
            Selector.open().use { selector ->
                for (ip in ips) try {
                    val channel = SocketChannel.open().also(channels::add)
                    channel.configureBlocking(false)
                    net.bind(channel.socket())
                    if (channel.connect(InetSocketAddress(Home.address(ip), port))) open += ip
                    else channel.register(selector, SelectionKey.OP_CONNECT, ip)
                } catch (e: IOException) {
                }
                val end = System.nanoTime() + 1_100_000_000
                while (selector.keys().any { it.isValid }) {
                    val left = (end - System.nanoTime()) / 1_000_000
                    if (left <= 0) break
                    selector.select(left)
                    for (key in selector.selectedKeys()) {
                        try { if ((key.channel() as SocketChannel).finishConnect()) open += key.attachment() as String } catch (e: IOException) { }
                        key.cancel()
                    }
                    selector.selectedKeys().clear()
                }
            }
        } catch (e: Exception) {
        } finally {
            channels.forEach { runCatching { it.close() } }
        }
        return open
    }

    companion object {
        /** Aygıttan gelen yazı ekrana çıkacak: tek satır, kısa, görünmez işaretsiz. */
        fun tidy(text: String) = text.filter { !it.isISOControl() && it.category != CharCategory.FORMAT }.split(Regex("\\s+")).filter { it.isNotEmpty() }.joinToString(" ").take(60)
    }
}
