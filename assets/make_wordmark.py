"""ui/kit/Wordmark.qml dosyasını yazar: "lumune", her kemeri bir hilal olan harflerle (uçları ince, ortası dolgun)."""
import math
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF
from PySide6.QtGui import QPainterPath

THIN, THICK = 1.35, 2.7  # çizginin en ince ve en dolgun yeri
R, X, UP, GAP = 6.6, 15.4, 25.0, 5.6  # kemer yarıçapı, küçük harf boyu, l'nin boyu, harf arası
CUT = 38  # e'nin ağzı, derece


def stem(x, top, bottom):
    p = QPainterPath()
    p.addRoundedRect(QRectF(x, top, THIN, bottom - top), THIN / 2, THIN / 2)
    return p


def crescent(x, y, side):
    """side 1: u'nun altı, -1: n'nin üstü. x sol uç, y uçların yüksekliği."""
    p = QPainterPath()
    outer = QRectF(x, y - R, 2 * R, 2 * R)
    p.arcMoveTo(outer, 180)
    p.arcTo(outer, 180, 180 * side)
    p.lineTo(x + 2 * R - THIN, y)
    p.arcTo(outer.adjusted(THIN, THICK, -THIN, -THICK), 0, -180 * side)
    p.closeSubpath()
    return p


def u(x):
    low = -R + 0.6
    return stem(x, -X, low).united(crescent(x, -R, 1)).united(stem(x + 2 * R - THIN, -X, low)), x + 2 * R


def arches(x, count):
    high, p = -X + R, stem(x, -X + R - 0.6, 0)
    for _ in range(count):
        p = p.united(crescent(x, high, -1)).united(stem(x + 2 * R - THIN, high - 0.6, 0))
        x += 2 * R - THIN
    return p, x + THIN


def e(x):
    half, thin, p, hole, mouth, bar = X / 2, THIN / 2, QPainterPath(), QPainterPath(), QPainterPath(), QPainterPath()
    middle = QPointF(x + half, -half)
    p.addEllipse(middle, half, half)
    hole.addEllipse(middle + QPointF((THICK - THIN) / 2, 0), half - (THICK + THIN) / 2, half - THIN * 1.05)
    far = 3 * half
    mouth.moveTo(middle + QPointF(0, thin))
    mouth.lineTo(middle + QPointF(far, thin))
    mouth.lineTo(middle + QPointF(far * math.cos(math.radians(CUT)), far * math.sin(math.radians(CUT))))
    mouth.closeSubpath()
    bar.addRect(QRectF(x + THICK * 0.6, -half - thin, X - THICK * 0.6 - THIN * 0.2, THIN))
    return p.subtracted(hole).subtracted(mouth).united(bar), x + X


def word():
    p, x = stem(0, -UP, 0), THIN + GAP
    for letter in (u, lambda at: arches(at, 2), u, lambda at: arches(at, 1), e):
        shape, x = letter(x)
        p.addPath(shape)
        x += GAP
    return p.translated(0, UP), x - GAP


def svg(path):
    out, i = [], 0
    n = lambda *points: " ".join(f"{v:.2f}".rstrip("0").rstrip(".") for q in points for v in (q.x, q.y))  # noqa: E731
    while i < path.elementCount():
        a = path.elementAt(i)
        if a.isCurveTo():
            out.append("C" + n(a, path.elementAt(i + 1), path.elementAt(i + 2)))
            i += 2
        else:
            out.append(("M" if a.isMoveTo() else "L") + n(a))
        i += 1
    return "".join(out)


if __name__ == "__main__":
    path, width = word()
    target = Path(__file__).resolve().parents[1] / "ui" / "kit" / "Wordmark.qml"
    target.write_text(f'''import QtQuick

// Uygulamanın adı; her kemeri bir hilal. Bu dosyayı assets/make_wordmark.py yazar, elle değiştirme.
Canvas {{
    id: root
    property real zoom: 1
    width: Math.ceil({width + 1:.2f} * zoom)
    height: Math.ceil({UP + 1:.2f} * zoom)
    onZoomChanged: requestPaint()
    Accessible.role: Accessible.StaticText
    Accessible.name: "Lumune"
    Path {{
        id: letters
        PathSvg {{ path: "{svg(path)}" }}
    }}
    onPaint: {{
        const c = getContext("2d")
        c.reset()
        c.scale(zoom, zoom)
        c.fillStyle = Theme.text
        c.path = letters
        c.fill()
    }}
}}
''', encoding="utf-8")
    print(f"{width:.1f} x {UP:.0f}", target.stat().st_size, "bayt")
