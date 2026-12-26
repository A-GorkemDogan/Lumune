"""Ayın bugünkü evresi. İnternet gerekmez, bilgisayarın saatinden hesaplanır."""
import math
import time


def phase(when=None):
    """0 yeni ay, 0.5 ilk dördün, 1 dolunay, 1.5 son dördün; 2'ye varınca yeniden 0.

    when: Unix zamanı (saniye); verilmezse şu an.
    Ay ile Güneş arasındaki açı, J. Meeus "Astronomical Algorithms" bölüm 48.
    """
    t = ((time.time() if when is None else when) / 86400 + 2440587.5 - 2451545) / 36525
    d = math.radians(297.8501921 + 445267.1114034 * t - 0.0018819 * t * t)  # ortalama uzaklık
    sun = math.radians(357.5291092 + 35999.0502909 * t)
    moon = math.radians(134.9633964 + 477198.8675055 * t + 0.0087414 * t * t)
    angle = math.degrees(d) + (6.289 * math.sin(moon) - 2.100 * math.sin(sun) + 1.274 * math.sin(2 * d - moon)
                               + 0.658 * math.sin(2 * d) + 0.214 * math.sin(2 * moon) + 0.110 * math.sin(d))
    return angle % 360 / 180
