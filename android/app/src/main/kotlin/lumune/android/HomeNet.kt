package lumune.android

import android.content.Context
import android.net.ConnectivityManager
import android.net.LinkProperties
import android.net.Network
import android.net.NetworkCapabilities
import android.net.NetworkRequest
import java.io.IOException
import java.net.DatagramSocket
import java.net.Inet4Address
import java.net.Socket
import java.util.concurrent.ConcurrentHashMap
import lumune.android.core.Home
import lumune.android.core.Net

/** Telefonun kablosuz ağı. Bütün bağlantılar bu ağa sabitlenir: hiçbiri mobil veriden ya da VPN'den dışarı çıkamaz. */
class HomeNet(context: Context, private val onChange: () -> Unit) : Net {
    private val manager = context.getSystemService(ConnectivityManager::class.java)
    private val home = ConcurrentHashMap<Network, Boolean>()
    private val addresses = ConcurrentHashMap<Network, Inet4Address>()
    private val opened = System.nanoTime()

    private val watcher = object : ConnectivityManager.NetworkCallback() {
        override fun onCapabilitiesChanged(network: Network, can: NetworkCapabilities) = tell {
            home[network] = can.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) || can.hasTransport(NetworkCapabilities.TRANSPORT_ETHERNET)
        }

        override fun onLinkPropertiesChanged(network: Network, link: LinkProperties) = tell {
            val address = link.linkAddresses.map { it.address }.filterIsInstance<Inet4Address>().find { Home.has(it.hostAddress.orEmpty()) }
            if (address != null) addresses[network] = address else addresses.remove(network)
        }

        override fun onLost(network: Network) = tell { home.remove(network); addresses.remove(network) }

        private fun tell(change: () -> Unit) {
            val before = here?.second
            change()
            if (here?.second != before) onChange()
        }
    }

    init { manager.registerNetworkCallback(NetworkRequest.Builder().build(), watcher) }

    private val here: Pair<Network, Inet4Address>? get() = addresses.entries.find { home[it.key] == true }?.toPair()

    override val mine: Inet4Address? get() = here?.second

    private fun network(): Network {
        while (here == null && System.nanoTime() - opened < 1_500_000_000) Thread.sleep(20)   // açılışta ağın bildirilmesi bir an sürer
        return here?.first ?: throw IOException("kablosuz ağ yok")
    }

    override fun bind(socket: Socket) = network().bindSocket(socket)
    override fun bind(socket: DatagramSocket) = network().bindSocket(socket)

    fun close() = manager.unregisterNetworkCallback(watcher)
}
