"""Kurulum penceresinin çizimlerini uygulamanın kendi ayından üretir -> installer/*.png

Ölçü: 640x440 pencere, bir buçuk kat büyük. moon.png alt alta karelerdir: hilalden dolunaya.
Dıştaki iki teli kurulum canlı çizer; o yüzden burada yalnız ana halkayla çizilir (qsb gerekir, bkz. QSB).
"""
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PySide6.QtCore import QEventLoop, Qt, QTimer, QUrl
from PySide6.QtGui import QGuiApplication, QImage
from PySide6.QtQuick import QQuickItem, QQuickView

ROOT = Path(__file__).resolve().parent.parent
QSB = ROOT / "build" / "qsb" / "qsb.exe"
SCALE, SIZE, CENTER, RADIUS = 1.5, (640, 440), (320, 182), 122
FACE, STEPS, FIRST = 248, 33, 0.24  # karenin kenarı, kare sayısı, ilk evre
QML = """
import QtQuick
import kit
Item {
    Halo {
        objectName: "halo"
        anchors.fill: parent
        fragmentShader: "%s"
        lively: false; motion: false
        center: Qt.point(%f, %f); radius: %f; dustRadius: radius
        phaseTarget: phase; target: level
        time: 40
        moon: 0.26 + 0.05 * energy
    }
    Wordmark { objectName: "name"; x: %f; y: %f; zoom: %f }
}
"""


def indexed(pictures, path):
    """Resimleri alt alta, 256 renkli tek PNG olarak yazar: renkler tek bir ışığın tonları olduğundan parlaklık yeter."""
    rgb = np.concatenate(pictures).astype(np.float64)
    tone = np.rint(rgb @ (0.299, 0.587, 0.114)).astype(np.uint8)
    count = np.maximum(np.bincount(tone.ravel(), minlength=256), 1)
    table = np.stack([np.bincount(tone.ravel(), rgb[..., c].ravel(), 256) / count for c in range(3)], 1)
    image = QImage(tone.tobytes(), tone.shape[1], tone.shape[0], tone.shape[1], QImage.Format.Format_Indexed8)
    image.setColorTable([0xFF000000 | int(r) << 16 | int(g) << 8 | int(b) for r, g, b in np.rint(table)])
    image.save(str(path), "PNG", 0)
    print(path.name, image.width(), image.height(), "en büyük renk farkı", round(float(np.abs(table[tone] - rgb).max()), 1))


# --- Toz filmleri: siyah üstüne ışık. Kurulum bunları sahnenin üstüne ekler. ---
W, H = SIZE
TINT = np.array([0xC4, 0xD0, 0xE6]) / 255
OPENING, SWEEP, MEET = 32, 1.70, 2.85  # açılışın karesi/saniye; iki ışığın yola çıkışı ve buluşması
STREAM, LOOP = 20, 48  # kurulum sürerken aya akan toz: kare/saniye, döngüdeki kare


def within(x, start, end):
    return np.clip((x - start) / (end - start), 0, 1)


def soft(x):
    return x * x * (3 - 2 * x)


def glide(x):
    return np.where(x < 0.5, 4 * x**3, 1 - (2 - 2 * x) ** 3 / 2)


def splat(x, y, light):
    """Taneleri dört komşu noktaya paylaştırır: yarım noktalık hareket bile akıcı görünür."""
    image = np.zeros(W * H)
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    for dx in (0, 1):
        for dy in (0, 1):
            share = light * np.abs(1 - dx - (x - x0)) * np.abs(1 - dy - (y - y0))
            ok = (x0 + dx >= 0) & (x0 + dx < W) & (y0 + dy >= 0) & (y0 + dy < H)
            image += np.bincount(((y0 + dy) * W + x0 + dx)[ok], share[ok], W * H)
    return image.reshape(H, W)


ROOMY = H + 40, W + 40  # kenar payı: üstten taşan parıltı alttan geri girmesin
fy, fx = np.meshgrid(np.fft.fftfreq(ROOMY[0]), np.fft.rfftfreq(ROOMY[1]), indexing="ij")
BLOOM = sum(k * np.exp(-2 * (np.pi * s) ** 2 * (fx * fx + fy * fy)) for s, k in ((0.45, 1.0), (1.8, 1.3), (6.0, 2.2)))


def film(frames, limits, path):
    """limits: o karede bu noktaya en çok ne kadar ışık eklenebilir (toplam 255'i aşarsa Windows başa sarar)."""
    out = [np.minimum(255 * (1 - np.exp(-np.maximum(np.fft.irfft2(np.fft.rfft2(f, ROOMY) * BLOOM, ROOMY)[:H, :W], 0))), limit) for f, limit in zip(frames, limits)]
    v = np.arange(256)[:, None] / 255
    table = np.floor(255 * v * (TINT + (1 - TINT) * v)).astype(int)
    data = np.concatenate(out).astype(np.uint8)
    image = QImage(data.tobytes(), W, len(data), W, QImage.Format.Format_Indexed8)
    image.setColorTable([0xFF000000 | int(r) << 16 | int(g) << 8 | int(b) for r, g, b in table])
    image.save(str(path), "PNG", 0)
    print(path.name, len(out), "kare, en parlak", max(int(o.max()) for o in out))


def dust(scene, brightest):
    """scene: hilalin SCALE kat büyük resmi, brightest: her noktanın alabileceği en parlak hâl.
    Tozlar hilalin gerçek tanelerine ve halkaya konar."""
    dice = np.random.default_rng(26)
    tone = scene.max(axis=2).astype(float)
    step = (np.arange(H) * SCALE).astype(int)[:, None], (np.arange(W) * SCALE).astype(int)[None, :]
    top = brightest.max(axis=2).astype(float)
    near = np.max([np.roll(top, (a, b), (0, 1)) for a in range(-2, 5) for b in range(-2, 5)], axis=0)[step]
    room = np.maximum(170 - near, 0) * 1.2  # Windows küçültürken parlak kenarları biraz daha parlatır: oralara hiç ekleme

    n = 2600
    gy, gx = np.mgrid[0:tone.shape[0], 0:tone.shape[1]] / SCALE
    inside = np.hypot(gx - CENTER[0], gy - CENTER[1]) < RADIUS * 0.965
    grain = np.maximum(tone - (np.roll(tone, 3, 0) + np.roll(tone, -3, 0) + np.roll(tone, 3, 1) + np.roll(tone, -3, 1)) / 4 - 6, 0) * inside
    pick = dice.choice(grain.size, n, p=grain.ravel() / grain.sum())
    px, py = gx.ravel()[pick] - CENTER[0], gy.ravel()[pick] - CENTER[1]
    ring = dice.uniform(0, 2 * np.pi, n)
    end_r = np.concatenate([np.hypot(px, py) / RADIUS, dice.normal(1.0, 0.004, n)])
    end_a = np.concatenate([np.arctan2(py, px), ring])
    count = 2 * n
    side = np.abs(np.arctan2(np.cos(end_a), -np.sin(end_a))) / np.pi
    far = 1.15 + 2.1 * dice.random(count) ** 0.8
    swirl = 0.9 + 0.75 * (far - 1) + 0.4 * dice.random(count)
    passes = SWEEP + (MEET - SWEEP) * np.interp(side, soft(np.linspace(0, 1, 200)), np.linspace(0, 1, 200))
    land = np.minimum(1.35 + 1.0 * dice.random(count), passes - 0.04)
    leave = np.maximum(land - 1.0 - 0.5 * dice.random(count), 0.2)
    born = 0.55 * dice.random(count)
    light = 0.10 + 0.95 * dice.random(count) ** 5
    beat, shift = dice.uniform(3, 9, count), dice.uniform(0, 6.28, count)

    def opening(t):
        p = glide(within(t, leave, land))
        a = end_a - swirl * (1 - p) - 0.10 * np.maximum(land - t, 0)
        r = (end_r + (far - end_r) * (1 - p)) * RADIUS
        flight = np.where(t > land, 0.42 + 1.6 * np.exp(-np.maximum(t - land, 0) / 0.16), 1.5 + 3.2 * np.sin(np.pi * within(t, leave, land)) ** 0.7)  # hızlanan taneye yayılan ışığını geri ver
        glow = light * flight * within(t, born, born + 0.5) * (0.75 + 0.25 * np.sin(beat * t + shift))
        return splat(CENTER[0] + r * np.cos(a), CENTER[1] + r * np.sin(a), glow)

    times = np.arange(int((MEET + 0.1) * OPENING)) / OPENING
    blur = np.linspace(-0.5, 0.5, 25) * 1.1 / OPENING  # kare içindeki hareket: ince iz
    film([np.mean([opening(t + b) for b in blur], axis=0) * 1.15 for t in times],
         [np.full((H, W), 195.0)] * len(times), ROOT / "installer/opening.png")

    count = 1300
    a1, phase = dice.uniform(0, 2 * np.pi, count), dice.random(count)
    far = 1.35 + 1.5 * dice.random(count)
    swirl = 0.7 + 0.6 * (far - 1) + 0.3 * dice.random(count)
    light = 0.10 + 0.8 * dice.random(count) ** 5

    def stream(t):
        p = (t + phase) % 1
        q = p**1.7
        a, r = a1 - swirl * (1 - q), 1.035 + (far - 1.035) * (1 - q)
        return splat(CENTER[0] + RADIUS * r * np.cos(a), CENTER[1] + RADIUS * r * np.sin(a), 2.9 * light * within(p, 0, 0.35) * within(1 - p, 0, 0.06))

    film([np.mean([stream((i + b) / LOOP) for b in np.linspace(-0.6, 0.6, 21)], axis=0) * 1.1 for i in range(LOOP)], [room] * LOOP, ROOT / "installer/stream.png")


def main():
    app = QGuiApplication(sys.argv)
    with tempfile.TemporaryDirectory() as d:
        shader = Path(d) / "ring.frag"
        code = (ROOT / "ui/kit/halo.frag").read_text(encoding="utf-8")
        assert code.count("i < 3") == 1
        shader.write_text(code.replace("i < 3", "i < 1"), encoding="utf-8")
        subprocess.run([QSB, "--glsl", "120,150", "--hlsl", "50", "-o", f"{shader}.qsb", shader], check=True)
        (Path(d) / "scene.qml").write_text(QML % (QUrl.fromLocalFile(f"{shader}.qsb").toString(), *(n * SCALE for n in (*CENTER, RADIUS, 30, 26)),
                                                  SCALE * 0.92), encoding="utf-8")
        view = QQuickView()
        view.engine().addImportPath(str(ROOT / "ui"))
        view.setFlags(Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowDoesNotAcceptFocus | Qt.WindowType.WindowStaysOnBottomHint)
        view.setSource(QUrl.fromLocalFile(str(Path(d) / "scene.qml")))
        w, h = (int(n * SCALE) for n in SIZE)
        view.setMinimumSize(view.minimumSize().expandedTo(view.size()))
        view.resize(w, h)
        view.rootObject().setWidth(w)
        view.rootObject().setHeight(h)
        left = min((s.geometry() for s in app.screens()), key=lambda g: g.x())
        view.setPosition(left.x() - w + 2, left.y() + 40)  # yalnız iki piksel ekranda: gerçekten çizilsin, göze batmasın
        view.show()
        halo = view.rootObject().findChild(QQuickItem, "halo")

        def wait(ms):
            loop = QEventLoop()
            QTimer.singleShot(ms, loop.quit)
            loop.exec()

        def shoot(**values):
            for name, value in values.items():
                halo.setProperty(name, value)
            wait(60)
            image = view.grabWindow().convertToFormat(QImage.Format.Format_RGB888)
            assert (image.width(), image.height()) == (w, h), (image.width(), image.height())
            return np.frombuffer(image.constBits(), np.uint8).reshape(h, image.bytesPerLine())[:, :w * 3].reshape(h, w, 3).copy()

        wait(700)
        x, y = (int((c - FACE / 2) * SCALE) for c in CENTER)
        side = int(FACE * SCALE)
        name = view.rootObject().findChild(QQuickItem, "name")
        with_name = shoot(phase=FIRST)
        indexed([with_name[27:87, 30:210]], ROOT / "installer/name.png")  # 120x40'lık köşe
        name.setVisible(False)
        faces = [shoot(phase=FIRST + (1 - FIRST) * i / (STEPS - 1)) for i in range(STEPS)]
        indexed(faces[:1], ROOT / "installer/scene.png")
        indexed([f[y:y + side, x:x + side] for f in faces], ROOT / "installer/moon.png")
        name.setVisible(True)
        lit = shoot(phase=1, energy=1, level=0.7, tint="#E0B88E")
        indexed([lit], ROOT / "installer/lit.png")
        dust(faces[0], np.maximum(with_name, lit))


if __name__ == "__main__":
    main()
