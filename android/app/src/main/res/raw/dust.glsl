#version 300 es
// Masaüstündeki ui/kit/dust.frag dosyasının telefon hâli; ikisi aynı ayı çizer.
precision highp float;
precision highp sampler2D;
// Ayın yüzü: binlerce ince ışık tozu. Bir kez çizilip saklanır; evreyi ve pırıltıyı halo.glsl verir.
// Çıktı: r tanenin parlaklığı, g tozun altındaki tülün açıklığı, b tanenin yanması için gereken ışık.
layout(location = 0) out vec4 fragColor;
uniform float radius;   // ayın yarıçapının masaüstündeki karşılığı
uniform float side;     // çizilen karenin kenarı, piksel

float hash(vec2 p) {
    vec3 q = fract(vec3(p.xyx) * 0.1031);
    q += dot(q, q.yzx + 33.33);
    return fract((q.x + q.y) * q.z);
}

float noise(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y);
}

// Gerçek ayın denizleri: merkez ve yarıçaplar, kuzey yukarıda.
const int SEAS = 13;
const vec4 sea[SEAS] = vec4[SEAS](
    vec4(-0.26,  0.49, 0.27, 0.23), vec4( 0.24,  0.44, 0.17, 0.15), vec4( 0.42,  0.15, 0.22, 0.15),
    vec4( 0.79,  0.29, 0.07, 0.10), vec4( 0.70, -0.08, 0.10, 0.16), vec4( 0.50, -0.25, 0.09, 0.09),
    vec4(-0.64,  0.26, 0.15, 0.30), vec4(-0.56, -0.02, 0.16, 0.18), vec4(-0.33, -0.08, 0.20, 0.10),
    vec4(-0.22, -0.34, 0.18, 0.13), vec4(-0.58, -0.40, 0.10, 0.10), vec4( 0.05,  0.20, 0.10, 0.06),
    vec4( 0.00,  0.80, 0.34, 0.03));

// 0 kara, 1 deniz; kıyılar sis gibi dağılır, komşu denizler birbirine akar.
float maria(vec2 m) {
    vec2 a = vec2(noise(m * 3.1 + 5.0), noise(m * 3.1 + 21.0)) - 0.5;
    vec2 b = vec2(noise(m * 8.3 + 3.0), noise(m * 8.3 + 37.0)) - 0.5;
    vec2 v = m + a * 0.10 + b * 0.06;
    float sum = 0.0;
    for (int i = 0; i < SEAS; i++) {
        vec2 k = (v - sea[i].xy) / sea[i].zw;
        sum += exp(-(length(k) - 1.0) * min(sea[i].z, sea[i].w) * 19.0);
    }
    return smoothstep(0.11, -0.13, -log(max(sum, 1e-6)) / 19.0);
}

void main() {
    vec2 p = (gl_FragCoord.xy / side - 0.5) * 2.04;
    float r = length(p);
    if (r > 1.0) {
        fragColor = vec4(0.0, 0.0, 1.0, 1.0);
        return;
    }
    vec2 m = vec2(p.x * 0.9135 - p.y * 0.4067, -p.x * 0.4067 - p.y * 0.9135);
    float seas = maria(m);

    float land = (1.0 - 0.80 * seas) * (0.62 + 0.42 * noise(m * 6.0 + 9.0));

    // Ay küredir: taneler kenara doğru sıklaşır.
    float ball = mix(1.0, asin(min(r, 0.999)) / max(r, 1e-3), 0.62);
    float grid = clamp(radius / 4.7, 34.0, 92.0);
    vec2 q = m * ball * grid;
    float unit = radius / grid;             // bir hücrenin eni, piksel
    float grain = 0.0, need = 1.0, nearest = 1e9;
    for (int k = 0; k < 3; k++) {
        vec2 cell = floor(q);
        vec2 at = 0.5 + 0.68 * (vec2(hash(cell + 3.1), hash(cell + 71.7)) - 0.5);
        float rare = hash(cell + 29.0);
        rare = pow(rare, 6.0);              // çoğu silik ve küçük, pek azı parlak
        float size = 0.24 + 0.66 * rare + 0.12 * hash(cell + 5.0);
        float dist = length(fract(q) - at) * unit;
        grain = max(grain, (0.26 + 0.74 * rare) * smoothstep(size + 0.45, size - 0.45, dist));
        if (dist < nearest) {
            nearest = dist;
            need = hash(cell + 11.0 + float(k) * 7.0) * 0.96 / max(land, 0.02);
        }
        q = mat2(0.788, 0.616, -0.616, 0.788) * q * 1.37 + 17.3;    // her kat başka açıda: dizi görünmesin
        unit /= 1.37;
    }
    // Denizler gölgeyle karışmasın diye tülde yalnız hafifçe koyudur; asıl farkı tozun seyrekliği verir.
    float veil = (1.0 - 0.34 * seas) * (0.90 + 0.20 * noise(m * 3.7 + 60.0));
    fragColor = vec4(grain, clamp(veil * 0.7, 0.0, 1.0), clamp(need, 0.0, 1.0), 1.0);
}
