package lumune.android

import android.graphics.Color
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import lumune.android.core.*
import lumune.android.ui.Screen
import lumune.android.ui.Wishes

/** Yalnız deneme derlemesinde: istenen hâli lambasız gösterir. adb shell am start -n lumune.android/.Showcase --es step CHOOSE */
class Showcase : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge(SystemBarStyle.dark(Color.TRANSPARENT), SystemBarStyle.dark(Color.TRANSPARENT))
        val lamps = listOf(Lamp("192.168.1.24", "Salon"), Lamp("192.168.1.31", model = "strip1"), Lamp("192.168.1.40", color = false))
        fun text(name: String) = intent.getStringExtra(name)
        var view by mutableStateOf(View(
            step = text("step")?.let(Step::valueOf), trouble = text("trouble")?.let(Trouble::valueOf), link = LinkState.valueOf(text("link") ?: "CONNECTED"),
            on = text("on")?.toBoolean() ?: true.takeIf { text("link") == null }, lamp = lamps[0].takeIf { text("lamp") != "no" }, lamps = lamps.takeIf { text("lamps") != "no" }.orEmpty(),
            look = Look(white = text("white") == "yes", hue = intent.getFloatExtra("hue", 0.08f).toDouble(),
                        flowing = text("flow") != null, flow = Flow(Flow.PALETTES[(text("flow") ?: "0").toInt()], text("pace")?.toDouble() ?: 8.0)),
            sets = text("sets")?.split(",")?.foldIndexed(Sets()) { i, sets, name -> sets.keep(name, Flow().tune(i % 4, Tint((0.1 + i * 0.17) % 1, 0.9)).withSpeed(0.6)) } ?: Sets(),
        ))
        fun play() { view = view.copy(play = if (view.look.flowing) view.look.flow.steps(60).let { Player(Flow.encode(it), it, clock()) } else null) }
        play()
        setContent {
            Screen(view, text("still") != "yes", Wishes({ view = view.copy(on = view.on != true) }, { look, _ -> view = view.copy(look = look); play() }, { view = view.copy(lamp = it) }, {}, { view = view.copy(step = null) }, { i ->
                val own = view.sets.own.getOrNull(i - 4)
                view = view.copy(look = view.look.copy(flow = own?.flow ?: view.look.flow.copy(colors = Flow.PALETTES[i])), sets = view.sets.copy(base = own?.name.orEmpty())); play()
            }, { view = view.copy(sets = view.sets.keep(it, view.look.flow)) }, { view = view.copy(sets = view.sets.drop(view.look.flow)) }, ({}).takeIf { text("tile") == "yes" }))
        }
    }
}
