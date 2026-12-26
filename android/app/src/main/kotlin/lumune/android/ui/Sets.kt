package lumune.android.ui

import androidx.activity.compose.BackHandler
import androidx.compose.animation.*
import androidx.compose.animation.core.*
import androidx.compose.foundation.*
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextRange
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.input.TextFieldValue
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import lumune.android.R
import lumune.android.core.Sets

/**
 * Akış takımları: her biri kendi renklerini taşıyan küçük bir ay, yalnızca seçilenin adı yazar. Adın yanındaki halka dizili akışı saklar;
 * kullanıcının kendi takımı seçiliyken adını değiştirir ya da siler. names, tones: önce hazır olanlar (ready kadar), ardından kullanıcınınkiler.
 */
@Composable
fun SetRow(names: List<String>, tones: List<List<Color>>, ready: Int, current: Int, suggested: String, light: () -> Color, enabled: Boolean,
           onPick: (Int) -> Unit, onName: (String) -> Unit, onDrop: () -> Unit) = Column {
    val own = current >= ready
    var naming by remember(current, enabled) { mutableStateOf(false) }
    AnimatedContent(naming, transitionSpec = { fadeIn(tween(Theme.QUICK)) togetherWith fadeOut(tween(Theme.QUICK)) using null }) { asking ->
        Row(Modifier.fillMaxWidth().heightIn(min = 44.dp), verticalAlignment = Alignment.CenterVertically) {
            if (asking) {
                BackHandler { naming = false }
                var text by remember { mutableStateOf((if (own) names[current] else suggested).let { TextFieldValue(it, TextRange(0, it.length)) }) }
                val focus = remember { FocusRequester() }
                val done = { if (text.text.isNotBlank()) onName(text.text); naming = false }
                LaunchedEffect(Unit) { focus.requestFocus() }
                val ask = stringResource(R.string.name_it)
                BasicTextField(text, { if (it.text.length <= Sets.NAME) text = it }, Modifier.weight(1f).focusRequester(focus).semantics { contentDescription = ask }
                    .drawBehind { drawRoundRect(light(), Offset(0f, size.height + 4.dp.toPx()), Size(size.width, 2.dp.toPx()), CornerRadius(1.dp.toPx())) },
                    textStyle = TextStyle(Theme.text, 17.sp, fontFamily = FontFamily.SansSerif), singleLine = true, cursorBrush = SolidColor(Theme.text),
                    keyboardOptions = KeyboardOptions(KeyboardCapitalization.Sentences, imeAction = ImeAction.Done), keyboardActions = KeyboardActions { done() }) { field ->
                    if (text.text.isEmpty()) Words(ask, color = Theme.faint, size = 17.sp, lines = 1)
                    field()
                }
                val can = text.text.isNotBlank()
                RingButton(Glyph.TICK, stringResource(R.string.done), light, Modifier.padding(start = 14.dp).alpha(if (can) 1f else 0.35f), enabled = can, bare = true, onClick = done)
                if (own) RingButton(Glyph.DROP, stringResource(R.string.drop_flow), light, Modifier.padding(start = 18.dp), soft = true, bare = true) { naming = false; onDrop() }
            } else {
                Words(names.getOrNull(current) ?: stringResource(R.string.new_flow), Modifier.weight(1f), if (current < 0) Theme.faint else Theme.text, 17.sp, lines = 1)
                val can = own || suggested.isNotEmpty() || names.size - ready < Sets.MOST
                if (current < 0 && can)   // saklanmamış bir akış diziliyse halkanın ne işe yaradığı yanında yazar
                    Words(stringResource(R.string.keep), Modifier.clickable(remember { MutableInteractionSource() }, null, enabled) { naming = true }.padding(horizontal = 12.dp, vertical = 10.dp), Theme.text.copy(alpha = 0.78f), 15.sp)
                RingButton(if (own) Glyph.MORE else Glyph.KEEP, stringResource(if (own) R.string.rename else R.string.keep), light,
                    Modifier.alpha(if (can) 1f else 0.35f), soft = current >= 0, enabled = enabled && can, bare = true) { naming = true }
            }
        }
    }
    val scroll = rememberScrollState()
    val cell = with(LocalDensity.current) { 42.dp.roundToPx() }
    LaunchedEffect(current, names.size, scroll.maxValue) {   // seçilen ay görünür kalsın
        if (current >= 0 && scroll.viewportSize > 0) scroll.animateScrollTo(scroll.value.coerceIn(minOf((current + 1) * cell - scroll.viewportSize, current * cell).coerceAtLeast(0), current * cell))
    }
    Row(Modifier.offset((-11).dp).horizontalScroll(scroll)) {
        names.forEachIndexed { i, name ->
            val on by animateFloatAsState(if (i == current) 1f else 0f, tween(Theme.SLOW, easing = EaseOutCubic))
            Canvas(Modifier.size(42.dp, 44.dp).selectable(i == current, remember { MutableInteractionSource() }, null, enabled, Role.RadioButton) { onPick(i) }
                .semantics { contentDescription = name }) {
                val r = 10.dp.toPx()
                val at = center
                val ink = tones[i]
                val stops = ink.flatMapIndexed { k, tone -> listOf((k + 0.3f) / ink.size to tone, (k + 0.7f) / ink.size to tone) }.toTypedArray()
                drawCircle(Brush.linearGradient(*stops, start = at - Offset(r, r) * 0.75f, end = at + Offset(r, r) * 0.75f), r, at)
                if (on > 0) drawCircle(light(), r + 5.dp.toPx() * on, at, alpha = on, style = Stroke(2.dp.toPx()))   // seçilenin çevresinde halka belirir
            }
        }
    }
}
