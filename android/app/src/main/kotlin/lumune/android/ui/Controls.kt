package lumune.android.ui

import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.*
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.systemGestureExclusion
import androidx.compose.foundation.text.BasicText
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.*
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.rotate
import androidx.compose.ui.graphics.drawscope.scale
import androidx.compose.ui.input.pointer.changedToUpIgnoreConsumed
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.boundsInParent
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.TextUnit
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.cos
import kotlin.math.sin
import lumune.android.core.Rgb

/** Tasarım dili masaüstüyle aynı: üç sabit renk + tek ışık. Bütün kontroller bir çizgi ve bir halkadan oluşur. */
object Theme {
    val ground = Color(0xFF14151A)   // gece
    val line = Color(0xFF33353F)     // sönük çizgi
    val text = Color(0xFFEAE6DD)     // kemik
    val faint = text.copy(alpha = 0.58f)
    val moon = Color(0xFFC4D0E6)     // ışık kapalıyken ay ışığı
    const val QUICK = 160
    const val SLOW = 340
}

fun Rgb.color() = Color(r.toFloat(), g.toFloat(), b.toFloat())

@Composable
fun Words(text: String, modifier: Modifier = Modifier, color: Color = Theme.text, size: TextUnit = 15.sp, weight: FontWeight = FontWeight.Normal,
          align: TextAlign = TextAlign.Start, lines: Int = Int.MAX_VALUE) =
    BasicText(text, modifier, TextStyle(color, size, weight, fontFamily = FontFamily.SansSerif, textAlign = align, lineHeight = size * 1.35f),
              maxLines = lines, overflow = TextOverflow.Ellipsis)

/** Dokununca rengi çevresine yayılan küçük hâle: bütün kontrollerin tutamacı. */
private fun DrawScope.ring(at: Offset, tone: Color, glow: Float, size: Dp = 22.dp, width: Dp = 2.5.dp) {
    if (glow > 0) drawCircle(tone, (size / 2 + 12.dp * glow).toPx(), at, alpha = 0.16f * glow)
    drawCircle(Theme.ground, (size / 2).toPx(), at)
    drawCircle(tone, ((size - width) / 2).toPx(), at, style = Stroke(width.toPx()))
}

/** Ad solda, değer sağda, altında çizgi ve halka. stops verilirse çizginin kendisi seçenekleri gösterir. Renk çizerken okunur: akarken yalnızca çizim yenilensin. */
@Composable
fun Setting(name: String, said: String, value: Float, tone: () -> Color, stops: List<Color>? = null, enabled: Boolean = true, onMove: (Float, done: Boolean) -> Unit) {
    var held by remember { mutableStateOf(false) }
    val glow by animateFloatAsState(if (held) 1f else 0f, tween(Theme.QUICK))
    val shown by animateFloatAsState(value, if (held) snap() else tween(Theme.SLOW, easing = EaseOutCubic))
    val move by rememberUpdatedState(onMove)
    Column(Modifier.fillMaxWidth()) {
        Row(Modifier.fillMaxWidth().clearAndSetSemantics {}) {
            Words(name, color = Theme.faint)
            Words(said, Modifier.weight(1f).padding(start = 16.dp), align = TextAlign.End, lines = 1)
        }
        Canvas(Modifier.fillMaxWidth().height(46.dp).systemGestureExclusion()
            .semantics {
                contentDescription = name
                stateDescription = said
                progressBarRangeInfo = ProgressBarRangeInfo(value, 0f..1f, 19)
                if (enabled) setProgress { move(it.coerceIn(0f, 1f), true); true } else disabled()
            }
            .pointerInput(enabled) {
                if (!enabled) return@pointerInput
                val edge = 11.dp.toPx()
                fun at(x: Float) = ((x - edge) / (size.width - 2 * edge)).coerceIn(0f, 1f)
                awaitEachGesture {
                    val first = awaitFirstDown()
                    first.consume()
                    held = true
                    var now = at(first.position.x)
                    move(now, false)
                    try {
                        while (true) {
                            val finger = awaitPointerEvent().changes.find { it.id == first.id } ?: break
                            finger.consume()
                            now = at(finger.position.x)
                            if (finger.changedToUpIgnoreConsumed() || !finger.pressed) break
                            move(now, false)
                        }
                    } finally {
                        held = false
                        move(now, true)
                    }
                }
            }) {
            val edge = 11.dp.toPx()
            val y = size.height / 2
            val x = edge + shown * (size.width - 2 * edge)
            val thick = 2.dp.toPx()
            val round = CornerRadius(thick / 2)
            if (stops != null) drawRoundRect(Brush.horizontalGradient(stops), Offset(0f, y - thick / 2), Size(size.width, thick), round)
            else {
                drawRoundRect(Theme.line, Offset(0f, y - thick / 2), Size(size.width, thick), round)
                drawRoundRect(tone(), Offset(0f, y - thick / 2), Size(x, thick), round)
            }
            ring(Offset(x, y), tone(), glow)
        }
    }
}

/** Kutusuz seçim: seçilen yazının altına ışık çizgisi kayar. Yazılar sığmazsa küçülür, yine de sığmazsa yana kaydırılır. spread: seçenekler bütün ene yayılır. */
@Composable
fun Tabs(options: List<String>, current: Int, light: () -> Color, enabled: Boolean, size: TextUnit = 20.sp, high: Dp = 48.dp, spread: Boolean = false, onPick: (Int) -> Unit) = BoxWithConstraints {
    val gap = if (spread) 6.dp else 11.dp
    val pad = with(LocalDensity.current) { gap.toPx() }
    val places = remember { mutableStateMapOf<Int, Pair<Float, Float>>() }
    val place = places[current]
    val line = remember { Animatable(Offset.Zero, Offset.VectorConverter) }     // x: başladığı yer, y: eni
    LaunchedEffect(place) {
        val to = place?.let { Offset(it.first, it.second) } ?: return@LaunchedEffect
        if (line.value == Offset.Zero) line.snapTo(to) else line.animateTo(to, tween(Theme.SLOW, easing = EaseOutCubic))
    }
    val shown by animateFloatAsState(if (place == null) 0f else 1f, tween(Theme.QUICK))
    val scroll = rememberScrollState()
    var fit by remember(options, constraints.maxWidth) { mutableFloatStateOf(1f) }
    LaunchedEffect(scroll.maxValue) {
        if (scroll.maxValue in 1 until Int.MAX_VALUE) (constraints.maxWidth - 2.4f * pad * options.size).let { room -> fit = (fit * room / (room + scroll.maxValue)).coerceAtLeast(0.55f) }
    }
    Row(Modifier.horizontalScroll(scroll).then(if (spread) Modifier.offset(-gap).widthIn(min = maxWidth + gap * 2) else Modifier).drawBehind {
        if (line.value.y > 0) drawRoundRect(light(), Offset(line.value.x, this.size.height - (high - 40.dp).toPx().coerceAtLeast(3.dp.toPx())), Size(line.value.y, 2.dp.toPx()), CornerRadius(1.dp.toPx()), alpha = shown)
    }, horizontalArrangement = if (spread) Arrangement.SpaceBetween else Arrangement.spacedBy(2.dp)) {
        options.forEachIndexed { i, text ->
            val color by animateColorAsState(if (i == current) Theme.text else Theme.faint, tween(Theme.QUICK))
            Box(Modifier.heightIn(min = high)
                .onGloballyPositioned { val box = it.boundsInParent(); places[i] = box.left + pad to box.width - 2 * pad }
                .selectable(i == current, remember { MutableInteractionSource() }, null, enabled, Role.Tab) { onPick(i) }
                .padding(horizontal = gap), contentAlignment = Alignment.Center) { Words(text, color = color, size = size * fit, lines = 1) }
        }
    }
}

/** Listede bir satır: halka, ad ve sağda ikincil söz. */
@Composable
fun Choice(text: String, note: String, chosen: Boolean, light: () -> Color, enabled: Boolean, onClick: () -> Unit) {
    val touch = remember { MutableInteractionSource() }
    val pressed by touch.collectIsPressedAsState()
    val glow by animateFloatAsState(if (pressed) 1f else 0f, tween(Theme.QUICK))
    Row(Modifier.fillMaxWidth().heightIn(min = 48.dp).alpha(if (enabled) 1f else 0.55f).selectable(chosen, touch, null, enabled, Role.RadioButton, onClick),
        verticalAlignment = Alignment.CenterVertically) {
        Canvas(Modifier.size(22.dp)) { ring(center, if (chosen) light() else Theme.faint, glow) }
        Words(text, Modifier.weight(1f).padding(horizontal = 14.dp), if (chosen || pressed) Theme.text else Theme.faint, 16.sp, lines = 1)
        Words(note, color = Theme.faint, size = 14.sp, lines = 1)
    }
}

/**
 * Akışın renkleri: ışığın geçtiği yolun üstüne dizilmiş halkalar. Küçük bir ışık, lambanın o an nerede olduğunu gösterir.
 * line: yolun tonları, renk başına dört. place: 1.5, ikinci ile üçüncünün ortası; -1 akmıyor.
 */
@Composable
fun Beads(tones: List<Color>, line: List<Color>, names: List<String>, picked: Int, place: () -> Float, light: () -> Color, enabled: Boolean, modifier: Modifier, onTap: (Int) -> Unit) {
    val count by animateFloatAsState(tones.size.toFloat(), tween(Theme.SLOW, easing = EaseOutCubic))
    val fills = tones.indices.map { animateFloatAsState(if (it == picked) 1f else 0f, tween(Theme.QUICK, easing = EaseOutCubic)) }
    val lit by animateFloatAsState(if (enabled) 1f else 0f, tween(Theme.SLOW))
    Box(modifier) {
        Canvas(Modifier.matchParentSize()) {
            val y = size.height / 2
            val n = tones.size
            fun spot(at: Float) = (at + 0.5f) / count * size.width
            val thick = 2.dp.toPx()
            drawRoundRect(Brush.horizontalGradient(line), Offset(0f, y - thick / 2), Size(size.width, thick), CornerRadius(thick / 2))
            val at = place()
            if (at >= 0) {   // son renkten ilkine geçerken çizginin bir ucundan çıkar, öbür ucundan girer
                val here = Offset(spot((at + 0.5f).mod(n.toFloat()) - 0.5f), y)
                drawCircle(light(), 11.dp.toPx(), here, alpha = 0.22f * lit)
                drawCircle(Theme.text, 3.5.dp.toPx(), here, alpha = lit)
            }
            tones.forEachIndexed { i, tone ->
                val spot = Offset(spot(i.toFloat()), y)
                val near = if (at < 0) 0f else (1 - abs((at - i + n * 1.5f).mod(n.toFloat()) - n / 2f) / 0.14f).coerceIn(0f, 1f) * lit
                if (spot.x < size.width) {
                    ring(spot, tone, maxOf(near, fills[i].value))
                    drawCircle(tone, 5.5.dp.toPx() * fills[i].value, spot)   // seçilen halka dolunay olur
                }
            }
        }
        Row(Modifier.matchParentSize()) {
            tones.indices.forEach { i ->
                Box(Modifier.weight(1f).fillMaxHeight().selectable(i == picked, remember { MutableInteractionSource() }, null, enabled, Role.RadioButton) { onTap(i) }
                    .semantics { contentDescription = names[i] })
            }
        }
    }
}

enum class Glyph { SEARCH, NEXT, ADD, DROP, KEEP, MORE, TICK }

/** Küçük bir halka içinde işaret, yanında söz. bare: söz yazılmaz, yalnızca ekran okuyucu söyler. */
@Composable
fun RingButton(glyph: Glyph, text: String, light: () -> Color, modifier: Modifier = Modifier, soft: Boolean = false, enabled: Boolean = true, bare: Boolean = false, onClick: () -> Unit) {
    val touch = remember { MutableInteractionSource() }
    val pressed by touch.collectIsPressedAsState()
    val glow by animateFloatAsState(if (pressed) 1f else 0f, tween(Theme.QUICK))
    Row(modifier.heightIn(min = 48.dp).clickable(touch, null, enabled, role = Role.Button, onClick = onClick).then(if (bare) Modifier.semantics { contentDescription = text } else Modifier),
        verticalAlignment = Alignment.CenterVertically) {
        Canvas(Modifier.size(26.dp)) {
            val dim = soft && !pressed
            ring(center, if (dim) Theme.text.copy(alpha = 0.32f) else light(), glow, 26.dp, if (dim) 1.5.dp else 2.dp)
            scale(size.width / 24f, Offset.Zero) {
                val pen = Stroke(1.6f, cap = StrokeCap.Round, join = StrokeJoin.Round)
                val ink = Theme.text.copy(alpha = if (dim) 0.72f else 1f)
                when (glyph) {
                    Glyph.SEARCH -> {
                        drawCircle(ink, 3.6f, Offset(11.2f, 11.2f), style = pen)
                        drawLine(ink, Offset(14f, 14f), Offset(16.6f, 16.6f), 1.6f, StrokeCap.Round)
                    }
                    Glyph.NEXT -> drawPath(Path().apply { moveTo(8f, 12f); lineTo(16f, 12f); moveTo(12.8f, 8.8f); lineTo(16f, 12f); lineTo(12.8f, 15.2f) }, ink, style = pen)
                    Glyph.KEEP -> drawPath(Path().apply { moveTo(9.2f, 8f); lineTo(14.8f, 8f); lineTo(14.8f, 16f); lineTo(12f, 13.6f); lineTo(9.2f, 16f); close() }, ink, style = pen)
                    Glyph.MORE -> for (x in listOf(8.4f, 12f, 15.6f)) drawCircle(ink, 1f, Offset(x, 12f))
                    Glyph.TICK -> drawPath(Path().apply { moveTo(8.4f, 12.4f); lineTo(10.9f, 14.9f); lineTo(15.8f, 9.6f) }, ink, style = pen)
                    Glyph.ADD, Glyph.DROP -> {
                        drawLine(ink, Offset(8.4f, 12f), Offset(15.6f, 12f), 1.6f, StrokeCap.Round)
                        if (glyph == Glyph.ADD) drawLine(ink, Offset(12f, 8.4f), Offset(12f, 15.6f), 1.6f, StrokeCap.Round)
                    }
                }
            }
        }
        if (!bare) Words(text, Modifier.padding(start = 12.dp), Theme.text.copy(alpha = if (pressed) 1f else 0.78f), 16.sp)
    }
}

/** Ayın aydınlık yarısı: 0 yeni ay, 1 dolunay, 2 yine yeni ay. */
private fun DrawScope.crescent(phase: Float, r: Float, at: Offset): Path {
    val edge = cos(PI.toFloat() * phase)
    val from = if (phase <= 1) 1 else -1     // dolarken sağı, küçülürken solu aydınlık
    return Path().apply {
        for (i in 0..48) (-PI.toFloat() / 2 + PI.toFloat() * i / 48).let { a ->
            if (i == 0) moveTo(at.x, at.y - r) else lineTo(at.x + from * r * cos(a), at.y + r * sin(a))
        }
        for (i in 48 downTo 0) (-PI.toFloat() / 2 + PI.toFloat() * i / 48).let { a -> lineTo(at.x + from * r * edge * cos(a), at.y + r * sin(a)) }
        close()
    }
}

/** Gelişmiş çizimi desteklemeyen çok eski telefonlar için sade ay: aynı halka, aynı evre, tozsuz. */
@Composable
fun PlainMoon(now: () -> Sight) {
    val sight = now()
    val phase by animateFloatAsState(sight.phase, tween(1600, easing = EaseInOutCubic))
    Canvas(Modifier.fillMaxSize()) {
        drawRect(Theme.ground)
        val at = Offset(sight.x, sight.y)
        val tone = Color(sight.r.coerceIn(0f, 1f), sight.g.coerceIn(0f, 1f), sight.b.coerceIn(0f, 1f))
        val power = 0.10f + 0.16f * sight.energy * (0.5f + 0.5f * sight.level)
        drawCircle(Brush.radialGradient(0f to tone.copy(alpha = power * 0.2f), 0.55f to tone.copy(alpha = power), 0.72f to tone.copy(alpha = power * 0.35f), 1f to Color.Transparent,
            center = at, radius = sight.radius * 1.8f), sight.radius * 1.8f, at)
        rotate(-24f, at) { drawPath(crescent(phase, sight.radius, at), tone, alpha = 0.30f * sight.reveal) }
        drawCircle(tone, sight.radius, at, alpha = 0.35f + 0.65f * sight.reveal, style = Stroke(1.6.dp.toPx()))
    }
}

/** Küçük ay evresi: 0 yeni ay, 0.5 yarım ay, 1 dolunay. */
@Composable
fun Phase(phase: Float, color: Color, modifier: Modifier = Modifier) = Canvas(modifier.size(13.dp)) {
    val r = size.width / 2 - 1.dp.toPx()
    rotate(-24f) {
        drawCircle(color, r, style = Stroke(1.dp.toPx()))
        drawPath(crescent(phase, r, center), color)
    }
}
