package lumune.android.ui

import android.annotation.SuppressLint
import android.app.ActivityManager
import android.content.Context
import android.opengl.GLES30.*
import android.opengl.GLSurfaceView
import android.util.Log
import android.view.Choreographer
import javax.microedition.khronos.egl.EGLConfig
import javax.microedition.khronos.opengles.GL10
import kotlin.math.abs
import kotlin.math.ceil
import kotlin.math.exp
import kotlin.math.min
import lumune.android.R

/** Ayın o anda nasıl görünmesi gerektiği. Arayüz yazar, çizim okur. Uzunluklar piksel. */
data class Sight(
    val x: Float = 0f, val y: Float = 0f, val radius: Float = 1f,
    val rest: Float = 1f,          // ayın duracağı yarıçap: tozu bu boyda çizilir, geçişlerde yalnızca ölçeklenir
    val energy: Float = 0f, val level: Float = 0f, val reveal: Float = 1f,
    val phase: Float = 0.24f,      // varılacak evre
    val moon: Float = 0.26f,
    val r: Float = 0f, val g: Float = 0f, val b: Float = 0f,
    val moving: Boolean = true,    // dalgalar ve pırıltı
)

/** Telefon ayı çizebilecek kadar yeni mi? Çok eski telefonlarda PlainMoon kullanılır. */
fun canDrawHalo(context: Context) = context.getSystemService(ActivityManager::class.java).deviceConfigurationInfo.reqGlEsVersion >= 0x30000

/** Bütün ekranı kaplayan gece: zemin, halka ve ay. Masaüstündeki Halo ile aynı çizim. */
@SuppressLint("ViewConstructor")
class HaloView(context: Context) : GLSurfaceView(context), Choreographer.FrameCallback {
    @Volatile var sight = Sight()
        set(value) { if (field != value) { field = value; requestRender() } }
    private val painter = Painter()
    private var running = false
    private var last = 0L

    init {
        setEGLContextClientVersion(3)
        setEGLConfigChooser(8, 8, 8, 0, 0, 0)
        preserveEGLContextOnPause = true
        setRenderer(painter)
        renderMode = RENDERMODE_WHEN_DIRTY
        importantForAccessibility = IMPORTANT_FOR_ACCESSIBILITY_NO
    }

    /** Uygulama ekrandayken yaşar, ekrandan gidince hiçbir şey çizmez. */
    override fun onWindowVisibilityChanged(visibility: Int) {
        super.onWindowVisibilityChanged(visibility)
        val seen = visibility == VISIBLE
        if (seen == running) return
        running = seen
        if (seen) { onResume(); Choreographer.getInstance().postFrameCallback(this) } else onPause()
    }

    /** Kendi hâline bırakılınca saniyede 30 kare yeter: telefonu ve pilini yormaz. */
    override fun doFrame(now: Long) {
        if (!running) return
        if (now - last > 30_000_000 && (sight.moving || painter.restless)) { last = now; requestRender() }
        Choreographer.getInstance().postFrameCallback(this)
    }

    private inner class Painter : Renderer {
        @Volatile var restless = true
        private var halo = 0
        private var grind = 0
        private var dust = 0
        private var drawnFor = 0f
        private var width = 1
        private var height = 1
        private var before = 0L
        private var time = 0f
        private var phase = 0f
        private val places = HashMap<String, Int>()

        override fun onSurfaceCreated(gl: GL10?, config: EGLConfig?) {
            places.clear()
            drawnFor = 0f
            dust = 0
            try {
                halo = program(R.raw.halo)
                grind = program(R.raw.dust)
            } catch (e: RuntimeException) {   // ay çizilemese de kontroller çalışsın
                Log.w("Lumune", "ay çizilemiyor: ${e.message}")
                halo = 0
            }
        }

        override fun onSurfaceChanged(gl: GL10?, w: Int, h: Int) { width = w; height = h }

        override fun onDrawFrame(gl: GL10?) {
            val s = sight
            val now = System.nanoTime()
            val dt = min((now - before) / 1e9f, 0.1f)
            before = now
            // Ay gökyüzündeki gibi ileri yürür: dolar, sonra küçülür. Yalnızca az geride kalan hedefe geri döner.
            val ahead = ((s.phase - phase) % 2 + 2) % 2
            val left = if (ahead > 1.5f) ahead - 2 else ahead
            phase = (phase + left * (1 - exp(-dt / 0.9f)) + 2) % 2
            restless = abs(left) > 0.004f
            if (s.moving) time = (time + dt * (1 + s.energy * 0.8f)) % 125.6637f   // dalgaların ortak dönemi: atlama olmaz

            glBindFramebuffer(GL_FRAMEBUFFER, 0)
            glClearColor(20 / 255f, 21 / 255f, 26 / 255f, 1f)
            glClear(GL_COLOR_BUFFER_BIT)
            if (halo == 0) return
            val pixel = resources.displayMetrics.density * 0.8f
            if (abs(drawnFor - s.rest) > 0.5f) { drawnFor = s.rest; grindDust(s.rest, pixel) }
            glViewport(0, 0, width, height)
            glUseProgram(halo)
            glActiveTexture(GL_TEXTURE0)
            glBindTexture(GL_TEXTURE_2D, dust)
            glUniform1i(at("dust"), 0)
            for ((name, value) in listOf("time" to time, "energy" to s.energy, "level" to s.level, "reveal" to s.reveal, "radius" to s.radius,
                "size" to s.radius / pixel, "phase" to phase, "moon" to s.moon, "bare" to 0f)) glUniform1f(at(name), value)
            glUniform2f(at("res"), width.toFloat(), height.toFloat())
            glUniform2f(at("center"), s.x, s.y)
            glUniform3f(at("ground"), 20 / 255f, 21 / 255f, 26 / 255f)
            glUniform3f(at("tint"), s.r, s.g, s.b)
            glDrawArrays(GL_TRIANGLES, 0, 3)
        }

        private fun at(name: String) = places.getOrPut(name) { glGetUniformLocation(halo, name) }

        /** Ayın tozu pahalı bir çizimdir ama hiç değişmez: yalnızca boyu değişince yeniden çizilir. */
        private fun grindDust(radius: Float, pixel: Float) {
            val side = min(ceil(2.04f * radius * 1.5f).toInt(), 2048)
            val made = IntArray(1)
            if (dust != 0) glDeleteTextures(1, intArrayOf(dust), 0)
            glGenTextures(1, made, 0)
            dust = made[0]
            glBindTexture(GL_TEXTURE_2D, dust)
            glTexStorage2D(GL_TEXTURE_2D, 32 - Integer.numberOfLeadingZeros(side), GL_RGBA8, side, side)
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR)
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE)
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE)
            glGenFramebuffers(1, made, 0)
            glBindFramebuffer(GL_FRAMEBUFFER, made[0])
            glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, dust, 0)
            glViewport(0, 0, side, side)
            glUseProgram(grind)
            glUniform1f(glGetUniformLocation(grind, "radius"), radius / pixel)
            glUniform1f(glGetUniformLocation(grind, "side"), side.toFloat())
            glDrawArrays(GL_TRIANGLES, 0, 3)
            glBindFramebuffer(GL_FRAMEBUFFER, 0)
            glDeleteFramebuffers(1, made, 0)
            glGenerateMipmap(GL_TEXTURE_2D)
        }

        private fun program(source: Int): Int {
            // Tek üçgen bütün ekranı örter; köşeleri tampon gerektirmez.
            val corners = "#version 300 es\nvoid main() { gl_Position = vec4(gl_VertexID == 1 ? 3.0 : -1.0, gl_VertexID == 2 ? 3.0 : -1.0, 0.0, 1.0); }"
            val text = resources.openRawResource(source).bufferedReader().use { it.readText() }
            val made = glCreateProgram()
            for ((kind, code) in listOf(GL_VERTEX_SHADER to corners, GL_FRAGMENT_SHADER to text)) {
                val shader = glCreateShader(kind)
                glShaderSource(shader, code)
                glCompileShader(shader)
                val ok = IntArray(1)
                glGetShaderiv(shader, GL_COMPILE_STATUS, ok, 0)
                if (ok[0] == 0) throw RuntimeException(glGetShaderInfoLog(shader))
                glAttachShader(made, shader)
                glDeleteShader(shader)
            }
            glLinkProgram(made)
            val ok = IntArray(1)
            glGetProgramiv(made, GL_LINK_STATUS, ok, 0)
            if (ok[0] == 0) throw RuntimeException(glGetProgramInfoLog(made))
            return made
        }
    }
}
