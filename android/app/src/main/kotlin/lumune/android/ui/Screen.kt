package lumune.android.ui

import androidx.compose.animation.*
import androidx.compose.animation.core.*
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.res.stringArrayResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.min
import androidx.compose.ui.unit.sp
import androidx.compose.ui.util.lerp
import androidx.compose.ui.viewinterop.AndroidView
import kotlin.math.hypot
import kotlin.math.roundToInt
import kotlinx.coroutines.delay
import lumune.android.R
import lumune.android.core.*

/** Arayüzün isteyebileceği her şey. */
class Wishes(
    val tap: () -> Unit, val edit: (Look, Boolean) -> Unit, val choose: (Lamp) -> Unit, val seek: () -> Unit, val finish: () -> Unit,
    val pick: (Int) -> Unit, val name: (String) -> Unit, val drop: () -> Unit,   // akış takımları: seç, adıyla sakla, sil
    val tile: (() -> Unit)?,       // bildirim paneline düğme ekle; eklenmişse ya da eklenemiyorsa null
)

/** Klavye açılınca sayfa, adın yazıldığı satır klavyenin üstünde kalacak kadar yukarı kayar. */
@Composable
fun Screen(view: View, motion: Boolean, wish: Wishes) {
    val keys = WindowInsets.ime
    val under = remember { mutableIntStateOf(0) }            // o satırın altında kalan yer
    Box(Modifier.fillMaxSize().offset { IntOffset(0, -(keys.getBottom(this) - under.intValue).coerceAtLeast(0)) }) { Page(view, motion, wish, under) }
}

@Composable
private fun Page(view: View, motion: Boolean, wish: Wishes, under: MutableIntState) = BoxWithConstraints(Modifier.fillMaxSize()) {
    val hello = view.step != null
    val lit = view.link == LinkState.CONNECTED && view.on == true
    val connecting = view.lamp != null && (view.link == LinkState.CONNECTING || view.link == LinkState.NONE) || view.searching && view.link != LinkState.CONNECTED

    // --- yerleşim ---
    val edges = WindowInsets.systemBars.union(WindowInsets.displayCutout).asPaddingValues()
    val side = LocalLayoutDirection.current
    val top = edges.calculateTopPadding()
    val bottom = edges.calculateBottomPadding()
    val left = edges.calculateLeftPadding(side)
    val right = edges.calculateRightPadding(side)
    val wide = maxWidth > maxHeight * 1.05f
    val room = maxHeight - top - bottom
    val tight = !wide && room < 600.dp                        // kısa telefon: aya yer kalsın
    val sheet = if (wide) min(340.dp, room) else if (tight) 308.dp else 324.dp      // sekmeler ve en uzun sayfa: akış
    val panelWidth = if (wide) min((maxWidth - left - right) * 0.42f, 400.dp) else min(maxWidth - left - right - 60.dp, 420.dp)
    val panelX = if (wide) maxWidth - right - panelWidth - min(maxWidth * 0.06f, 80.dp) else (maxWidth - panelWidth) / 2
    val panelY = if (wide) top + max0((room - sheet) / 2) else maxHeight - bottom - sheet - min(room * 0.05f, 48.dp)
    with(LocalDensity.current) { (maxHeight - panelY - 136.dp - 60.dp * (fontScale - 1).coerceAtLeast(0f)).roundToPx() }.let { SideEffect { under.intValue = it } }
    val sky = panelY - top - 56.dp                           // portrede adla sekmeler arasında kalan yer
    val rest = if (wide) min(min(room * 0.34f, (panelX - left) * 0.36f), 260.dp) else min(min(maxWidth * 0.345f, sky / 2 - 34.dp), 260.dp)
    val homeX = if (wide) left + (panelX - left) / 2 else maxWidth / 2
    val homeY = if (wide) top + room / 2 + 8.dp else top + 56.dp + sky / 2 - 6.dp

    // --- ilk açılış: ay ortada durur, karşılar; bitince yerine süzülür, kontroller belirir ---
    fun <T> ease(ms: Int) = if (motion) tween<T>(ms, easing = EaseInOutCubic) else snap()
    val calm by animateFloatAsState(if (hello) 1f else 0f, ease(1500))
    val rise by animateFloatAsState(if (view.step == Step.CHOOSE || view.step == Step.FAIL) 1f else 0f, ease(900))
    val intro = remember { Animatable(if (motion) 0f else 1f) }
    val greet = remember { Animatable(if (motion) 0f else 1f) }
    LaunchedEffect(Unit) { intro.animateTo(1f, tween(1500, easing = EaseInOutCubic)) }
    LaunchedEffect(Unit) { greet.animateTo(1f, tween(3000, easing = LinearEasing)) }
    val greeted = min(maxWidth * 0.39f, room * 0.30f)
    val moonX = mix(homeX, maxWidth / 2, calm)
    val moonY = mix(homeY, top + room * (0.47f - 0.13f * rise), calm)
    val moonR = mix(rest, greeted * (1 - 0.16f * rise), calm)
    val clear = (1 - 2 * calm).coerceIn(0f, 1f) * ((intro.value - 0.55f) / 0.45f).coerceIn(0f, 1f)

    // --- ay: lambanın işareti halkanın kendisidir ---
    val asleep = !hello && view.link == LinkState.CONNECTED && view.on == false
    // Akarken renk durmadan değişir: yalnızca çizilirken okunur, sayfa baştan kurulmaz.
    val light = remember { Animatable(if (lit) view.look.tone.color() else Theme.moon) }
    var place by remember { mutableFloatStateOf(-1f) }
    var depth by remember { mutableFloatStateOf(1f) }        // geçerken ne kadar kısık
    val play = view.play.takeIf { lit && view.look.flowing }
    val tone = if (lit) view.look.tone.color() else Theme.moon
    LaunchedEffect(play, if (play == null) tone else null, motion) {
        if (play == null) { place = -1f; depth = 1f; light.animateTo(tone, spring(stiffness = if (lit) 260f else 60f)) }
        else while (true) {
            val now = play.at(clock())
            place = now.place.toFloat()
            depth = lerp(depth, (now.bright / view.look.bright).toFloat().coerceIn(0f, 1f), if (motion) 0.3f else 1f)
            light.snapTo(androidx.compose.ui.graphics.lerp(light.value, now.tone.color(), if (motion) 0.3f else 1f))
            delay(if (motion) 33 else 250)
        }
    }
    val energy by animateFloatAsState(if (view.step == Step.FAIL) 0f else if (lit) 1f else if (hello || connecting) 0.45f else 0f, ease(1100))
    val wake by animateFloatAsState(if (asleep) 0.26f else 1f, ease(1100))
    val level by animateFloatAsState(if (lit) view.look.bright / 100f else 0f, tween(400))
    var pressed by remember { mutableStateOf(false) }
    val press by animateFloatAsState(if (pressed) 0.96f else 1f, tween(260, easing = EaseOutCubic))
    val sky0 by produceState(Moon.phase(System.currentTimeMillis() / 1000.0)) { while (true) { delay(600_000); value = Moon.phase(System.currentTimeMillis() / 1000.0) } }
    val phase = when (view.step) {
        Step.HELLO, Step.DONE -> 1f
        Step.CHOOSE, Step.CONNECT -> 0.5f
        Step.SEARCH, Step.FAIL -> 0.24f
        null -> if (lit) sky0.toFloat() else if (connecting) 0.5f else if (asleep) 0f else 0.24f
    }
    val density = LocalDensity.current
    val context = LocalContext.current
    val fine = remember { canDrawHalo(context) }
    fun sight() = with(density) {
        Sight(moonX.toPx(), moonY.toPx(), moonR.toPx() * press, (if (hello) greeted else rest).toPx(), energy, level * depth, intro.value,
                phase, 0.26f + 0.05f * energy + 0.05f * calm, light.value.red * wake, light.value.green * wake, light.value.blue * wake, motion)
    }
    if (fine) AndroidView(::HaloView, Modifier.fillMaxSize().clearAndSetSemantics {}) { it.sight = sight() } else PlainMoon(::sight)

    Wordmark(Modifier.offset(if (wide) left + 28.dp else (maxWidth - 110.4.dp) / 2, top + 22.dp).alpha(clear))

    // --- halkanın içi: tek sözle durumu söyler, dokununca eylemi yapar ---
    val shake = LocalHapticFeedback.current
    val usable = when (view.step) { null -> !connecting; Step.HELLO, Step.FAIL, Step.DONE -> true; else -> false }
    val word = when (view.step) {
        Step.HELLO -> R.string.welcome
        Step.SEARCH -> R.string.searching
        Step.CHOOSE -> R.string.which
        Step.CONNECT -> R.string.connecting
        Step.DONE -> R.string.connected
        Step.FAIL -> R.string.try_again
        null -> when {
            view.link == LinkState.CONNECTED && view.on != null -> if (view.on) R.string.on else R.string.off
            view.searching -> R.string.searching
            view.lamp == null -> R.string.find
            view.link == LinkState.UNREACHABLE -> R.string.try_again
            else -> R.string.connecting
        }
    }
    val doubt = when (word) {   // yalnızca ekran okuyucu söyler
        R.string.on -> R.string.tap_off
        R.string.off -> R.string.tap_on
        else -> null
    }
    val act = {
        if (usable) { shake.performHapticFeedback(if (view.on == true) HapticFeedbackType.ToggleOff else HapticFeedbackType.ToggleOn); wish.tap() }
    }
    val doing by rememberUpdatedState(act)
    val spoken = stringResource(word)
    val spokenHint = doubt?.let { stringResource(it) }
    Box(Modifier.offset(moonX - moonR, moonY - moonR).size(moonR * 2)
        .alpha(if (calm > 0.5f) ((greet.value - 0.22f) / 0.26f).coerceIn(0f, 1f) * (2 * calm - 1) else clear)
        .semantics(mergeDescendants = true) {
            role = Role.Button
            contentDescription = listOfNotNull(spoken, spokenHint).joinToString(". ")
            liveRegion = LiveRegionMode.Polite
            if (usable) onClick { doing(); true } else disabled()
        }
        .pointerInput(usable) {
            if (usable) detectTapGestures(
                onPress = {
                    if (hypot(it.x - size.width / 2, it.y - size.height / 2) <= size.width / 2) { pressed = true; tryAwaitRelease(); pressed = false }
                },
                onTap = { if (hypot(it.x - size.width / 2, it.y - size.height / 2) <= size.width / 2) doing() })
        }, Alignment.Center) {
        AnimatedContent(word, transitionSpec = { fadeIn(tween(200, 90)) togetherWith fadeOut(tween(90)) using null }, contentAlignment = Alignment.Center,
            modifier = Modifier.clearAndSetSemantics {}) {
            val fit = (moonR / 142.dp).coerceIn(0.5f, 1.4f) / density.fontScale * density.fontScale.coerceAtMost(1.2f)
            val text = stringResource(it)
            Words(text, size = (if (text.length > 11) 34 else 42).sp * fit, weight = FontWeight.Light, lines = 1)
        }
    }

    // --- ilk açılışta ayın altı: o adımda söylenecek bir şey varsa o, seçilecek ampuller ve vazgeçme ---
    val note = if (!hello) null else if (view.step == Step.HELLO) R.string.ready else words(view.trouble)
    val listWidth = min(maxWidth - 56.dp, 360.dp)
    val underY = moonY + moonR + min(40.dp, room * 0.05f)
    Column(Modifier.offset((maxWidth - listWidth) / 2, underY).width(listWidth).heightIn(max = max0(maxHeight - bottom - underY)).verticalScroll(rememberScrollState()),
        horizontalAlignment = Alignment.CenterHorizontally) {
        AnimatedContent(note, transitionSpec = { fadeIn(tween(420)) togetherWith fadeOut(tween(200)) using null }) {
            if (it != null) Column(Modifier.alpha(if (it == R.string.ready) ((greet.value - 0.62f) / 0.26f).coerceIn(0f, 1f) else 1f)) {
                if (it == R.string.ready) Words(stringResource(R.string.tap_begin), Modifier.fillMaxWidth().padding(bottom = 6.dp), size = 17.sp, align = TextAlign.Center)
                Words(stringResource(it), Modifier.fillMaxWidth().semantics { liveRegion = LiveRegionMode.Polite }, if (it == R.string.ready) Theme.faint else Theme.text, align = TextAlign.Center)
            }
        }
        if (view.step == Step.CHOOSE) Column(Modifier.alpha(rise)) {
            view.lamps.forEach { lamp -> LampChoice(lamp, false, { Theme.moon }) { wish.choose(lamp) } }
        }
        if (view.step == Step.CHOOSE || view.step == Step.FAIL)
            RingButton(Glyph.NEXT, stringResource(R.string.not_now), { Theme.moon }, Modifier.padding(top = 14.dp).alpha(rise), soft = true, onClick = wish.finish)
    }

    // --- kontroller ---
    if (clear > 0f) {
        var lampPage by rememberSaveable { mutableStateOf(false) }
        LaunchedEffect(view.lamp == null && !view.searching) { if (view.lamp == null) lampPage = true }
        val ready = view.link == LinkState.CONNECTED && view.on != null
        Column(Modifier.offset(panelX, panelY + 18.dp * (1 - clear)).width(panelWidth).alpha(clear).height(maxHeight - bottom - panelY)
            .verticalScroll(rememberScrollState())) {
            Box(Modifier.fillMaxWidth(), if (wide) Alignment.CenterStart else Alignment.Center) {
                Tabs(listOf(stringResource(R.string.color), stringResource(R.string.white), stringResource(R.string.flow), stringResource(R.string.bulb)),
                    if (lampPage) 3 else kind(view.look), light::value, clear > 0.5f) { i ->
                    lampPage = i == 3
                    if (i < 3) wish.edit(view.look.copy(white = i == 1, flowing = i == 2), true)   // Ampul sayfası ışığı değiştirmez
                }
            }
            Spacer(Modifier.height(if (wide) min(18.dp, max0(room - 322.dp)) else if (tight) 2.dp else 18.dp))   // yatık telefonda da hepsi sığsın
            AnimatedContent(lampPage, transitionSpec = { fadeIn(tween(Theme.SLOW)) togetherWith fadeOut(tween(Theme.QUICK)) using null }) { lamps ->
                if (lamps) LampPage(view, light::value, wish)
                else AnimatedContent(view.lamp == null || view.link == LinkState.UNREACHABLE, transitionSpec = { fadeIn(tween(Theme.SLOW)) togetherWith fadeOut(tween(Theme.QUICK)) using null }) { away ->
                    // Ulaşılamayan lambanın ayarları gösterilmez; yerinde ne yapılacağı yazar.
                    if (away) Words(stringResource(if (view.searching) R.string.looking else words(view.trouble) ?: R.string.no_answer),
                        Modifier.fillMaxWidth().padding(top = 6.dp).semantics { liveRegion = LiveRegionMode.Polite }, align = if (wide) TextAlign.Start else TextAlign.Center)
                    else LightPage(view.look, view.sets, ready && !hello, if (view.on == false) 0.6f else if (ready) 1f else 0.35f, light::value, { place }, wish)
                }
            }
        }
    }
}

@Composable
private fun LightPage(look: Look, sets: Sets, enabled: Boolean, strength: Float, light: () -> Color, place: () -> Float, wish: Wishes) {
    val alpha by animateFloatAsState(strength, tween(Theme.SLOW))
    val now by rememberUpdatedState(look)
    val tone = look.tone.color()
    val hues = stringArrayResource(R.array.hues)
    val vivids = stringArrayResource(R.array.vivids)
    val warmths = stringArrayResource(R.array.warmths)
    @Composable fun Tune(tint: Tint, onMove: (Tint, Boolean) -> Unit) = Column {   // bir rengin tonu ve canlılığı
        val vivid = if (tint.sat < 0.08) 0 else if (tint.sat < 0.4) 1 else if (tint.sat < 0.8) 2 else 3
        Setting(stringResource(R.string.color), if (vivid == 0) vivids[0] else hues[hueName(tint)], tint.hue.toFloat(), { tint.tone.color() },
            remember { (0..6).map { hsl(it / 6.0 % 1, 0.6, 0.74).color() } }, enabled) { v, done -> onMove(tint.copy(hue = v.toDouble()), done) }
        Spacer(Modifier.height(8.dp))
        Setting(stringResource(R.string.vividness), vivids[vivid], tint.sat.toFloat(), { tint.tone.color() },
            listOf(hsl(0.0, 0.0, 0.74).color(), hsl(tint.hue, 0.6, 0.74).color()), enabled) { v, done -> onMove(tint.copy(sat = v.toDouble()), done) }
    }
    @Composable fun Brightness(tone: () -> Color) =
        Setting(stringResource(R.string.brightness), stringResource(R.string.percent, look.bright), (look.bright - 1) / 99f, tone, null, enabled) { v, done ->
            wish.edit(now.copy(bright = 1 + (v * 99).roundToInt()), done)
        }

    Column(Modifier.alpha(alpha)) {
        AnimatedContent(kind(look), transitionSpec = {
            fadeIn(tween(Theme.SLOW)) togetherWith fadeOut(tween(Theme.QUICK)) using SizeTransform(false) { _, _ -> tween(Theme.SLOW, easing = EaseOutCubic) }
        }) { kind ->
            if (kind == 2) Column {
                val flow = look.flow
                var picked by remember { mutableIntStateOf(-1) }          // rengi değiştirilen halka
                if (picked > flow.colors.lastIndex) picked = -1            // bilgisayardan çıkarılmış
                val tuned = remember { mutableStateOf(flow.colors[0]) }    // sürgüler silinirken değişmesin
                if (picked >= 0) tuned.value = flow.colors[picked]
                fun change(to: Flow, done: Boolean = true) = wish.edit(now.copy(flow = to), done)
                val at = sets.at(flow)
                SetRow(stringArrayResource(R.array.palettes).toList() + sets.own.map { it.name }, remember(sets.own) { (Flow.PALETTES + sets.own.map { it.flow.colors }).map { set -> set.map { it.tone.color() } } },
                    Flow.PALETTES.size, if (at >= 0) Flow.PALETTES.size + at else flow.palette, sets.suggested, light, enabled, { picked = -1; wish.pick(it) }, wish.name, wish.drop)
                Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                    val n = flow.colors.size
                    Beads(flow.colors.map { it.tone.color() }, remember(flow, look.bright) { path(flow, look.bright) },
                        flow.colors.map { if (it.sat < 0.08) vivids[0] else hues[hueName(it)] }, picked, place, light, enabled, Modifier.weight(1f).height(48.dp)) { picked = if (picked == it) -1 else it }
                    val out = picked >= 0                                  // bir renk seçiliyken onu çıkarır, değilken yenisini ekler
                    val can = if (out) n > Flow.FEWEST else n < Flow.MOST
                    RingButton(if (out) Glyph.DROP else Glyph.ADD, stringResource(if (out) R.string.drop_color else R.string.add_color), light,
                        Modifier.padding(start = 14.dp).alpha(if (can) 1f else 0.35f), soft = true, enabled = enabled && can, bare = true) {
                        if (out) { val gone = picked; picked = -1; change(now.flow.drop(gone)) }
                        else { change(now.flow.grow()); picked = n }
                    }
                }
                Spacer(Modifier.height(6.dp))
                AnimatedContent(picked >= 0, transitionSpec = { fadeIn(tween(Theme.SLOW)) togetherWith fadeOut(tween(Theme.QUICK)) using null }) { tuning ->
                    if (tuning) Tune(tuned.value) { tint, done -> if (picked >= 0) change(now.flow.tune(picked, tint), done) }
                    else Column {
                        val speed = flow.speed
                        val speeds = stringArrayResource(R.array.speeds)
                        Setting(stringResource(R.string.speed), speeds[if (speed < 0.25) 0 else if (speed < 0.5) 1 else if (speed < 0.7) 2 else if (speed < 0.86) 3 else 4],
                            speed.toFloat(), light, null, enabled) { v, done -> change(now.flow.withSpeed(v.toDouble()), done) }
                        Spacer(Modifier.height(8.dp))
                        Brightness(light)
                    }
                }
            } else if (kind == 1) Column {
                val warm = look.cool.let { if (it < 0.2) 0 else if (it < 0.55) 1 else if (it < 0.8) 2 else if (it < 0.93) 3 else 4 }
                Setting(stringResource(R.string.warmth), warmths[warm], look.cool.toFloat(), { White.tone(look.cool).color() }, remember { White.tones.map { rgbOf(it).color() } }, enabled) { v, done ->
                    wish.edit(now.copy(cool = v.toDouble()), done)
                }
                Spacer(Modifier.height(8.dp))
                Brightness { tone }
            } else Column {
                Tune(look.tint) { tint, done -> wish.edit(now.copy(hue = tint.hue, sat = tint.sat), done) }
                Spacer(Modifier.height(8.dp))
                Brightness { tone }
            }
        }
    }
}

/** Renklerin dizildiği çizgi, renk başına dört ton. Işık kısılarak geçiyorsa çizgi de iki rengin ortasında söner. */
private fun path(flow: Flow, bright: Int): List<Color> = flow.dips(bright).flatMapIndexed { i, dip ->
    val a = flow.colors[i]
    val b = flow.colors[(i + 1) % flow.colors.size]
    if (dip) listOf(a.tone.color(), a.tone.color(), Theme.line, b.tone.color()) else (0..3).map { a.toward(b, it / 4.0).tone.color() }
}.let { it.takeLast(2) + it.dropLast(1) }

private fun kind(look: Look) = if (look.flowing) 2 else if (look.white) 1 else 0
private val HUES = intArrayOf(0, 1, 2, 3, 3, 3, 4, 5, 5, 6, 7, 7)
private fun hueName(tint: Tint) = HUES[(tint.hue * 12).roundToInt() % 12]

@Composable
private fun LampPage(view: View, light: () -> Color, wish: Wishes) = Column(Modifier.fillMaxWidth()) {
    Words(view.lamp?.let { title(it) } ?: stringResource(R.string.no_bulb), size = 20.sp, lines = 1)
    if (view.lamp != null) Row(Modifier.padding(top = 4.dp), verticalAlignment = Alignment.CenterVertically) {
        Phase(when (view.link) { LinkState.CONNECTED -> 1f; LinkState.UNREACHABLE -> 0f; else -> 0.5f }, Theme.faint)
        Words(stringResource(when (view.link) { LinkState.CONNECTED -> R.string.connected_now; LinkState.UNREACHABLE -> R.string.unreachable; else -> R.string.connecting }),
            Modifier.padding(start = 8.dp), Theme.faint)
    }
    if (view.lamps.any { it.ip != view.lamp?.ip }) {   // tek ampul zaten yukarıda yazıyor
        Words(stringResource(R.string.at_home), Modifier.padding(top = 16.dp), Theme.faint)
        view.lamps.forEach { lamp -> LampChoice(lamp, lamp.ip == view.lamp?.ip, light) { wish.choose(lamp) } }
    }
    RingButton(Glyph.SEARCH, stringResource(if (view.searching) R.string.searching else if (view.lamps.isEmpty() && view.lamp == null) R.string.find else R.string.search_again),
        light, Modifier.padding(top = 8.dp), enabled = !view.searching, onClick = wish.seek)
    if (wish.tile != null && view.lamp != null) RingButton(Glyph.ADD, stringResource(R.string.add_tile), light, soft = true, onClick = wish.tile)
    if (view.link != LinkState.CONNECTED && !view.searching) Words(stringResource(words(view.trouble) ?: R.string.works_with),
        Modifier.padding(top = 8.dp, bottom = 12.dp), if (view.trouble == null) Theme.faint else Theme.text)
}

private fun words(trouble: Trouble?) = when (trouble) {
    Trouble.NO_WIFI -> R.string.no_wifi
    Trouble.NO_PERMISSION -> R.string.no_permission
    Trouble.NOT_FOUND -> R.string.not_found
    Trouble.NO_COLOR -> R.string.no_color
    Trouble.NO_ANSWER -> R.string.no_answer
    null -> null
}

@Composable
private fun LampChoice(lamp: Lamp, chosen: Boolean, light: () -> Color, onClick: () -> Unit) =
    Choice(title(lamp), if (lamp.color) lamp.ip else stringResource(R.string.cannot_color), chosen, light, lamp.color, onClick)

@Composable
private fun title(lamp: Lamp) = lamp.name.ifEmpty {
    stringResource(when {
        "strip" in lamp.model -> R.string.kind_strip
        "bslamp" in lamp.model -> R.string.kind_bedside
        "ceil" in lamp.model -> R.string.kind_ceiling
        lamp.color -> R.string.kind_color
        else -> R.string.kind_white
    })
}

private fun mix(a: Dp, b: Dp, k: Float) = lerp(a.value, b.value, k).dp
private fun max0(a: Dp) = if (a < 0.dp) 0.dp else a
