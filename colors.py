"""Ekran görüntüsünden atmosfer rengi seçme ve yumuşatma."""
import math

import numpy as np

BINS = 36  # her biri 10 derecelik renk tonu dilimi


class ColorPicker:
    """Düz ortalama yerine karedeki baskın canlı rengi bulur.

    vivid: 0 = ekrandaki doğal doygunluk, 1 = en canlı renk.
    """

    def __init__(self, vivid=0.85):
        self.vivid = vivid
        self.last_bin = None
        self.place = None

    def pick(self, bgr):
        """BGR uint8 kare -> (en parlak kanalı 1 olan RGB, 0-1 sahne parlaklığı)"""
        shape = bgr.shape[:2]
        if self.place is None or self.place[0] != shape:
            self.place = shape, _corner_weights(*shape)
        place = self.place[1]

        px = np.ascontiguousarray(bgr[:, :, :3]).astype(np.float32) / 255
        px = _blur3(px)  # karanlıktaki gürültü renk tonunu dağıtmasın
        px = px.reshape(-1, 3)[:, ::-1]  # RGB
        high = px.max(axis=1)
        chroma = high - px.min(axis=1)
        hue = _hue(px, high, chroma)
        linear = px ** 2.2

        # Küçük ama parlak bölgeler (patlama, neon) ışığı biraz yükseltsin.
        level = 0.7 * float(high.mean()) + 0.3 * float(np.percentile(high, 90))
        mean = _normalize((linear * place[:, None]).sum(axis=0) / place.sum())

        # Sahne ne kadar renkli? Karanlık sahnelerin rengi de sayılsın diye parlaklığa oranlanır.
        tint = float((chroma / (high + 0.08) * place).mean())
        punch = float((chroma * chroma / np.maximum(high, 1e-3) * place).mean())
        share = max(_ramp(tint, 0.04, 0.12), min(punch / 0.04, 1.0))
        if share <= 0:  # gri, beyaz veya siyah sahne
            self.last_bin = None
            return mean, level

        weight = chroma ** 1.15 * place  # canlı pikseller ağır basar
        bins = (hue / 360 * BINS).astype(int) % BINS
        hist = np.bincount(bins, weights=weight, minlength=BINS)
        near, far = np.roll(hist, 1) + np.roll(hist, -1), np.roll(hist, 2) + np.roll(hist, -2)
        hist = hist + near + 0.5 * far  # komşu tonlar birlikte oy versin
        peak = int(hist.argmax())
        # İki renk başa başken ışık gidip gelmesin: yenisi belirgin üstün değilse eskide kal.
        if self.last_bin is not None and hist[self.last_bin] >= 0.75 * hist[peak]:
            peak = self.last_bin
        self.last_bin = peak

        distance = np.abs(bins - peak)
        w = weight * (np.minimum(distance, BINS - distance) <= 2)
        # Pikselin parlaklığını çıkar: parlak can barı, tonu yakın karanlık sahneyi kaydırmasın.
        tone = (px / np.maximum(high, 0.02)[:, None]) ** 2.2
        dominant = _normalize((tone * w[:, None]).sum(axis=0) / max(float(w.sum()), 1e-6))
        color = _normalize(share * dominant + (1 - share) * mean)
        # Renge karışan beyazı çıkar: mat sahnelerin rengi de odada görünsün, gri gri kalsın.
        white = float(color.min())
        return _normalize(color - self.vivid * _ramp(1 - white, 0.04, 0.20) * white), level


def _blur3(img):
    """3x3 ortalama."""
    for axis in (0, 1):
        pad = [(1, 1) if a == axis else (0, 0) for a in range(3)]
        p = np.moveaxis(np.pad(img, pad, mode="reflect"), axis, 0)
        img = np.moveaxis((p[:-2] + p[1:-1] + p[2:]) / 3, 0, axis)
    return img


def _hue(rgb, high, chroma):
    r, g, b = rgb[:, 0], rgb[:, 1], rgb[:, 2]
    d = np.maximum(chroma, 1e-6)
    return np.where(high == r, (g - b) / d % 6, np.where(high == g, (b - r) / d + 2, (r - g) / d + 4)) * 60


def _corner_weights(height, width):
    """Can barı, harita gibi arayüz öğeleri köşelerde durur; oraların etkisi %20'ye iner."""
    y = np.abs(np.linspace(-1, 1, height, dtype=np.float32))[:, None]
    x = np.abs(np.linspace(-1, 1, width, dtype=np.float32))[None, :]
    return (1 - 0.8 * np.minimum(x * y / 0.35, 1) ** 2).ravel()


def _ramp(value, low, high):
    return min(max((value - low) / (high - low), 0.0), 1.0)


def _normalize(rgb):
    top = float(rgb.max())
    return rgb / top if top > 1e-5 else np.ones(3, dtype=np.float32)


class Smoother:
    """Küçük değişimlerde yavaş ve akıcı, ani sahne değişimlerinde hızlı."""

    def __init__(self, slow=0.40, fast=0.08):
        self.slow, self.fast = slow, fast
        self.value = None

    def step(self, target, dt):
        target = np.asarray(target, dtype=np.float64)
        if self.value is None:
            self.value = target.copy()
            return self.value
        jump = min(float(np.abs(target - self.value).max()) / 0.5, 1.0)
        tau = self.slow + (self.fast - self.slow) * jump
        self.value = self.value + (target - self.value) * (1 - math.exp(-dt / tau))
        return self.value
