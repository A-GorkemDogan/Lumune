package lumune.android

import android.annotation.SuppressLint
import android.app.PendingIntent
import android.content.Intent
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.service.quicksettings.Tile
import android.service.quicksettings.TileService
import java.util.concurrent.Executors
import lumune.android.core.Switch

/** Bildirim panelindeki düğme: uygulamayı açmadan yakar, söndürür. Yalnızca panel açıkken lambayla konuşur. */
class LampTile : TileService() {
    private val main = Handler(Looper.getMainLooper())
    private val work = Executors.newSingleThreadExecutor { Thread(it, "lumune-tile").apply { isDaemon = true } }
    private val shelf by lazy { Shelf(application) }
    private var net: HomeNet? = null          // yalnız work içinde
    private var on: Boolean? = null           // lambanın söylediği; panel her açılınca yeniden sorulur
    private var shown: Pair<Boolean, Int?>? = null
    private var turn = 0                      // kaçıncı istek: eskisinin cevabı yenisini ezmesin

    override fun onTileAdded() { shelf.tile = true }
    override fun onTileRemoved() { shelf.tile = false }

    override fun onStartListening() {
        on = null
        shown = null
        if (shelf.load().lamp == null || !homeAllowed()) return show(false, null)
        ask(false)
    }

    override fun onStopListening() {
        turn++
        work.execute { net?.close(); net = null }
    }

    override fun onDestroy() {
        work.shutdown()
        super.onDestroy()
    }

    override fun onClick() {
        if (shelf.load().lamp == null || !homeAllowed()) return openApp()
        ask(true)
        on = on?.not()?.also { show(it, if (it) R.string.on else R.string.off) } ?: null.also { show(false, R.string.connecting) }   // beklemeden göster
    }

    private fun ask(flip: Boolean) {
        val mine = ++turn
        val seen = on
        work.execute {
            val saved = shelf.load()
            val lamp = saved.lamp ?: return@execute
            val switch = Switch(net ?: HomeNet(this) { }.also { net = it })
            val answer = if (flip) switch.flip(lamp, seen) else switch.read(lamp)
            if (answer != null && answer.lamp.ip != lamp.ip) shelf.save(saved.copy(lamp = answer.lamp.copy(name = answer.lamp.name.ifEmpty { lamp.name })))
            main.post {
                if (mine != turn) return@post
                on = answer?.on
                show(on == true, when (on) { true -> R.string.on; false -> R.string.off; null -> R.string.unreachable })
            }
        }
    }

    private fun show(lit: Boolean, note: Int?) {
        if (shown == lit to note) return
        shown = lit to note
        qsTile?.run {
            state = if (lit) Tile.STATE_ACTIVE else Tile.STATE_INACTIVE
            if (Build.VERSION.SDK_INT >= 29) subtitle = note?.let(::getString)
            updateTile()
            if (Build.VERSION.SDK_INT < 28) main.postDelayed({ qsTile?.updateTile() }, 400)   // Android 8 düğmeyi hep bir haber geriden boyuyor
        }
    }

    /** Ampul seçilmemişse ya da izin yoksa yapılacak iş uygulamadadır. */
    @SuppressLint("StartActivityAndCollapseDeprecated")
    private fun openApp() = unlockAndRun {
        val app = Intent(this, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        if (Build.VERSION.SDK_INT >= 34) startActivityAndCollapse(PendingIntent.getActivity(this, 0, app, PendingIntent.FLAG_IMMUTABLE))
        else @Suppress("DEPRECATION") startActivityAndCollapse(app)
    }
}
