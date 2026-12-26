"""Ekranı okuyup rengi ampule aktaran motor. Arayüzü bilmez."""
import threading
import time
from dataclasses import dataclass

import numpy as np

from bulb import Bulb, find_bulbs, is_yeelight  # başka marka: aynı işlevleri veren bir modül yeter
from colors import ColorPicker, Smoother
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
    taken: tuple | None = None  # başka uygulamanın lambaya verdiği (color, bright, kelvin): geri yollanmaz
    dark: bool = False  # lamba kapalı: ekran okunmaz, bir şey yollanmaz


def to_255(color):
    return tuple(int(round(float(c) * 255)) for c in color)


def run(grab, bulb, look, stop, fps=20, seconds=None, on_color=None, on_link=None, source=None):
    """stop kurulana kadar ekrandaki rengi ampule yollar. bulb None ise yalnızca hesaplar.

    on_color(rgb 0-1 üçlüsü, parlaklık 1-100), on_link(bağlı mı) bu iş parçacığından çağrılır.
    """
    source = source or Source()
    picker, smoother, own = ColorPicker(look.vivid), Smoother(), Smoother(0.15, 0.06)
    target, linked, reported = None, True, False
    manual, shown, before, blend, dark, white = source.manual, None, None, 1.0, False, False
    started = previous = time.perf_counter()
    while not stop.is_set() and (seconds is None or time.perf_counter() - started < seconds):
        tick = time.perf_counter()
        if source.dark:
            dark, previous = True, tick
            stop.wait(0.1)
            continue
        if dark:  # yeniden yandı: her şeyi baştan yolla
            dark = False
            if bulb is not None:
                bulb.last_rgb = bulb.last_ct = bulb.last_bright = None
        picker.vivid = look.vivid
        smoother.slow, smoother.fast = look.smoothing()
        if manual != source.manual:  # ekran <-> kendi rengi: son renkten yumuşakça geç
            manual, before, blend = source.manual, shown, 0.0
            smoother.value = own.value = None
        value, taken = None, source.taken if manual else None
        if taken:
            source.taken, own.value, blend = None, None, 1.0
        if manual:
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
            white = bool(manual and source.kelvin and blend == 1 and (white or np.abs(own.value - aim)[:3].max() < 0.02))
            color, bright = np.clip(value[:3], 0, 1), round(float(value[3]))
            if on_color:
                on_color(tuple(map(float, color)), bright)
            if bulb is not None:
                rgb255 = to_255(color)
                try:
                    if not linked:
                        bulb.connect_music(cancel=stop.is_set)
                        linked = True
                        if reported and on_link:
                            on_link(True)
                        reported = False
                    if taken:
                        bulb.assume(to_255(taken[0]), *taken[1:])
                    bulb.show(rgb255, bright, keep=not manual, kelvin=source.kelvin if white else 0)
                except OSError:
                    if linked:
                        linked = False  # kısa kopma: beklemeden yeniden bağlan
                    else:
                        if not reported and on_link:
                            on_link(False)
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

    def __init__(self, look, ip="", display="", on_state=None, on_color=None, source=None, mac="",
                 screen=Screen, bulb=Bulb, find=find_bulbs, check=is_yeelight):
        self.look, self.ip, self.display, self.source = look, ip, display, source or Source()
        self.on_state = on_state or (lambda state, message: None)
        self.on_color = on_color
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
            self.on_state("searching", "")
            if not (self.ip and self._check(self.ip)):
                self.ip = pick_lamp(self._find(), self.mac).ip
            if self._stop.is_set():
                return
            self.on_state("connecting", "")
            bulb = self.bulb = self._bulb(self.ip)
            bulb.start(cancel=self._stop.is_set)

            def grab():
                nonlocal screen, display
                if screen is None or display != self.display:  # ekran çalışırken değiştirilebilir
                    if screen is not None:
                        screen.close()
                    display = self.display
                    screen = self._screen(display)
                return screen.grab()

            self.on_state("on", "")
            run(grab, bulb, self.look, self._stop, on_color=self.on_color, source=self.source,
                on_link=lambda ok: self.on_state(*(("on", "") if ok else (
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
            if bulb is not None and not bulb.restore() and not problem:
                problem = "Ampul eski ışığına döndürülemedi. Elektriği kapalı olabilir."
            self.on_state("error" if problem else "off", problem)
