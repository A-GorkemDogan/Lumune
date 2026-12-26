package lumune.android

import android.Manifest
import android.animation.ValueAnimator
import android.app.Application
import android.app.StatusBarManager
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Color
import android.graphics.drawable.Icon
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.PowerManager
import android.provider.Settings
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.viewModels
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.core.content.edit
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import lumune.android.core.*
import lumune.android.ui.Screen
import lumune.android.ui.Wishes

/** Ev ağı izni Android 17 ile geldi; daha eskisinde istenmez. */
private const val HOME_PERMISSION = Manifest.permission.ACCESS_LOCAL_NETWORK

fun Context.homeAllowed() = Build.VERSION.SDK_INT < 37 || checkSelfPermission(HOME_PERMISSION) == PackageManager.PERMISSION_GRANTED

/** Ekran döndüğünde ya da dil değiştiğinde lamba bağlantısı yaşasın diye uygulamanın aklı burada durur. */
class Keeper(private val app: Application) : AndroidViewModel(app) {
    private val net = HomeNet(app) { remote.netChanged() }
    val remote: Remote by lazy { Remote(net, Shelf(app), allowed = ::allowed) }
    fun allowed() = app.homeAllowed()
    override fun onCleared() { remote.stop(); net.close() }
}

/** Telefonda saklananlar: seçili ampul, son ışık, kullanıcının akışları, karşılamanın bittiği ve paneldeki düğmenin eklendiği. Başka hiçbir şey yazılmaz. */
class Shelf(app: Application) : Store {
    private val box = app.getSharedPreferences("lumune", 0)

    /** Bildirim panelinde düğmesi var mı? */
    var tile: Boolean
        get() = try { box.getBoolean("tile", false) } catch (e: ClassCastException) { false }
        set(value) = box.edit { putBoolean("tile", value) }

    override fun load(): Saved = try {
        fun part(name: String, or: Double) = box.getFloat(name, or.toFloat()).toDouble().let { if (it.isNaN()) or else it.coerceIn(0.0, 1.0) }
        val plain = Look()
        Saved(
            welcomed = box.getBoolean("welcomed", false),
            lamp = box.getString("ip", null)?.takeIf(Home::has)?.let { Lamp(it, box.getString("name", "")!!, box.getString("model", "")!!, true, box.getString("id", "")!!) },
            look = Look(box.getBoolean("white", plain.white), part("hue", plain.hue), part("sat", plain.sat), part("cool", plain.cool), box.getInt("bright", plain.bright).coerceIn(1, 100),
                        box.getBoolean("flowing", false), Flow(Flow.read(box.getString("colors", null)) ?: Flow.PALETTES[0], box.getFloat("pace", 8f).toDouble().let { if (it.isNaN()) 8.0 else it.coerceIn(Flow.FASTEST, Flow.SLOWEST) })),
            play = box.getString("play", null)?.let { said -> Flow.decode(said)?.let { Player(said, it.steps, box.getLong("played", 0)) } },
            sets = Sets.of(box.getString("sets", "")!!, box.getString("set", "")!!),
        )
    } catch (e: ClassCastException) {
        Saved()
    }

    override fun save(saved: Saved) = box.edit {
        putBoolean("welcomed", saved.welcomed)
        saved.lamp?.let { putString("ip", it.ip); putString("name", it.name); putString("model", it.model); putString("id", it.id) }
        saved.look.let { putBoolean("white", it.white); putFloat("hue", it.hue.toFloat()); putFloat("sat", it.sat.toFloat()); putFloat("cool", it.cool.toFloat()); putInt("bright", it.bright)
                          putBoolean("flowing", it.flowing); putFloat("pace", it.flow.pace.toFloat()); putString("colors", Flow.write(it.flow.colors)) }
        putString("sets", saved.sets.text())
        putString("set", saved.sets.base)
        putString("play", saved.play?.params)
        putLong("played", saved.play?.started ?: 0)
    }
}

class MainActivity : ComponentActivity() {
    private val keeper by viewModels<Keeper>()
    private var motion by mutableStateOf(true)
    private var addable by mutableStateOf(false)   // paneldeki düğme buradan eklenebilir mi
    private val shelf by lazy { Shelf(application) }
    private var waiting: (() -> Unit)? = null    // izin verilince yapılacak iş
    private var asked = 0L

    private val question = registerForActivityResult(ActivityResultContracts.RequestPermission()) { given ->
        val then = waiting
        waiting = null
        if (given) then?.invoke()
        else {
            keeper.remote.denied()
            // Android artık sormuyorsa izin ancak ayarlardan açılır; kullanıcı istediği için oraya götür.
            if (System.nanoTime() - asked < 400_000_000 && !shouldShowRequestPermissionRationale(HOME_PERMISSION))
                startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", packageName, null)))
        }
    }

    /** Ağ gerektiren her istek buradan geçer: izin yoksa önce sorulur. */
    private fun home(then: () -> Unit) {
        if (keeper.allowed()) return then()
        waiting = then
        asked = System.nanoTime()
        question.launch(HOME_PERMISSION)
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge(SystemBarStyle.dark(Color.TRANSPARENT), SystemBarStyle.dark(Color.TRANSPARENT))
        val remote = keeper.remote
        setContent {
            val view by remote.view.collectAsStateWithLifecycle()
            Screen(view, motion, Wishes(
                tap = { if (remote.view.value.step == Step.DONE) remote.tap() else home(remote::tap) },
                edit = remote::edit, choose = { home { remote.choose(it) } }, seek = { home(remote::seek) }, finish = remote::finish,
                pick = remote::pick, name = remote::name, drop = remote::drop, tile = if (addable) ::addTile else null,
            ))
        }
    }

    /** Düğmeyi bildirim paneline eklemeyi teklif eder; soruyu Android sorar. Daha eski Android'de kullanıcı panelden kendi ekler. */
    private fun addTile() {
        if (Build.VERSION.SDK_INT < 33) return
        val began = System.nanoTime()
        getSystemService(StatusBarManager::class.java)?.requestAddTileService(ComponentName(this, LampTile::class.java), getString(R.string.app_name),
            Icon.createWithResource(this, R.drawable.tile), mainExecutor) { said ->
            if (said == StatusBarManager.TILE_ADD_REQUEST_RESULT_TILE_ADDED || said == StatusBarManager.TILE_ADD_REQUEST_RESULT_TILE_ALREADY_ADDED) shelf.tile = true
            addable = !shelf.tile && System.nanoTime() - began > 400_000_000   // Android artık sormuyorsa düğme boşuna durmasın
        }
    }

    override fun onWindowFocusChanged(hasFocus: Boolean) {   // panel kapanınca da gelir
        super.onWindowFocusChanged(hasFocus)
        if (hasFocus) addable = Build.VERSION.SDK_INT >= 33 && !shelf.tile
    }

    override fun onStart() {
        super.onStart()
        // Telefonda animasyonlar kapalıysa ya da pil tasarrufu açıksa ay kıpırdamaz.
        motion = ValueAnimator.areAnimatorsEnabled() && getSystemService(PowerManager::class.java)?.isPowerSaveMode != true
        keeper.remote.start()
    }

    override fun onStop() {
        keeper.remote.stop()
        super.onStop()
    }
}
