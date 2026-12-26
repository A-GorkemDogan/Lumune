"""Lumune: ekranın ışığını odaya taşıyan masaüstü uygulaması."""
import colorsys
import ctypes
import math
import os
import sys
import threading
import time
import winreg
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")  # NumPy yoksa her çekirdek için 30 MB ayırır; hesabımız küçük

from PySide6.QtCore import Property, QObject, QRectF, Qt, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QActionGroup, QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

import flow
import lang
import moon
import settings
from bulb import Link, find_bulbs, look_of, mac_of
from engine import NO_LAMP, Engine, Look, Source, Taken, to_255
from lang import tr
from screens import choose, displays

HERE = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
FROZEN = bool(getattr(sys, "frozen", False))
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
MOON = "#C4D0E6"  # ışık kapalıyken ay ışığı
PRESETS = (Look(0.60, 0.20, 3, 55), Look(), Look(1.0, 0.85, 5, 100))
RUNNING = ("searching", "connecting", "on", "lost")
MOST_SETS, SET_NAME = 12, 24  # kullanıcı kaç akış saklar, adı kaç harf olur


def soften(rgb, gain=2.5):
    """Ampule giden rengin arayüzdeki hâli: aynı ton, ama hiçbir zaman patlak ya da karanlık değil.

    gain: soluk renkler ne kadar renkli görünsün; 1 olunca seçilen canlılık olduğu gibi okunur.
    """
    r, g, b = (min(max(c, 0.0), 1.0) ** (1 / 2.2) for c in rgb)
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    return tuple(colorsys.hls_to_rgb(h, 0.74, 0.60 * min(s, 1.0) * min((1 - min(r, g, b)) * gain, 1.0)))


# --- beyaz ışık: 0 mum (1700 K), 1 soğuk (6500 K). Ölçek göze göre eşit adımlıdır; sıcak uca daha çok yer düşer. ---
WARMEST, COOLEST = 1e6 / 1700, 1e6 / 6500
WHITES = ("#D7985A", "#DEAC78", "#E5C39E", "#E8DDCD", "#C2D3F0")  # arayüzde eşit aralıklı


def kelvin_of(cool):
    return round(1e6 / (WARMEST + (COOLEST - WARMEST) * cool))


def cool_of(kelvin):
    return min(max((1e6 / kelvin - WARMEST) / (COOLEST - WARMEST), 0.0), 1.0)


def white_rgb(kelvin):
    """Ampulün renkli ışığıyla en yakın beyaz; T. Helland yaklaşımı."""
    t = kelvin / 100
    return (1.0, min(max(99.47 * math.log(t) - 161.12, 0), 255) / 255,
            min(max(138.52 * math.log(t - 10) - 305.04, 0), 255) / 255 if t > 19 else 0.0)


def white_tone(cool):
    at = cool * (len(WHITES) - 1)
    i = min(int(at), len(WHITES) - 2)
    a, b = (QColor(c).getRgbF()[:3] for c in WHITES[i:i + 2])
    return QColor.fromRgbF(*(x + (y - x) * (at - i) for x, y in zip(a, b)))


def tone_of(hue, sat):
    """Seçilen rengin arayüzdeki hâli."""
    return QColor.fromRgbF(*soften((c ** 2.2 for c in colorsys.hsv_to_rgb(hue, sat, 1.0)), 1.0))


def install_id():
    """Kurulum programının bıraktığı damga: her yeni kurulumda başka, güncellemede aynı. Kurulmamış kopyada boş."""
    try:
        return (Path(sys.executable).parent / "installed").read_text("utf-8").strip() if FROZEN else ""
    except (OSError, ValueError):
        return ""


def lamp_color(props):
    """Lambanın kendi bildirdiği renk -> arayüzdeki (ton, canlılık)."""
    if props.get("color_mode") == "3":
        raw = colorsys.hsv_to_rgb(int(props["hue"]) / 360, int(props["sat"]) / 100, 1.0)
    else:
        value = int(props["rgb"])
        raw = [(value >> shift & 255) / 255 for shift in (16, 8, 0)]
    hue, sat, _ = colorsys.rgb_to_hsv(*((c / (max(raw) or 1.0)) ** (1 / 2.2) for c in raw))
    return hue, sat


def ring_icon(color, size=64):
    """Tepsi simgesi: halkanın içinde hilal."""
    pix = QPixmap(size, size)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    m = size * 0.08
    disc = QRectF(m, m, size - 2 * m, size - 2 * m)
    p.translate(size / 2, size / 2)
    p.rotate(-24)
    p.translate(-size / 2, -size / 2)
    p.setPen(QPen(QColor(color), size * 0.075))
    p.drawEllipse(disc)
    lit, dark = QPainterPath(), QPainterPath()
    lit.addEllipse(disc)
    dark.addEllipse(disc.translated(-size * 0.27, 0))
    p.fillPath(lit.subtracted(dark), QColor(color))
    p.end()
    return QIcon(pix)


def animations_enabled():
    on = ctypes.c_int(1)
    ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(on), 0)  # SPI_GETCLIENTAREAANIMATION
    return bool(on.value)


def look_property(name, kind, notify):
    def write(self, value):
        value = kind(value)
        if value != getattr(self.look, name):
            setattr(self.look, name, value)
            self._look_edited()
    return Property(kind, lambda self: getattr(self.look, name), write, notify=notify)


def read_colors(text):
    """ "ton,canlılık;..." -> renkler; bozuksa None"""
    try:
        colors = tuple(tuple(min(max(float(x), 0.0), 1.0) for x in pair.split(",")) for pair in text.split(";"))
    except (AttributeError, ValueError):
        return None
    return colors if flow.FEWEST <= len(colors) <= flow.MOST and all(len(c) == 2 and c == c for c in colors) else None


def write_colors(colors):
    return ";".join(f"{hue:.4f},{sat:.4f}" for hue, sat in colors)


def same_colors(colors):
    """Karşılaştırmak için: lambada aynı görünenler aynıdır."""
    return [flow.lamp_rgb(*c) for c in colors]


def clean_name(text):
    return " ".join("".join(c if c.isprintable() else " " for c in str(text)).split())[:SET_NAME].strip()


def read_sets(saved):
    """Ayarda saklanan takımlar -> [(ad, renkler, hız)]; bozuk olan atlanır."""
    sets = {}
    for one in saved[:MOST_SETS]:
        if isinstance(one, dict) and isinstance(one.get("name"), str) and isinstance(one.get("pace"), (int, float)):
            name, colors, pace = clean_name(one["name"]), read_colors(one.get("colors")), min(max(float(one["pace"]), flow.FASTEST), flow.SLOWEST)
            if name and colors:
                sets.setdefault(name, (name, colors, pace))
    return list(sets.values())


def own_property(name, kind, notify):
    """Kullanıcının kendi rengi: ayarda saklanır, motora hemen geçer."""
    def write(self, value):
        value = kind(value)
        if value != self.saved[name]:
            self.saved[name] = value
            if name == "white":
                self.saved["flow"] = False
            if name != "bright":
                self._adopted = None  # lamba sonra eski rengine başka yerden döndürülürse yine fark edilsin
            self._own_edited()
    return Property(kind, lambda self: self.saved[name], write, notify=notify)


class Bridge(QObject):
    """QML ile motor arasındaki köprü."""

    stateChanged = Signal()
    lightChanged = Signal()
    lookChanged = Signal()
    screensChanged = Signal()
    autostartChanged = Signal()
    moonChanged = Signal()
    ownChanged = Signal()
    sourceChanged = Signal()
    lampChanged = Signal()
    lampsChanged = Signal()
    languageChanged = Signal()
    stepChanged = Signal()
    windowRequested = Signal()
    hideRequested = Signal()
    quitRequested = Signal()
    _fromEngineState = Signal(str, str)
    _fromEngineColor = Signal(float, float, float, int, float)
    _fromEngineTaken = Signal(dict, bool)
    _fromLink = Signal(str, int)
    _fromLamp = Signal(dict, float, bool)
    _fromSearch = Signal(list, bool)
    _fromMac = Signal(str, str)

    def __init__(self, find_screens=displays, make_engine=Engine):
        super().__init__()
        self.saved = settings.load()
        lang.use(self.saved["lang"])
        self.look = Look(*(self.saved[k] for k in ("vivid", "speed", "low", "high")))
        self.source = Source(manual=self.saved["manual"], bright=self.saved["bright"], color=self._own_color(), kelvin=self._own_kelvin(),
                             seen=self.saved["seen"], flow=self._flow())
        self._find_screens, self._displays = find_screens, find_screens()
        self._state, self._message = "off", ""
        self._light, self._level, self._place = QColor(MOON), 0, -1.0
        self.sets = read_sets(self.saved["sets"])
        self._ticks = 0
        self._motion = animations_enabled()
        self._fromEngineState.connect(self._on_state)
        self._fromEngineColor.connect(self._on_color)
        self._fromEngineTaken.connect(self._on_taken)
        self.engine = make_engine(self.look, self.saved["ip"], self._screen_id(),
                                  on_state=self._fromEngineState.emit, on_color=self._engine_color,
                                  source=self.source, mac=self.saved["mac"], on_taken=self._fromEngineTaken.emit)
        self._link_state, self._ping, self._lamp_on = "none", 0, None
        self._ordered_at, self._rested_at, self._adopted, self._lamps, self._searching = 0.0, 0.0, None, [], False
        self._looked, self._next_ip = False, ""
        self._install, greeted = install_id(), self.saved["welcomed"]
        self._step, self._step_note = "" if greeted and self._install in ("", greeted) else "hello", ""
        self._asked, self._connecting_at = 0, 0.0
        self._fromLink.connect(self._on_link)
        self._fromLamp.connect(self._on_lamp)
        self._fromSearch.connect(self._on_found)
        self._fromMac.connect(self._on_mac)
        self.link = Link(self._fromLink.emit, self._fromLamp.emit)
        self._save_soon = QTimer(self, singleShot=True, interval=600, timeout=self.save)
        self._moon_clock = QTimer(self, interval=600_000, timeout=self.moonChanged.emit)  # ay yavaş yürür
        self._moon_clock.start()

    # --- motordan gelenler ---
    def _engine_color(self, rgb, bright, place):  # motorun iş parçacığında çalışır
        self._ticks += 1
        if self._ticks % 2 == 0:  # arayüze saniyede 10 kez yeter
            self._fromEngineColor.emit(*rgb, bright, place)

    def _on_state(self, state, message):
        self._state, self._message = state, message
        self.moonChanged.emit()  # bilgisayar uykudan uyanmış olabilir
        if state == "on":
            self._ordered_at, self._adopted = time.monotonic(), None  # başlarken lamba yakılır
            self._see("")  # artık lambayı biz yönetiyoruz
            self._set_lamp_on(True)
            if self.engine.ip != self.link.ip or not self.link.wanted:
                self._open_link(self.engine.ip)
        else:
            self.source.dark = False
        self._pace()
        if state in ("off", "error"):
            self._rested_at = time.monotonic()
            self._see("" if self._next_ip else look_of(self.engine.left or {}))
            self.held = False  # yeniden başlatınca ekranı izlesin
            self._light, self._level = QColor(MOON), 0
            self.lightChanged.emit()
        self.stateChanged.emit()
        self._step_on_state(state, message)
        if self._next_ip and state in ("off", "error"):  # başka ampul seçilmişti: onunla sürdür
            self.engine.ip, self._next_ip = self._next_ip, ""
            self.engine.start()

    def _on_color(self, r, g, b, bright, place):
        if self._state == "on" and not self.source.dark:
            white = self.source.manual and self.kind == 1
            self._place = place
            self._light, self._level = white_tone(self.saved["cool"]) if white else QColor.fromRgbF(*soften((r, g, b), 1.0 if self.source.manual else 2.5)), bright
            self.lightChanged.emit()

    # --- QML'in okudukları ---
    state = Property(str, lambda self: self._state, notify=stateChanged)
    message = Property(str, lambda self: self._message, notify=stateChanged)
    light = Property(QColor, lambda self: self._light, notify=lightChanged)
    level = Property(int, lambda self: self._level, notify=lightChanged)
    moonPhase = Property(float, lambda self: moon.phase(), notify=moonChanged)
    motion = Property(bool, lambda self: self._motion, constant=True)
    canAutostart = Property(bool, lambda self: FROZEN, constant=True)
    languages = Property(list, lambda self: [{"code": code, "name": name} for code, (name, _) in lang.LANGUAGES.items()], constant=True)

    def _set_language(self, code):
        if code != lang.current and code in lang.LANGUAGES:
            self.saved["lang"] = code
            lang.use(code)
            self.languageChanged.emit()
            self.screensChanged.emit()
            self._save_soon.start()

    language = Property(str, lambda self: lang.current, _set_language, notify=languageChanged)

    vivid = look_property("vivid", float, lookChanged)
    speed = look_property("speed", float, lookChanged)
    low = look_property("low", int, lookChanged)
    high = look_property("high", int, lookChanged)

    # --- ışığın kaynağı: ekran, tutulan renk ya da kullanıcının kendi rengi ---
    def _set_manual(self, on):
        if on != self.source.manual:
            self.source.hold, self.source.taken = False, None
            self.source.manual = self.saved["manual"] = on
            self._adopted = None
            self._pace()
            self.sourceChanged.emit()
            self._save_soon.start()

    def _set_held(self, on):
        on = on and self._state == "on" and not self.source.manual
        if on != self.source.hold:
            self.source.hold = on
            self.sourceChanged.emit()

    manual = Property(bool, lambda self: self.source.manual, _set_manual, notify=sourceChanged)
    held = Property(bool, lambda self: self.source.hold, _set_held, notify=sourceChanged)

    hue = own_property("hue", float, ownChanged)
    sat = own_property("sat", float, ownChanged)
    bright = own_property("bright", int, ownChanged)
    white = own_property("white", bool, ownChanged)  # renk yerine ampulün beyaz ışığı
    cool = own_property("cool", float, ownChanged)  # beyazın tonu: 0 mum, 1 soğuk
    whites = Property(list, lambda self: list(WHITES), constant=True)

    def _set_kind(self, kind):
        if kind != self.kind:
            self.saved["white"], self.saved["flow"], self._adopted = kind == 1, kind == 2, None
            self._own_edited()

    kind = Property(int, lambda self: 2 if self.saved["flow"] else 1 if self.saved["white"] else 0, _set_kind, notify=ownChanged)  # renk, beyaz, akış

    # --- akış ---
    def _colors(self):
        return read_colors(self.saved["colors"]) or flow.PALETTES[0]

    def _flow(self, focus=None):
        return flow.Flow(self._colors(), self.saved["pace"], self.saved["bright"], focus) if self.saved["flow"] else None

    def _set_colors(self, colors, focus):
        self.saved["colors"] = write_colors(colors)
        self._adopted = None
        self._own_edited(float(focus))

    # Takımlar: önce hazır olanlar, ardından kullanıcının adıyla kaydettikleri. Kendi takımının hızı da saklanır.
    @Slot(int)
    def choosePalette(self, index):
        if index == self.palette:
            return
        own = self.sets[index - len(flow.PALETTES)] if index >= len(flow.PALETTES) else None
        self.saved["set"] = own[0] if own else ""
        if own:
            self.saved["pace"] = own[2]
        self._set_colors(own[1] if own else flow.PALETTES[index], 0)

    @Property(int, notify=ownChanged)
    def palette(self):
        """Şu an hangi takım dizili; hiçbiri değilse -1."""
        mine, pace = same_colors(self._colors()), self.saved["pace"]
        own = [name for name, colors, speed in self.sets if same_colors(colors) == mine and abs(speed - pace) <= max(0.06, 0.02 * pace)]
        if own:
            name = self.saved["set"] if self.saved["set"] in own else own[0]
            return len(flow.PALETTES) + [name for name, *_ in self.sets].index(name)
        return next((i for i, colors in enumerate(flow.PALETTES) if same_colors(colors) == mine), -1)

    ownSets = Property(list, lambda self: [name for name, *_ in self.sets], notify=ownChanged)
    setTones = Property(list, lambda self: [[tone_of(*c) for c in colors] for colors in (*flow.PALETTES, *(s[1] for s in self.sets))], notify=ownChanged)

    @Property(str, notify=ownChanged)
    def setName(self):
        """Dizili renklerin geldiği kendi takımı: üstünde oynandıysa aynı adla yenilenebilsin."""
        return self.saved["set"] if self.saved["set"] in self.ownSets else ""

    @Slot(str, result=bool)
    def saveSet(self, name):
        """Kendi takımı seçiliyse adını değiştirir, değilse dizili renkleri bu adla saklar. Başka bir takımın üstüne yazmaz."""
        name = clean_name(name)
        at = self.palette - len(flow.PALETTES)
        rename = at >= 0
        names = self.ownSets
        if not rename and name == self.setName and name:
            at = names.index(name)
        if not name or at < 0 and len(names) >= MOST_SETS:
            return False
        plain, i = name, 2
        while name in names and names.index(name) != at:
            name, i = f"{plain[:SET_NAME - 3].strip()} {i}", i + 1  # sınırı aşmasın: okunurken kısalıp aynılaşırdı
        entry = (name, *self.sets[at][1:]) if rename else (name, self._colors(), self.saved["pace"])
        self.sets = [entry if i == at else other for i, other in enumerate(self.sets)] + [entry] * (at < 0)
        self._sets_edited(name)
        return True

    @Slot()
    def dropSet(self):
        """Seçili kendi takımını siler; renkler dizili kalır."""
        at = self.palette - len(flow.PALETTES)
        if at >= 0:
            self.sets = self.sets[:at] + self.sets[at + 1:]
            self._sets_edited("")

    def _sets_edited(self, name):
        self.saved["set"] = name
        self.saved["sets"] = [{"name": n, "colors": write_colors(colors), "pace": round(pace, 3)} for n, colors, pace in self.sets]
        self.ownChanged.emit()
        self._save_soon.start()

    @Slot(int, float, float)
    def tuneColor(self, index, hue, sat):
        colors = list(self._colors())
        colors[index] = hue, sat
        self._set_colors(colors, index)

    @Slot(result=int)
    def addColor(self):
        """Sona bir renk ekler: sonuncu ile ilkin arasındaki tonda, ikisi aynıysa biraz ötesinde."""
        colors = self._colors()
        if len(colors) < flow.MOST:
            hue, sat = flow.between(colors[-1], colors[0], 0.5)
            near = abs((colors[-1][0] - colors[0][0] + 0.5) % 1 - 0.5) < 0.06
            self._set_colors((*colors, ((hue + 0.12 * near) % 1, max(sat, 0.5))), len(colors))
        return len(self._colors()) - 1

    @Slot(int)
    def dropColor(self, index):
        colors = self._colors()
        if len(colors) > flow.FEWEST:
            self._set_colors(colors[:index] + colors[index + 1:], index % (len(colors) - 1))

    def _set_flow_speed(self, speed):
        pace = flow.SLOWEST ** (1 - min(max(speed, 0.0), 1.0))
        if abs(pace - self.saved["pace"]) > 0.001:
            self.saved["pace"], self._adopted = pace, None
            self._own_edited()

    @Property(list, notify=ownChanged)
    def flowColors(self):
        return [{"hue": hue, "sat": sat, "tone": tone_of(hue, sat)} for hue, sat in self._colors()]

    @Property(list, notify=ownChanged)
    def flowLine(self):
        """Renklerin dizildiği çizgi: ilk rengin yarım adım gerisinden sonuncunun yarım adım ötesine, renk başına dört ton.
        Işık kısılarak geçiyorsa çizgi de iki rengin ortasında söner."""
        colors, tones = self._colors(), []
        for a, b, dip in zip(colors, colors[1:] + colors[:1], flow.Flow(colors, self.saved["pace"], self.saved["bright"]).dips):
            tones += [tone_of(*a), tone_of(*a), "#33353F", tone_of(*b)] if dip else [tone_of(*flow.between(a, b, k / 4)) for k in range(4)]
        return tones[-2:] + tones[:-1]

    flowSpeed = Property(float, lambda self: 1 - math.log(self.saved["pace"]) / math.log(flow.SLOWEST), _set_flow_speed, notify=ownChanged)
    flowPlace = Property(float, lambda self: self._place, notify=lightChanged)  # ışık şu an renklerin neresinde; akmıyorsa -1

    def _own_kelvin(self):
        return kelvin_of(self.saved["cool"]) if self.saved["white"] else 0

    def _own_color(self):
        rgb = white_rgb(self._own_kelvin()) if self.saved["white"] else colorsys.hsv_to_rgb(self.saved["hue"], self.saved["sat"], 1.0)
        return tuple(c ** 2.2 for c in rgb)

    def _own_edited(self, focus=None):
        self.source.flow = self._flow(focus)
        self.source.color, self.source.bright, self.source.kelvin = self._own_color(), self.saved["bright"], self._own_kelvin()
        self.ownChanged.emit()
        self._save_soon.start()

    # --- ampul: bağlantı, açma kapama, seçme ---
    def begin(self):
        """Uygulama açılınca: seçili ampule bağlan, yoksa ara."""
        if self.saved["ip"] and self.saved["linked"]:
            self._open_link(self.saved["ip"])
        elif not self.saved["ip"]:
            self._search(True)
        else:
            self._link_state = "closed"
            self.lampChanged.emit()

    def _open_link(self, ip):
        self._looked = False
        self.saved["linked"] = True
        self.link.open(ip)
        self._save_soon.start()

    def _pace(self):
        """Ampulün dakikada 60 komut sınırı var: yalnızca gerektiği kadar sık sor."""
        self.link.interval = 10 if self._state != "on" else 5 if self.source.manual else 3

    def _on_link(self, state, ping):
        self._link_state, self._ping = state, ping
        if state != "connected":
            self._lamp_on = None
        elif not self.saved["mac"]:
            ip = self.link.ip
            threading.Thread(target=lambda: self._fromMac.emit(ip, mac_of(ip)), daemon=True).start()
        if state == "unreachable" and self.saved["mac"] and not self._looked:
            self._looked = True  # modem ona başka adres vermiş olabilir
            self._search(True)
        self.lampChanged.emit()

    def _on_mac(self, ip, mac):
        if mac and ip == self.link.ip:
            self.saved["mac"] = self.engine.mac = mac
            self._save_soon.start()

    def _set_lamp_on(self, on):
        if on != self._lamp_on or self.source.dark == on:
            self._lamp_on = on
            self.source.dark = self._state == "on" and not on
            if self.source.dark:
                self._light, self._level = QColor(MOON), 0
                self.lightChanged.emit()
            self.lampChanged.emit()

    def _on_lamp(self, props, asked, restarted):
        if props.get("power") not in ("on", "off") or asked < self._ordered_at + 1.0 and "done" not in props:
            return  # verdiğimiz emirden önceki hâl
        on, bulb = props["power"] == "on", self.engine.bulb
        if on and self.source.dark and self.source.manual and "done" not in props:
            self._adopt(props, asked)  # lambayı başkası yaktı: onun ışığı kalsın
        self._set_lamp_on(on)
        if self._state in ("off", "error"):
            return self._watch(props, asked, restarted)
        if self._state != "on" or self.source.dark or bulb is None:
            return
        if restarted and props.get("music_on") == "0":  # elektriği kesilip gelmiş
            bulb.dropped = True
            return
        if self.source.manual and (bulb.last_rgb or bulb.last_ct or bulb.last_flow) and asked > bulb.sent_at + 0.5:
            if look_of(props) not in (self._adopted, f"1:{bulb.last_rgb}:{bulb.last_bright}", f"2:{bulb.last_ct}:{bulb.last_bright}",
                                      f"f:{bulb.last_flow}"):
                self._adopt(props, asked)

    def _adopt(self, props, heard=None):
        """Lamba başka bir uygulamadan (telefondaki Lumune, Yeelight) değiştirildi: kendi rengimiz de o olur."""
        if props.get("flowing") == "1":
            return self._adopt_flow(props, time.monotonic() if heard is None else heard)
        try:
            bright, mode, own = min(max(int(props["bright"]), 1), 100), props["color_mode"], to_255(self._own_color())
            if mode == "2":
                if self._own_kelvin() != int(props["ct"]):
                    self.saved["cool"] = cool_of(int(props["ct"]))
            elif self.saved["white"] or mode == "3" or int(props["rgb"]) != own[0] << 16 | own[1] << 8 | own[2]:
                self.saved["hue"], self.saved["sat"] = lamp_color(props)
        except (KeyError, TypeError, ValueError, ZeroDivisionError):
            return
        self.saved["white"], self.saved["bright"], self._adopted = mode == "2", bright, look_of(props)
        self.saved["flow"], self.source.flow = False, None
        self.source.color, self.source.bright, self.source.kelvin = taken = self._own_color(), bright, self._own_kelvin()
        if self.engine.bulb is not None:
            self.source.taken = taken
        self.ownChanged.emit()
        self._save_soon.start()

    def _adopt_flow(self, props, heard):
        self._adopted = look_of(props)
        read = flow.decode(props.get("flow_params"), lambda kelvin: flow.lamp_rgb(*colorsys.rgb_to_hsv(*white_rgb(kelvin))[:2]))
        if read is None:
            return
        wish, steps = read
        if same_colors(wish.colors) != same_colors(self._colors()):  # yuvarlama seçimi oynatmasın
            self.saved["colors"], self.saved["set"] = write_colors(wish.colors), ""
        if abs(wish.pace - self.saved["pace"]) > 0.02 * wish.pace:
            self.saved["pace"] = wish.pace
        self.saved["bright"], self.saved["flow"], self.saved["white"] = wish.bright, True, False
        wish = self._flow()
        if self.engine.bulb is not None:
            self.source.taken = Taken(wish, steps, props["flow_params"], heard)
        self.source.flow = wish
        self.ownChanged.emit()
        self._save_soon.start()

    def _on_taken(self, props, over):
        """Lambayı biz sürerken (over) ya da Lumune kapalıyken başka bir uygulama ona kendi ışığını vermiş."""
        if self._state not in RUNNING:
            return
        if over:
            self.source.hold, self.source.taken = False, None
            self.source.manual = self.saved["manual"] = True
        self._adopt(props)
        if over:
            self._pace()
            self.sourceChanged.emit()

    def _watch(self, props, asked, restarted):
        """Lumune sürmezken lamba başka yerden değiştirilirse kendi rengimiz de o olur: son ayar iki tarafta da aynı kalır."""
        look = look_of(props)
        if look and asked > self._rested_at + 1.0 and look != self.saved["seen"]:
            if self.saved["seen"] and not restarted:  # elektriği kesilip gelmişse kendi varsayılan ışığıdır
                self._adopt(props)
            self._see(look)

    def _see(self, look):
        if look != self.saved["seen"]:
            self.saved["seen"] = self.source.seen = look
            self._save_soon.start()

    def _search(self, quiet=False):
        if not self._searching:
            self._searching = True
            self.lampsChanged.emit()

            def work():
                try:
                    found = find_bulbs()
                except Exception:  # ağ yok ya da ağda beklenmedik bir aygıt var: arama yine de bitsin
                    found = []
                self._fromSearch.emit(found, quiet)
            threading.Thread(target=work, daemon=True).start()

    def _on_found(self, found, quiet):
        self._searching, self._lamps = False, found
        same = next((lamp for lamp in found if self.saved["mac"] and lamp.mac == self.saved["mac"]), None)
        if same and same.ip != self.saved["ip"]:
            self._use(same)
        elif quiet and not self.saved["ip"]:
            usable = [lamp for lamp in found if lamp.color]
            if len(usable) == 1 or usable and not self._step:  # ilk açılışta birden çoksa kullanıcı seçer
                self._use(usable[0])
        self.lampsChanged.emit()
        self.lampChanged.emit()
        if self._step == "search":
            self._step_on_found(found)

    def _use(self, lamp):
        if lamp.mac != self.saved["mac"]:
            self._see("")
        self.saved.update(ip=lamp.ip, mac=lamp.mac, name=lamp.title)
        self.engine.mac = lamp.mac
        if self._state in RUNNING and self.engine.ip != lamp.ip:
            self._next_ip = lamp.ip
            self.engine.stop()
        else:
            self.engine.ip = lamp.ip
        self._open_link(lamp.ip)
        self.lampChanged.emit()

    linkState = Property(str, lambda self: self._link_state, notify=lampChanged)
    ping = Property(int, lambda self: self._ping, notify=lampChanged)
    lampIp = Property(str, lambda self: self.saved["ip"], notify=lampChanged)
    dark = Property(bool, lambda self: self.source.dark, notify=lampChanged)
    lampKnown = Property(bool, lambda self: self._lamp_on is not None, notify=lampChanged)
    lampOn = Property(bool, lambda self: self._lamp_on is not False, notify=lampChanged)
    searching = Property(bool, lambda self: self._searching, notify=lampsChanged)

    @Property(str, notify=lampChanged)
    def lampName(self):
        return self.saved["name"] or ("Renkli ampul" if self.saved["ip"] else "")

    @Property(list, notify=lampsChanged)
    def lamps(self):
        return [{"title": lamp.title, "ip": lamp.ip, "color": lamp.color} for lamp in self._lamps]

    @Slot()
    def searchLamps(self):
        self._search()

    @Slot(int)
    def chooseLamp(self, index):
        lamp = self._lamps[index]
        if lamp.color and (lamp.ip != self.saved["ip"] or not self.link.wanted):
            self._use(lamp)
        if lamp.color and self._step == "choose":
            self._step_connect()

    @Slot()
    def toggleLink(self):
        if self.link.wanted:
            self.saved["linked"] = False
            if self._state in RUNNING:
                self.engine.stop()
            self.link.close()
            self._save_soon.start()
        elif self.saved["ip"]:
            self._open_link(self.saved["ip"])
        else:
            self._search(True)

    @Slot()
    def toggleLamp(self):
        if self._lamp_on is not None:
            on = not self._lamp_on
            self._ordered_at = time.monotonic()
            self.link.power(on)
            if on:  # kapalı lamba renk kabul etmez: yandığını bildirince renk yollanır
                self._lamp_on = True
                self.lampChanged.emit()
            else:
                self._set_lamp_on(False)

    @Slot()
    def press(self):
        """Halkaya tıklama: lamba kapatılmışsa yakar, değilse başlatır ya da durdurur."""
        if self.source.dark:
            self.toggleLamp()
        else:
            self.toggle()

    @Property(QColor, notify=ownChanged)
    def ownLight(self):
        return white_tone(self.saved["cool"]) if self.saved["white"] else QColor.fromRgbF(*soften(self._own_color(), 1.0))

    @Property(int, notify=lookChanged)
    def preset(self):
        return next((i for i, p in enumerate(PRESETS) if p == self.look), -1)

    @Slot(int)
    def choosePreset(self, index):
        for name in ("vivid", "speed", "low", "high"):
            setattr(self.look, name, getattr(PRESETS[index], name))
        self._look_edited()

    def _look_edited(self):
        self.lookChanged.emit()
        self._save_soon.start()

    # --- ekranlar: seçilen ekran çekilirse ana ekrana geçilir, geri takılınca kendiliğinden ona dönülür ---
    def _screen_index(self):
        return choose(self._displays, self.saved["screen"])

    def _screen_id(self):
        return self._displays[self._screen_index()].id if self._displays else ""

    def _screen_names(self):
        return [d.name or (tr("Dizüstü ekranı") if d.built_in else f"{tr('Ekran')} {i + 1}") for i, d in enumerate(self._displays)]

    def _set_screen(self, index):
        if index != self._screen_index() and 0 <= index < len(self._displays):
            self.saved["screen"] = self._displays[index].id
            self.engine.display = self._screen_id()
            self.screensChanged.emit()
            self._save_soon.start()

    @Slot()
    def refreshScreens(self):
        found = self._find_screens()
        if found and found != self._displays:
            self._displays = found
            self.engine.display = self._screen_id()
            self.screensChanged.emit()

    screens = Property(list, _screen_names, notify=screensChanged)
    screen = Property(int, _screen_index, _set_screen, notify=screensChanged)

    def _get_autostart(self):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
                return winreg.QueryValueEx(key, "Lumune")[0] == autostart_command()
        except OSError:
            return False

    def _set_autostart(self, on):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
                if on:
                    winreg.SetValueEx(key, "Lumune", 0, winreg.REG_SZ, autostart_command())
                else:
                    winreg.DeleteValue(key, "Lumune")
        except OSError:
            pass
        self.autostartChanged.emit()

    autostart = Property(bool, _get_autostart, _set_autostart, notify=autostartChanged)

    # --- eylemler ---
    @Slot()
    def toggle(self):
        if self._state in RUNNING:
            self.engine.stop()
        elif self._state != "stopping":
            self.engine.start()

    # --- ilk açılış: karşıla, ampulü bul, gerçekten bağlan. Bitmeden kapatılırsa bir dahaki açılışta yine gelir. ---
    # hello -> search -> (birden çoksa) choose -> connect -> done; olmazsa fail. Boşsa ilk açılış bitmiştir.
    step = Property(str, lambda self: self._step, notify=stepChanged)
    stepNote = Property(str, lambda self: self._step_note, notify=stepChanged)

    def _set_step(self, step, note=""):
        self._step, self._step_note = step, note
        self.stepChanged.emit()

    @Slot()
    def stepOn(self):
        """İlk açılışta halkaya tıklama: başlat, yeniden dene ya da bitir."""
        if self._step in ("hello", "fail"):
            if self._link_state == "connected" or self._state in RUNNING:
                self._step_connect()
            else:
                self._asked = 0
                self._set_step("search")
                self._search(True)
        elif self._step == "done":
            self.finishSteps()

    @Slot()
    def finishSteps(self):
        if self._step:
            self.saved["welcomed"] = self._install or self.saved["welcomed"] or "-"
            self.save()
            self._set_step("")

    def _step_on_found(self, found):
        usable = [lamp for lamp in found if lamp.color]
        self._asked += 1
        if self._link_state == "connected" or any(lamp.ip == self.saved["ip"] for lamp in usable):
            self._step_connect()
        elif len(usable) == 1:
            self._use(usable[0])
            self._step_connect()
        elif usable:
            self._set_step("choose")
        elif self._asked < 2:  # kablosuz ağda ilk arama ampulü kaçırabilir
            self._search(True)
        else:
            self._set_step("fail", "Bulunan ampul renk değiştiremiyor. Renkli bir ampul gerekiyor." if found else NO_LAMP)

    def _step_connect(self):
        self._connecting_at = time.monotonic()
        self._set_step("connect")
        if self._state == "on" and not self._next_ip:
            self._step_on_state("on", "")
        elif self._state not in RUNNING:
            self.engine.start()

    def _step_on_state(self, state, message):
        if self._step != "connect" or self._next_ip:
            return
        if state == "on":  # bağlanmak göz açıp kapayana dek sürerse de ne olduğu görülsün
            left = 1.2 - (time.monotonic() - self._connecting_at)
            QTimer.singleShot(max(0, round(left * 1000)), self._step_done)
        elif state == "error":
            self._set_step("fail", message)
        elif state == "off":  # saatin yanındaki menüden durduruldu
            self._set_step("hello")

    def _step_done(self):
        if self._step == "connect" and self._state == "on":
            self._set_step("done")
            QTimer.singleShot(3200, self.finishSteps)

    @Slot()
    def closeWindow(self):
        """Çalışırken pencere tepsiye iner; kapalıyken uygulama kapanır."""
        (self.hideRequested if self._state in RUNNING else self.quitRequested).emit()

    def leave(self, wait):
        """Uygulama kapanırken: ampul eski ışığına dönsün, nasıl bıraktığımız da unutulmasın."""
        if self.engine.alive:
            self.engine.stop(wait)
            self._see(look_of(self.engine.left or {}))
            self.save()

    @Slot()
    def save(self):
        look = self.look
        self.saved.update(ip=self._next_ip or self.engine.ip, vivid=round(look.vivid, 3),
                          speed=round(look.speed, 3), low=look.low, high=look.high)
        settings.save(self.saved)


def autostart_command():
    return f'"{sys.executable}" --tray'


def paint_title_bar(window):
    """Windows 11 başlık çubuğunu zeminle aynı renge boyar (eski sürümlerde etkisizdir)."""
    ground = 0x1A1514  # COLORREF: 0x00BBGGRR
    for attribute, value in ((20, 1), (35, ground), (36, ground)):
        v = ctypes.c_int(value)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(int(window.winId())), attribute, ctypes.byref(v), 4)


def lift(window):
    """Pencereyi öne getirir: kurulum programı ya da ikinci bir kopya açtırdıysa Windows onu arkada bırakabilir."""
    move, handle = ctypes.windll.user32.SetWindowPos, ctypes.c_void_p(int(window.winId()))
    for after in (-1, -2):  # bir an hep üstte, sonra yine sıradan
        move(handle, ctypes.c_void_p(after), 0, 0, 0, 0, 0x13)  # yeri, boyu ve etkinliği değişmez
    ctypes.windll.user32.SetForegroundWindow(handle)


class Tray(QObject):
    def __init__(self, bridge, window):
        super().__init__()
        self.bridge, self.window, self.painted = bridge, window, 0.0
        self.icon = QSystemTrayIcon(ring_icon(MOON))
        self.menu = QMenu()
        self.opener = self.menu.addAction("", self.show)  # sözler refresh'te yazılır: dil değişebilir
        self.action = self.menu.addAction("", bridge.toggle)
        self.lamp = self.menu.addAction("", bridge.toggleLamp)
        self.hold = self.menu.addAction("", lambda: bridge.setProperty("held", not bridge.held))
        self.menu.addSeparator()
        self.sources = QActionGroup(self.menu)  # ikisinden biri hep işaretli
        self.screen, self.own = (self.sources.addAction(self.menu.addAction("")) for _ in range(2))
        for action in (self.screen, self.own):
            action.setCheckable(True)
        self.sources.triggered.connect(self.choose_source)
        self.menu.addSeparator()
        self.quit = self.menu.addAction("", bridge.quitRequested.emit)
        self.icon.setContextMenu(self.menu)
        self.icon.activated.connect(lambda why: why != QSystemTrayIcon.ActivationReason.Context and self.show())
        self.icon.messageClicked.connect(self.show)
        bridge.stateChanged.connect(self.refresh)
        bridge.sourceChanged.connect(self.refresh)
        bridge.lampChanged.connect(self.refresh)
        bridge.languageChanged.connect(self.refresh)
        bridge.lightChanged.connect(self.tint)
        bridge.windowRequested.connect(self.show)
        bridge.hideRequested.connect(self.hide)
        self.refresh()
        self.icon.show()

    def choose_source(self, action):
        self.bridge.setProperty("held", False)  # renk sabitse "Ekranı izle" yeniden izletir
        self.bridge.setProperty("manual", action is self.own)

    def refresh(self):
        running = self.bridge.state in RUNNING
        (self.own if self.bridge.manual else self.screen).setChecked(True)
        for action, text in ((self.opener, "Pencereyi aç"), (self.screen, "Ekranı izle"), (self.own, "Kendi rengim"), (self.quit, "Çık")):
            action.setText(tr(text))
        self.action.setText(tr("Durdur" if running else "Başlat"))
        self.action.setEnabled(self.bridge.state != "stopping")
        self.hold.setText(tr("Ekranı izlemeye devam et" if self.bridge.held else "Rengi sabitle"))
        self.hold.setVisible(self.bridge.state == "on" and not self.bridge.manual and self.bridge.lampOn)
        self.lamp.setText(tr("Lambayı kapat" if self.bridge.lampOn else "Lambayı aç"))
        self.lamp.setVisible(self.bridge.lampKnown)
        doing = ("lamba kapalı" if not self.bridge.lampOn else "kendi rengin yanıyor" if self.bridge.manual else "renk sabit" if self.bridge.held else "ışık ekranı izliyor")
        self.icon.setToolTip("Lumune, " + tr(doing if self.bridge.state == "on" else
                                            "bağlanıyor" if running else "kapalı"))

    def tint(self):
        if time.monotonic() - self.painted > 1 or self.bridge.state not in RUNNING:
            self.painted = time.monotonic()
            self.icon.setIcon(ring_icon(self.bridge.light))

    def show(self):
        self.window.show()
        self.window.raise_()
        self.window.requestActivate()
        lift(self.window)

    def hide(self):
        self.window.hide()
        if not self.bridge.saved["tray_hint"]:
            self.bridge.saved["tray_hint"] = True
            self.bridge.save()
            self.icon.showMessage(tr("Lumune çalışmaya devam ediyor"),
                                  tr("Işık açık kalıyor. Pencereyi saatin yanındaki aydan açabilirsin."),
                                  ring_icon(MOON), 6000)


def already_running(name, request=b"show"):
    """Lumune zaten açıksa penceresini öne getirir; "quit" ise ona kapanmasını söyler (kaldırırken)."""
    s = QLocalSocket()
    s.connectToServer(name)
    if not s.waitForConnected(300):
        return False
    ctypes.windll.user32.AllowSetForegroundWindow(-1)  # açık olan kopya öne gelebilsin
    s.write(request)
    s.waitForBytesWritten(2000)  # öteki pencere o an meşgul olabilir
    return True


def answer(server, bridge):
    s = server.nextPendingConnection()
    if s.bytesAvailable() or s.waitForReadyRead(300):
        (bridge.quitRequested if s.readAll().data() == b"quit" else bridge.windowRequested).emit()
    s.deleteLater()


def load_window(bridge):
    qml = QQmlApplicationEngine()
    qml.addImportPath(str(HERE / "ui"))
    qml.setInitialProperties({"lumune": bridge})
    qml.load(QUrl.fromLocalFile(str(HERE / "ui" / "Main.qml")))
    if not qml.rootObjects():
        raise RuntimeError("Arayüz yüklenemedi")
    bridge.languageChanged.connect(qml.retranslate)
    return qml, qml.rootObjects()[0]


def check(app, report):
    """Lumune.exe --check rapor.json: ampule dokunmadan arayüzü ve ekran okumayı dener."""
    import json

    from PySide6.QtCore import QEventLoop
    from PySide6.QtQuick import QQuickWindow  # noqa: F401  (grabWindow için)

    from colors import ColorPicker
    from engine import Screen

    bridge = Bridge()
    qml, window = load_window(bridge)
    window.setFlag(Qt.WindowType.WindowDoesNotAcceptFocus, True)
    window.setPosition(-6000, 200)
    window.show()
    loop = QEventLoop()
    QTimer.singleShot(2500, loop.quit)
    loop.exec()
    window.grabWindow().save(str(Path(report).with_suffix(".png")))
    seen = []
    for display, name in zip(bridge._displays, bridge.screens):
        screen, frame, end = Screen(display.id), None, time.monotonic() + 3
        while frame is None and time.monotonic() < end:
            frame = screen.grab()
            time.sleep(0.02)
        size = screen.tap.shape if frame is not None else None
        screen.close()
        seen.append({"name": name, "white": display.white, "size": size,
                     "color": None if frame is None else [round(float(c), 3) for c in ColorPicker().pick(frame)[0]]})
    result = {"frozen": FROZEN, "screens": seen}
    window.close()
    Path(report).write_text(json.dumps(result), encoding="utf-8")
    del qml
    return 0 if seen and all(s["size"] for s in seen) else 1


def main():
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Lumune.App")
    app = QApplication(sys.argv)
    app.setApplicationName("Lumune")
    app.setWindowIcon(QIcon(str(HERE / "assets" / "lumune.ico")))
    app.setQuitOnLastWindowClosed(False)
    if "--check" in sys.argv:
        return check(app, sys.argv[sys.argv.index("--check") + 1])
    name = "Lumune-" + os.environ.get("USERNAME", "")
    leaving = "--quit" in sys.argv
    if already_running(name, b"quit" if leaving else b"show") or leaving:
        return 0
    QLocalServer.removeServer(name)
    server = QLocalServer()
    server.listen(name)
    ctypes.windll.kernel32.CreateMutexW(None, False, "LumuneRunning")  # kurulum programı açık olduğunu buradan anlar

    bridge = Bridge()

    def screens_moved(_):  # Windows yeni düzene birkaç adımda geçer: bir hemen, bir de oturunca bak
        for wait in (600, 3000):
            QTimer.singleShot(wait, bridge.refreshScreens)

    for change in (app.screenAdded, app.screenRemoved, app.primaryScreenChanged):
        change.connect(screens_moved)
    qml, window = load_window(bridge)
    paint_title_bar(window)
    tray = Tray(bridge, window)
    server.newConnection.connect(lambda: answer(server, bridge))

    def finish():
        window.hide()
        tray.icon.hide()
        bridge.save()
        bridge.leave(12)
        bridge.link.shut()
        app.quit()

    bridge.quitRequested.connect(finish)
    app.commitDataRequest.connect(lambda _: bridge.leave(4))  # Windows kapanırken

    bridge.begin()
    if "--tray" in sys.argv:
        bridge.toggle()
    else:
        tray.show()
    code = app.exec()
    del qml
    return code


if __name__ == "__main__":
    sys.exit(main())
