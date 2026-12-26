#version 300 es
// Masaüstündeki ui/kit/halo.frag dosyasının telefon hâli; ikisi aynı ayı çizer. Burada ayın içinde tek söz var, toz yalnız onun çevresinde açılır.
precision highp float;
precision highp sampler2D;
// Karanlık odadaki ışık halkası: üç ince iplik, çevresinde hâle, odaya düşen ışık.
layout(location = 0) out vec4 fragColor;
uniform float time;
uniform float energy;   // 0 kapalı, 1 açık
uniform float level;    // ampulün parlaklığı 0-1
uniform float reveal;   // açılışta halkanın çizilmesi 0-1
uniform float radius;   // piksel
uniform float size;     // yarıçapın masaüstündeki karşılığı: telefon pikseli çok daha küçüktür
uniform float phase;    // ay evresi: 0 yeni ay, 0.5 ilk dördün, 1 dolunay, 1.5 son dördün, 2 yeni ay
uniform float moon;     // ay yüzeyinin gücü
uniform float bare;     // 1: üstünde yazı yok, ortası da aydınlık
uniform vec2 res;
uniform vec2 center;    // sol üstten
uniform vec3 ground;
uniform vec3 tint;
uniform sampler2D dust; // dust.glsl'in bir kez çizdiği ay yüzü

// x: ışık tozu, y: altındaki ince tül, z: burası aydınlık yarıda mı
vec3 moonlight(vec2 p, float r) {
    vec2 m = vec2(p.x * 0.9135 - p.y * 0.4067, -p.x * 0.4067 - p.y * 0.9135);
    // Güneş ayın çevresinde döner: dolarken sağdan, küçülürken soldan vurur.
    float turn = 3.14159265 * (1.0 - phase);
    float sun = m.x * sin(turn) + sqrt(max(1.0 - r * r, 0.0)) * cos(turn);
    // Evreyi tozun altındaki kesintisiz ışık çizer: gölge sınırı belli, aydınlık yarı baştan başa aydınlık.
    float lit = smoothstep(-0.05, 0.07, sun);
    float day = smoothstep(-0.06, 0.26, sun);
    // Toz, ortadaki sözün çevresinde açılır; ışık açılmaz, yoksa orası gölge sanılır.
    float hush = mix(smoothstep(0.55, 1.25, length(vec2(p.x / 0.54, p.y / 0.19))), 1.0, bare);
    vec4 s = texture(dust, p / 2.04 + 0.5);
    // Taneler gölgeye doğru tek tek söner; her biri kendi hızında hafifçe pırıldar.
    float on = smoothstep(0.0, 0.16, day * mix(0.16, 1.0, hush) - s.b);
    float blink = 0.84 + 0.16 * sin(time * 0.1 * floor(4.0 + 9.0 * fract(s.b * 57.0)) + s.b * 190.0);
    float edge = smoothstep(1.0, 0.985, r);
    float veil = s.g / 0.7 * lit * mix(0.78, 1.0, smoothstep(0.0, 0.8, sun)) * mix(0.86, 1.0, hush) * mix(0.72, 0.62, energy);
    return vec3(s.r * on * blink * edge, veil * edge, lit);
}

// Telefonu yormasın: pahalı hesap yalnız halkanın yakınında yapılır.
void main() {
    vec2 p = (vec2(gl_FragCoord.x, res.y - gl_FragCoord.y) - center) / radius;
    float r = max(length(p), 1e-4);
    float d = r - 1.0;
    vec2 dir = p / r;

    // Halka tepeden başlayıp iki yandan kapanır.
    float drawn = 1.0;
    if (reveal < 1.0) {
        float side = abs(atan(p.x, -p.y)) / 3.14159265;
        drawn = smoothstep(side - 0.04, side + 0.04, reveal * 1.08);
    }

    float strands = 0.0;
    if (d > -0.06 && d < 0.15) {
        float a = atan(p.y, p.x);
        float px = sqrt(max(size / 158.0, 1.0)) / size;
        float amp = mix(0.010, 0.050, energy) * pow(158.0 / max(size, 158.0), 0.35);  // büyük halkada dalga abartılmasın
        for (int i = 0; i < 3; i++) {
            float k = float(i) * 2.1;
            // İkili dalga halkayı yumurta gibi gösterir, o yüzden en zayıfı.
            float w = sin(2.0 * a + time * 0.55 + k) * 0.28
                    + sin(3.0 * a - time * 0.40 + k * 2.3) * 0.32
                    + sin(5.0 * a + time * 0.70 + k * 4.1) * 0.22;
            // Teller ayın içine girmez: ana çizgi neredeyse durur, ötekiler dışında süzülür.
            float e = d - (i == 0 ? w * 0.22 : (w + 0.72) * (0.40 + 0.40 * float(i))) * amp;
            float thick = (i == 0 ? 1.5 : 0.9) * px;
            strands += (i == 0 ? 0.95 : 0.42) * exp(-e * e / (thick * thick));
        }
    }
    // Işık halkanın üzerinde yavaşça dolaşır: sin(açı - zaman)
    float t = time * 0.35;
    float drift = 0.80 + 0.20 * (dir.y * cos(t) - dir.x * sin(t));

    float power = mix(0.42, 0.55 + 0.60 * level, energy);
    float glow = exp(-abs(d) * (d < 0.0 ? 8.0 : 5.0)) * 0.34;
    float spill = exp(-max(d, 0.0) * 1.25) * smoothstep(-1.1, 0.4, d) * mix(0.12, 0.22, energy);
    vec3 face = vec3(0.0);
    if (r < 1.0) {
        vec3 m = moonlight(p, r);
        // Ay halkadan daha az renkli: üzerine ışık vurmuş taş. En parlak taneler beyaza yaklaşır.
        vec3 stone = mix(tint, vec3(dot(tint, vec3(0.30, 0.59, 0.11))), 0.38);
        vec3 spark = mix(stone, vec3(dot(tint, vec3(0.34))) + 0.30 * tint, 0.65 * m.x);
        face = (spark * m.x * 2.3 + stone * m.y) * moon * mix(1.5, 1.55, energy);
        // Işık açıkken halkanın içe vuran parıltısı ayı örtmesin: evre okunsun.
        glow *= 1.0 - energy * mix(0.86, 0.80, m.z) * smoothstep(0.0, 0.06, -d);
    }

    vec3 light = tint * (strands * drift * (0.75 + 0.25 * power)
                             + (glow * drift + spill) * power) * drawn + face * drawn;
    vec3 color = ground + light * (1.0 - ground * 0.6);
    // Koyu tonlarda basamak oluşmasın.
    color += (fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715)))) - 0.5) / 255.0;
    fragColor = vec4(color, 1.0);
}
