package lumune.android.core

import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.max
import kotlin.math.min
import kotlin.math.pow
import kotlin.math.roundToInt
import kotlin.math.sin

/** 0-1 arası üç renk değeri. */
data class Rgb(val r: Double, val g: Double, val b: Double) {
    fun map(f: (Double) -> Double) = Rgb(f(r), f(g), f(b))
    val top get() = max(r, max(g, b))
    val low get() = min(r, min(g, b))
}

fun hsv(hue: Double, sat: Double): Rgb {
    fun part(n: Int): Double {
        val k = (n + hue * 6) % 6
        return 1 - sat * max(0.0, min(min(k, 4 - k), 1.0))
    }
    return Rgb(part(5), part(3), part(1))
}

fun hsl(hue: Double, sat: Double, light: Double): Rgb {
    val a = sat * min(light, 1 - light)
    fun part(n: Int): Double {
        val k = (n + hue * 12) % 12
        return light - a * max(-1.0, min(min(k - 3, 9 - k), 1.0))
    }
    return Rgb(part(0), part(8), part(4))
}

/** (ton, canlılık), ikisi de 0-1. */
fun hueSat(c: Rgb): Pair<Double, Double> {
    val d = c.top - c.low
    if (d <= 0) return 0.0 to 0.0
    val h = when (c.top) {
        c.r -> (c.g - c.b) / d
        c.g -> (c.b - c.r) / d + 2
        else -> (c.r - c.g) / d + 4
    }
    return ((h / 6) % 1 + 1) % 1 to d / c.top
}

/** Beyaz ışık: 0 mum (1700 K), 1 soğuk (6500 K). Ölçek göze göre eşit adımlıdır; sıcak uca daha çok yer düşer. */
object White {
    private const val WARMEST = 1e6 / 1700
    private const val COOLEST = 1e6 / 6500
    val tones = listOf(0xD7985A, 0xDEAC78, 0xE5C39E, 0xE8DDCD, 0xC2D3F0)

    fun kelvin(cool: Double) = (1e6 / (WARMEST + (COOLEST - WARMEST) * cool)).roundToInt()
    fun cool(kelvin: Int) = ((1e6 / kelvin - WARMEST) / (COOLEST - WARMEST)).coerceIn(0.0, 1.0)
    fun tint(kelvin: Int) = Tint.of(tone(cool(kelvin)))
    fun tone(cool: Double): Rgb {
        val at = cool.coerceIn(0.0, 1.0) * (tones.size - 1)
        val i = min(at.toInt(), tones.size - 2)
        val a = rgbOf(tones[i])
        val b = rgbOf(tones[i + 1])
        val k = at - i
        return Rgb(a.r + (b.r - a.r) * k, a.g + (b.g - a.g) * k, a.b + (b.b - a.b) * k)
    }
}

fun rgbOf(value: Int) = Rgb((value shr 16 and 255) / 255.0, (value shr 8 and 255) / 255.0, (value and 255) / 255.0)

/** Kullanıcının ışığı. white: renk yerine lambanın kendi beyazı. flowing: tek renk yerine akış; ikisi birden olmaz. */
data class Look(
    val white: Boolean = false,
    val hue: Double = 0.08,
    val sat: Double = 0.6,
    val cool: Double = 0.35,
    val bright: Int = 60,
    val flowing: Boolean = false,
    val flow: Flow = Flow(),
) {
    val kelvin get() = White.kelvin(cool)

    val tint get() = Tint(hue, sat)
    val lampRgb get() = tint.lampRgb
    val tone get() = if (white) White.tone(cool) else if (flowing) flow.colors[0].tone else tint.tone

    /** Lambanın bildirdiği hâle uyar. Zaten böyleyse kendisi döner: yuvarlama yüzünden seçim oynamasın. */
    fun adopt(lamp: Props): Look {
        if (lamp.flow != null) {
            val read = Flow.decode(lamp.flow) ?: return this
            val colors = if (read.flow.changed(flow) == null) flow.colors else read.flow.colors
            val pace = if (abs(read.flow.pace - flow.pace) <= max(0.06, flow.pace * 0.012)) flow.pace else read.flow.pace
            return copy(white = false, flowing = true, flow = Flow(colors, pace), bright = read.bright)
        }
        if (flowing) return copy(flowing = false).adopt(lamp)
        val bright = lamp.bright?.coerceIn(1, 100) ?: bright
        return when (lamp.mode) {
            2 -> {
                val k = lamp.ct ?: return copy(bright = bright)
                if (white && abs(k - kelvin) <= 30) copy(bright = bright) else copy(white = true, cool = White.cool(k), bright = bright)
            }
            1, 3 -> {
                val c = if (lamp.mode == 3) hsv((lamp.hue ?: return copy(bright = bright)) / 360.0, (lamp.sat ?: 100) / 100.0)
                        else rgbOf(lamp.rgb ?: return copy(bright = bright))
                val mine = rgbOf(lampRgb)
                if (!white && abs(mine.r - c.r) + abs(mine.g - c.g) + abs(mine.b - c.b) < 0.02) return copy(bright = bright)
                if (c.top <= 0) return copy(bright = bright)
                val (h, s) = Tint.of(c)
                copy(white = false, hue = if (s < 0.02) hue else h, sat = s, bright = bright)
            }
            else -> copy(bright = bright)
        }
    }
}

/** Lambanın get_prop cevabı ya da kendiliğinden bildirdiği değişiklik. Bilinmeyen ya da bozuk değer null olur. */
data class Props(
    val on: Boolean? = null,
    val bright: Int? = null,
    val mode: Int? = null,
    val ct: Int? = null,
    val rgb: Int? = null,
    val hue: Int? = null,
    val sat: Int? = null,
    val music: Boolean = false,
    val flow: String? = null,     // akıyorsa dizisi
) {
    companion object {
        val NAMES = listOf("power", "bright", "color_mode", "ct", "rgb", "hue", "sat", "music_on", "flowing", "flow_params")

        fun of(known: Map<String, String>): Props {
            fun int(name: String, range: IntRange) = known[name]?.toDoubleOrNull()?.takeIf { it >= range.first && it <= range.last }?.toInt()
            return Props(
                on = when (known["power"]) { "on" -> true; "off" -> false; else -> null },
                bright = int("bright", 1..100),
                mode = int("color_mode", 1..3),
                ct = int("ct", 1000..10000),
                rgb = int("rgb", 0..0xFFFFFF),
                hue = int("hue", 0..360),
                sat = int("sat", 0..100),
                music = known["music_on"] == "1",
                flow = known["flow_params"].takeIf { known["flowing"] == "1" && !it.isNullOrBlank() },
            )
        }
    }
}

/** Ayın bugünkü evresi. İnternet gerekmez, telefonun saatinden hesaplanır. */
object Moon {
    /** 0 yeni ay, 0.5 ilk dördün, 1 dolunay, 1.5 son dördün; 2'ye varınca yeniden 0. J. Meeus, "Astronomical Algorithms", bölüm 48. */
    fun phase(seconds: Double): Double {
        val t = (seconds / 86400 + 2440587.5 - 2451545) / 36525
        fun rad(d: Double) = d * PI / 180
        val d = 297.8501921 + 445267.1114034 * t - 0.0018819 * t * t
        val sun = rad(357.5291092 + 35999.0502909 * t)
        val moon = rad(134.9633964 + 477198.8675055 * t + 0.0087414 * t * t)
        val e = rad(d)
        val angle = d + 6.289 * sin(moon) - 2.100 * sin(sun) + 1.274 * sin(2 * e - moon) + 0.658 * sin(2 * e) + 0.214 * sin(2 * moon) + 0.110 * sin(e)
        return (angle % 360 + 360) % 360 / 180
    }
}
