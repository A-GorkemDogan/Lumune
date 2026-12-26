"""Ekranı okuyup rengi ampule aktaran motor. Arayüzü bilmez."""
import threading
import time
from dataclasses import dataclass

import numpy as np

from bulb import Bulb, Walled, find_bulbs, is_yeelight, look_of  # başka marka: aynı işlevleri veren bir modül yeter
from colors import ColorPicker, Smoother
from flow import Flow, Player
from screens import Screen


@dataclass
class Look:
    """Işığın karakteri. Çalışırken değiştirilebilir."""
    vivid: float = 0.85  # 0 doğal, 1 en canlı
    speed: float = 0.5  # 0 ağır geçiş, 1 anında
    low: int = 5  # karanlık sahnede parlaklık, 1-100
    high: int = 80  # parlak sahnede parlaklık, 1-100

    def smoothing(self):
        """(küçük değişim, ani değişim) için geçiş süresi, saniye."""
        k = 0.16 ** self.speed
        return k, 0.2 * k


@dataclass
class Source:
    """Işığın nereden geldiği. Çalışırken değiştirilebilir."""
    manual: bool = False  # True: ekran okunmaz, color ve bright geçerlidir
    hold: bool = False  # True: ekrandan gelen son renk tutulur
    color: tuple = (1.0, 1.0, 1.0)
    bright: int = 60
    kelvin: int = 0  # 0 değilse beyaz ışık; color o beyazın yaklaşık rengidir
    flow: Flow | None = None  # doluysa ışık renkler arasında dolaşır, color ve kelvin beklemede kalır
    taken: "tuple | Taken | None" = None  # başka uygulamanın lambaya verdiği (color, bright, kelvin) ya da akış: geri yollanmaz
    dark: bool = False  # lamba kapalı: ekran okunmaz, bir şey yollanmaz
    seen: str = ""  # lambayı son bıraktığımız ışık (look_of); başlarken başkaysa bu arada başka yerden değiştirilmiştir


@dataclass
class Taken:
    """Başka uygulamanın lambada başlattığı akış."""
    flow: Flow
    steps: list
    params: str  # lambanın bildirdiği dizi
    since: float  # ne zaman duyduk (time.monotonic)


def to_255(color):
    return tuple(int(round(float(c) * 255)) for c in color)


def run(grab, bulb, look, stop, fps=20, seconds=None, on_color=None, on_link=None, source=None, on_taken=None, given=False):
    """stop kurulana kadar ekrandaki rengi ampule yollar. bulb None ise yalnızca hesaplar.

    on_color(rgb 0-1 üçlüsü, parlaklık 1-100, akıştaki yeri ya da -1), on_link(bağlı mı, hata), on_taken(lambanın hâli) bu iş parçacığından çağrılır.
    on_taken: ekran izlenirken başka bir uygulama lambayı devraldı; karşılığında source.manual ve source.taken beklenir.
    given: source.taken baştan bekleniyor.
    """
    source = source or Source()
    picker, smoother, own = ColorPicker(look.vivid), Smoother(), Smoother(0.15, 0.06)
    target, linked, reported = None, True, False
    manual, shown, before, blend, dark, white = source.manual, None, None, 1.0, False, False
    started = previous = time.perf_counter()
    wait_until = started + 2 if given else 0.0
    player, playing = None, None  # süren akış
    while not stop.is_set() and (seconds is None or time.perf_counter() - started < seconds):
        tick = time.perf_counter()
        if source.dark:
            dark, previous = True, tick
            stop.wait(0.1)
            continue
        if tick < wait_until and not source.taken:
            previous = tick
            stop.wait(0.02)
            continue
        wait_until = 0.0
        if dark:  # yeniden yandı: her şeyi baştan yolla
            dark = False
            if bulb is not None:
                bulb.forget()
        picker.vivid = look.vivid
        smoother.slow, smoother.fast = look.smoothing()
        if manual != source.manual:  # ekran <-> kendi rengi: son renkten yumuşakça geç
            manual, before, blend = source.manual, shown, 0.0
            smoother.value = own.value = None
        value, taken = None, source.taken if manual else None
        if taken:
            source.taken = None
        flow, place = (taken.flow if isinstance(taken, Taken) else source.flow) if manual else None, -1
        if isinstance(taken, Taken):
            player, playing = Player(taken.steps, taken.since, tuple(shown) if shown is not None else None), flow
        if flow is None or bulb is not None and not bulb.calm:
            player = playing = None
        if manual:
            if player:
                now, place = player.at(time.monotonic())
                aim = np.array([*now[:3], now[3] / 100])
            elif flow:  # daha başlamadı: ilk rengine doğru git
                first = flow.steps(flow.focus or 0.0, True)[0].rgb
                aim = np.array([*((first >> shift & 255) / 255 for shift in (16, 8, 0)), flow.bright / 100])
            else:
                aim = np.array([*source.color, source.bright / 100])
            value = own.step(aim, tick - previous) * (1, 1, 1, 100)
        else:
            if not (source.hold and smoother.value is not None):
                frame = grab()
                if frame is not None:
                    color, level = picker.pick(frame)
                    target = np.append(color, level)
                if target is not None:
                    smoother.step(target, tick - previous)
            if smoother.value is not None:
                level = min(max(float(smoother.value[3]) * 1.2, 0), 1)
                value = np.append(smoother.value[:3], look.low + (look.high - look.low) * level)
        if value is not None:
            if blend < 1:
                blend = min(blend + (tick - previous) / 0.8, 1.0)
                if before is not None:
                    value = before + (value - before) * blend * blend * (3 - 2 * blend)
            shown = value
            # Beyaza önce renkle yaklaşılır, tona varınca ampulün kendi beyazına geçilir: arada sıçrama olmaz
            kelvin = 0 if flow else source.kelvin
            white = bool(manual and kelvin and blend == 1 and (white or np.abs(own.value - aim)[:3].max() < 0.02))
            color, bright = np.clip(value[:3], 0, 1), round(float(value[3]))
            if on_color:
                on_color(tuple(map(float, color)), bright, place)
            if flow and bulb is None and playing is not flow:
                at = place if flow.focus is None else flow.focus
                player, playing = Player(flow.steps(at, True), time.monotonic(), tuple(value), at), flow
            if bulb is not None:
                rgb255 = to_255(color)
                try:
                    if not linked:
                        bulb.reconnect(cancel=stop.is_set)
                        linked = True
                        if reported and on_link:
                            on_link(True, None)
                        reported = False
                    if isinstance(taken, Taken):
                        bulb.assume_flow(taken.flow, taken.params)
                    elif taken:
                        bulb.assume(to_255(taken[0]), *taken[1:])
                    settled = manual and (bulb.calm or blend == 1 and (white or not kelvin))
                    if settled and flow:
                        at = place if playing and (flow.focus is None or playing == flow) else flow.focus or 0.0
                        steps = bulb.play(flow, at)
                        if steps:
                            player, playing = Player(steps, time.monotonic(), tuple(value), at), flow
                    elif settled:
                        bulb.rest(to_255(aim[:3]), round(float(aim[3]) * 100), kelvin)
                    else:
                        bulb.show(rgb255, bright, keep=not manual)
                except OSError as e:
                    if linked and not isinstance(e, Walled):
                        if on_taken and not manual and (props := bulb.overruled()):
                            wait_until = time.perf_counter() + 2
                            on_taken(props)
                        else:
                            linked = False  # kısa kopma: beklemeden yeniden bağlan
                    else:
                        linked = False
                        if not reported and on_link:
                            on_link(False, e)
                        reported = True
                        stop.wait(1.5)
        previous = tick
        stop.wait(max(0.0, tick + 1 / fps - time.perf_counter()))


NO_LAMP = "Ampul bulunamadı. Elektriği ve Yeelight uygulamasında LAN Kontrolü açık mı? Bilgisayarla aynı ağda mı?"


def pick_lamp(found, mac=""):
    """Bulunanlardan kullanıcının seçtiği ampul (adresi değişmiş olabilir); seçim yoksa ilk renkli olan."""
    lamps = [lamp for lamp in found if lamp.color]
    if mac:
        lamps = [lamp for lamp in lamps if lamp.mac == mac]
    if not lamps:
        raise ConnectionError("Seçili ampul bulunamadı. Elektriği açık mı? Ampul sayfasından başkasını seçebilirsin." if mac and found
                              else NO_LAMP)
    return lamps[0]


class Engine:
    """Aç/kapat düğmesinin arkasındaki iş parçacığı.

    Durumlar: off, searching, connecting, on, lost, stopping, error
    """

    def __init__(self, look, ip="", display="", on_state=None, on_color=None, source=None, mac="", on_taken=None,
                 screen=Screen, bulb=Bulb, find=find_bulbs, check=is_yeelight):
        self.look, self.ip, self.display, self.source = look, ip, display, source or Source()
        self.on_state = on_state or (lambda state, message: None)
        self.on_color, self.on_taken = on_color, on_taken  # on_taken(lambanın hâli, ekran izlenirken mi)
        self.left = None  # durunca lambayı bıraktığımız hâl
        self._screen, self._bulb, self._find, self._check = screen, bulb, find, check
        self.mac, self.bulb = mac, None
        self._stop = threading.Event()
        self._thread = None

    @property
    def alive(self):
        return self._thread is not None and self._thread.is_alive()

    def start(self):
        if not self.alive:
            self._stop.clear()
            self._thread = threading.Thread(target=self._work, name="lumune-engine", daemon=True)
            self._thread.start()

    def stop(self, wait=0):
        """Ampulü eski hâline döndürüp durur. wait: en çok bu kadar saniye bekle."""
        if self.alive:
            self._stop.set()
            self.on_state("stopping", "")
            if wait:
                self._thread.join(wait)
        return not self.alive

    def _work(self):
        bulb, screen, display, problem = None, None, None, ""
        try:
            self.left = None
            self.on_state("searching", "")
            if not (self.ip and self._check(self.ip)):
                self.ip = pick_lamp(self._find(), self.mac).ip
            if self._stop.is_set():
                return
            self.on_state("connecting", "")
            bulb = self.bulb = self._bulb(self.ip)
            bulb.start(cancel=self._stop.is_set, calm=self.source.manual)
            changed = bool(self.on_taken and self.source.seen and look_of(bulb.saved) not in ("", self.source.seen))
            if changed:
                self.on_taken(bulb.saved, False)

            def grab():
                nonlocal screen, display
                if screen is None or display != self.display:  # ekran çalışırken değiştirilebilir
                    if screen is not None:
                        screen.close()
                    display = self.display
                    screen = self._screen(display)
                return screen.grab()

            self.on_state("on", "")
            run(grab, bulb, self.look, self._stop, on_color=self.on_color, source=self.source, given=changed and self.source.manual,
                on_taken=self.on_taken and (lambda props: self.on_taken(props, True)),
                on_link=lambda ok, e: self.on_state(*(("on", "") if ok else ("lost", e.args[0]) if isinstance(e, Walled) else (
                    "lost", "Ampul cevap vermiyor. Elektriği gelince kendiliğinden bağlanır."))))
        except OSError as e:
            if not self._stop.is_set():
                own = isinstance(e, ConnectionError) and e.errno is None and e.args
                problem = e.args[0] if own else "Ampule bağlanılamadı. Elektriğini kontrol edip yeniden dene."
        except Exception as e:  # beklenmeyen hata: ışık yine de eski hâline dönsün
            problem = f"Beklenmeyen bir sorun oldu. Yeniden dene. ({type(e).__name__})"
        finally:
            self.bulb = None
            if screen is not None:
                screen.close()
            if bulb is not None:
                if bulb.restore():
                    self.left = bulb.saved
                elif not problem:
                    problem = "Ampul eski ışığına döndürülemedi. Elektriği kapalı olabilir."
            self.on_state("error" if problem else "off", problem)
