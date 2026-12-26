"""Akış: ışığın seçilen renkler arasında kendiliğinden dolaşması.

Işık her renkte bekler. Sonraki renk uzaksa ona parlakken karışmaz, çünkü arada istenmeyen bir renk doğar (kırmızı ile mavi arasında mor):
önce kendi renginde kısılır, rengini loşken ağır ağır değiştirir, yeni renginde açılır. Yakınsa doğrudan ona süzülür.
Loşken değişim ani olursa göze batıyor; süreler gerçek lambada bakılarak seçildi.

Geçişi lamba kendi başına sürdürür, bilgisayar ve telefon kapansa da durmaz. Lambaya giden dizi aynı zamanda habercidir:
telefondaki Lumune onu okuyup aynı renkleri, aynı hızı gösterir. Lamba dizinin yalnızca başını geri okuttuğu için her bekleme adımının
lambanın bakmadığı iki sayısına bir not konur: üç sonraki renk ve "kaç renk var, kaçıncısındayız".
Kuralların aynısı telefonda core/Flow.kt içindedir; biri değişirse öteki de değişmeli.
"""
import colorsys
from dataclasses import dataclass, field, replace

FEWEST, MOST = 2, 6           # renk sayısı
FASTEST, SLOWEST = 1.0, 300.0  # bir renkten ötekine kaç saniye
ROOM = 255                    # lamba dizinin ancak bu kadarını geri okutur
LONGEST = 431                 # gerçek lambanın kabul ettiği görülen en uzun dizi
FAR = 43                      # tonlar renk çemberinde bu kadar dereceden uzaksa kısılarak geçilir
QUICK = 300                   # ayar değişince ilk adım kısa sürer: sonucu hemen görülsün

PALETTES = (                  # (ton, canlılık)
    ((0.42, 0.90), (0.50, 0.85), (0.72, 0.80), (0.86, 0.70)),  # kuzey ışığı
    ((0.09, 0.95), (0.02, 0.90), (0.93, 0.75), (0.78, 0.70)),  # gün batımı
    ((0.47, 0.75), (0.52, 0.85), (0.58, 0.92), (0.64, 0.90)),  # okyanus
    ((0.01, 1.00), (0.06, 0.95), (0.10, 0.88), (0.04, 0.98)),  # köz
)


def lamp_rgb(hue, sat):
    """Göz ile lamba parlaklığı aynı ölçmez, o yüzden 2.2 üssü."""
    r, g, b = (int(c ** 2.2 * 255 + 0.5) for c in colorsys.hsv_to_rgb(hue, sat, 1.0))
    return r << 16 | g << 8 | b


def hue_sat(value):
    raw = [(value >> shift & 255) / 255 for shift in (16, 8, 0)]
    return colorsys.rgb_to_hsv(*((c / (max(raw) or 1.0)) ** (1 / 2.2) for c in raw))[:2]


@dataclass(frozen=True)
class Step:
    """ms içinde bu renge varılır. place: renkler arasındaki yeri; 1.5, ikinci ile üçüncü rengin ortası.
    note: bekleme adımıysa lambanın bakmadığı iki sayı; ışık olduğu gibi kalır."""
    ms: int
    rgb: int
    bright: int
    place: float
    note: tuple | None = None


def between(a, b, k):
    """a renginden b'ye giderken yolun k kadarındaki ton, renk çemberinin kısa yanından."""
    turn = (b[0] - a[0] + 0.5) % 1 - 0.5
    return (a[0] + turn * k) % 1, a[1] + (b[1] - a[1]) * k


def _gap(a, b):
    """İki rengin çemberdeki uzaklığı, derece; biri beyaza yakınsa arada yabancı ton doğmaz."""
    a, b = hue_sat(a), hue_sat(b)
    return int(abs((b[0] - a[0] + 0.5) % 1 - 0.5) * 360 + 0.5) if min(a[1], b[1]) >= 0.15 else 0


@dataclass(frozen=True)
class Flow:
    colors: tuple
    pace: float = 8.0
    bright: int = 60
    focus: float | None = field(default=None, compare=False)  # yeni değişen renk: önce o görünsün

    @property
    def dips(self):
        """Hangi renkten sonra kısılarak geçilir. Dizi lambaya sığmayacaksa en yakın renkler doğrudan geçer."""
        rgbs = [lamp_rgb(*c) for c in self.colors]
        gaps = [_gap(a, b) for a, b in zip(rgbs, rgbs[1:] + rgbs[:1])]
        dips = [gap > FAR for gap in gaps]
        while any(dips) and len(encode(self._path(rgbs, dips))) > LONGEST:
            dips[min((i for i, dip in enumerate(dips) if dip), key=lambda i: gaps[i])] = False
        return dips

    def _path(self, rgbs, dips):
        """Bir tur: ilk renge varış, bekleme, sonrakine geçiş..."""
        n, whole = len(rgbs), min(max(int(self.pace * 20 + 0.5) * 50, 1000), 300_000)
        steps = []
        for i, (a, dip) in enumerate(zip(rgbs, dips)):
            b, bright, note = rgbs[(i + 1) % n], self.bright, (rgbs[(i + 3) % n], n * 10 + i)
            if dip:
                low = max(bright // 4, 1)
                move = min(whole * 42 // 1000 * 10, 4000)
                turn = move * 31 // 1000 * 10
                down = (move - turn) * 48 // 1000 * 10
                steps += [Step(whole - move, a, bright, float(i), note), Step(down, a, low, i + down / move),
                          Step(turn, b, low, i + (down + turn) / move), Step(move - turn - down, b, bright, float((i + 1) % n))]
            else:
                move = whole // 20 * 10
                steps += [Step(whole - move, a, bright, float(i), note), Step(move, b, bright, float((i + 1) % n))]
        return steps[-1:] + steps[:-1]

    def steps(self, place=0.0, quick=False):
        """Işık place'teyken yollanacak adımlar. quick: ilk adım, oradaki rengi hemen gösterir."""
        path, n = self._path([lamp_rgb(*c) for c in self.colors], self.dips), len(self.colors)
        place %= n
        i = int(place)
        k = place - i
        here = next(j for j, s in enumerate(path) if not s.note and s.place == i)
        there = next((j for j in range(here + 1, len(path)) if not path[j].note and path[j].place == i + 1), len(path))
        after = next((j for j in range(here + 2, there) if path[j].place > place), there)
        if k < 0.001 or quick and (after < there and after == here + 2 or there == here + 2 and k < 0.5):
            after = here
        elif quick:
            after = there
        path = path[after:] + path[:after]
        return [replace(path[0], ms=QUICK), *path[1:]] if quick else path


def encode(steps):
    return "0,1," + ",".join(f"{s.ms},7,{s.note[0]},{s.note[1]}" if s.note else f"{s.ms},1,{s.rgb},{s.bright}" for s in steps)


def whole(params):
    """Lambanın bildirdiği dizinin eksiksiz kısmı: [kaç kez, bitince ne olsun, (ms, kip, değer, parlaklık)...] ya da None."""
    try:
        numbers = [int(part) for part in str(params)[:4096].split(",") if part.strip()]
    except ValueError:
        return None
    if len(str(params)) >= ROOM:  # sonu kesilmiş: yarım kalan son adımı at
        numbers = numbers[:2 + (len(numbers) - 3) // 4 * 4]
    if len(numbers) < 6 or (len(numbers) - 2) % 4:
        return None
    return numbers


def _own(numbers):
    """Diziyi Lumune yazdıysa -> (Flow, adımlar): notlardan akış kurulur, aynı diziyi yazıyorsa odur."""
    raw = [numbers[i:i + 4] for i in range(2, len(numbers), 4)]
    waits = [i for i, step in enumerate(raw) if step[1] == 7]
    if len(waits) < 2 or not 1 <= waits[0] <= 3:
        return None
    n, colors = raw[waits[0]][3] // 10, {}
    if not FEWEST <= n <= MOST:
        return None
    for i in waits:
        colors[raw[i][3] % 10] = raw[i - 1][2]
        colors.setdefault((raw[i][3] % 10 + 3) % n, raw[i][2])
    if sorted(colors) != list(range(n)) or not all(0 <= rgb <= 0xFFFFFF for rgb in colors.values()):
        return None
    pace = sum(step[0] for step in raw[waits[0]:waits[1]]) / 1000
    if not FASTEST <= pace <= SLOWEST or not 1 <= raw[waits[0] - 1][3] <= 100:
        return None
    wish = Flow(tuple(hue_sat(colors[i]) for i in range(n)), pace, raw[waits[0] - 1][3])
    path = wish.steps(raw[waits[0]][3] % 10)
    for steps in (path[-(waits[0] - 1):] + path[:-(waits[0] - 1)] if waits[0] > 1 else path, [replace(path[0], ms=QUICK), *path[1:]]):
        if whole(encode(steps))[:len(numbers)] == numbers:
            return wish, steps
    return None


def decode(params, white=lambda kelvin: 0xFFFFFF):
    """Lambanın sürdürdüğü dizi -> (Flow, adımlar). Yeelight'ta kurulmuş bir akış da okunur. Anlaşılmıyorsa None.

    white: beyaz ışığın arayüzde gösterilecek rengi.
    """
    numbers = whole(params)
    if numbers is None:
        return None
    own = _own(numbers)
    if own:
        return own
    steps, rgb, bright = [], None, 60
    for i in range(2, len(numbers), 4):  # Yeelight'ın akışı: her adım bir renktir, bekleme adımları önceki rengi sürdürür
        ms, mode, value, level = numbers[i:i + 4]
        if mode not in (1, 2, 7) or not 0 < ms <= 86_400_000:
            return None
        if mode != 7:
            rgb = min(max(value, 0), 0xFFFFFF) if mode == 1 else white(min(max(value, 1000), 10000))
            bright = min(level, 100) if level > 0 else bright
        if rgb is not None:
            steps.append(Step(ms, rgb, bright, steps[-1].place + (mode != 7) if steps else 0.0))
    if not steps:
        return None
    count = int(steps[-1].place) + 1
    colors = [hue_sat(next(s.rgb for s in steps if s.place == i)) for i in range(min(count, MOST))]
    pace = sum(s.ms for s in steps) / count / 1000
    return Flow(tuple(colors if count >= FEWEST else colors * FEWEST), min(max(pace, FASTEST), SLOWEST), min(max(steps[0].bright, 1), 100)), steps


class Player:
    """Lambanın o an ne gösterdiğini hesaplar: akarken lamba rengini söylemez."""

    def __init__(self, steps, started, start=None, place=None):
        """start: başlarken yanan (kırmızı, yeşil, mavi, parlaklık); bilinmiyorsa dizinin sonundan geliyormuş gibi.
        place: başlarken renkler arasındaki yeri."""
        self.steps, self.started = steps, started
        self.place = steps[0].place if place is None else place
        self.start = start or self._light(steps[-1])
        self.length = sum(s.ms for s in steps) / 1000
        self.count = int(max(s.place for s in steps)) + 1

    @staticmethod
    def _light(step):
        return (*((step.rgb >> shift & 255) / 255 for shift in (16, 8, 0)), step.bright)

    def at(self, now):
        """-> (kırmızı, yeşil, mavi 0-1, parlaklık), renkler arasındaki yeri"""
        gone = max(now - self.started, 0.0)
        first, gone = gone < self.length, gone % self.length
        for i, step in enumerate(self.steps):
            if gone * 1000 <= step.ms or i == len(self.steps) - 1:
                break
            gone -= step.ms / 1000
        k = min(gone * 1000 / step.ms, 1.0)
        before = self.steps[i - 1]
        a, b = self.start if first and i == 0 else self._light(before), self._light(step)
        origin = self.place if first and i == 0 else before.place
        way = (step.place - origin) % self.count
        if first and i == 0 and way > self.count / 2:  # az önce ayrıldığı renge geri dönüyor
            way -= self.count
        place = (origin + way * k) % self.count
        return tuple(x + (y - x) * k for x, y in zip(a, b)), place
