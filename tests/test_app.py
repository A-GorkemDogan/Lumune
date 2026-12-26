"""Gerçek ampule ve kullanıcının ayarlarına dokunmayan testler: python -m unittest discover tests"""
import colorsys
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bulb import Bulb, Lamp, Link, at_home, describe  # noqa: E402
from colors import ColorPicker, Smoother  # noqa: E402
import moon  # noqa: E402
import settings  # noqa: E402
from engine import Engine, Look, Source, run  # noqa: E402
import screens  # noqa: E402
from screens import Display  # noqa: E402


def frame(*parts):
    """parts: (oran, (r, g, b)) -> 90x160 BGR kare"""
    img, x = np.zeros((90, 160, 3), np.uint8), 0
    for share, rgb in parts:
        end = x + round(160 * share)
        img[:, x:end] = rgb[::-1]
        x = end
    return img


def hue(rgb):
    return colorsys.rgb_to_hsv(*map(float, rgb))[0] * 360


class FakeBulb(threading.Thread):
    """Gerçek ampul gibi JSON konuşan ve Music Mode'da geri bağlanan sunucu."""

    def __init__(self, ip="127.0.0.1", port=0, off_ends_music=False, **state):
        super().__init__(daemon=True)
        self.ip, self.off_ends_music, self.controls = ip, off_ends_music, []
        self.state = {"power": "on", "bright": "29", "color_mode": "2", "ct": "6500",
                      "rgb": "255", "hue": "240", "sat": "100", "music_on": "0", "name": ""} | state
        self.before = dict(self.state)
        self.streamed, self.music = [], []
        self.server = socket.create_server((ip, port))
        self.port = self.server.getsockname()[1]
        self.start()

    def run(self):
        while True:
            conn, _ = self.server.accept()
            self.controls.append(conn)
            threading.Thread(target=self.serve, args=(conn, False), daemon=True).start()

    def serve(self, conn, streaming):
        try:
            for line in conn.makefile("r", encoding="utf-8"):
                m = json.loads(line)
                if streaming:
                    self.streamed.append((m["method"], m["params"]))
                result = self.apply(m["method"], m["params"])
                if not streaming:
                    conn.sendall(b'{"method":"props","params":{"power":"on"}}\r\n')
                    conn.sendall((json.dumps({"id": m["id"], "result": result}) + "\r\n").encode())
        except OSError:
            pass

    def apply(self, method, p):
        s = self.state
        if method == "get_prop":
            return [s.get(k, "") for k in p]
        if s["power"] == "off" and method not in ("set_power", "set_music"):
            return {"code": -1, "message": "client quota or state error"}
        if method == "set_rgb":
            s.update(rgb=str(p[0]), color_mode="1")
        elif method == "set_ct_abx":
            s.update(ct=str(p[0]), color_mode="2")
        elif method == "set_hsv":
            s.update(hue=str(p[0]), sat=str(p[1]), color_mode="3")
        elif method == "set_bright":
            s["bright"] = str(p[0])
        elif method == "set_power":
            s["power"] = p[0]
            if p[0] == "off" and self.off_ends_music:
                self.end_music()
        elif method == "set_music" and p[0] == 1:
            conn = socket.create_connection((p[1], p[2]), 2, source_address=(self.ip, 0))
            conn.settimeout(None)
            s["music_on"] = "1"
            self.music.append(conn)
            threading.Thread(target=self.serve, args=(conn, True), daemon=True).start()
        return ["ok"]

    def end_music(self):
        self.state["music_on"] = "0"
        for conn in self.music:
            try:
                conn.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            conn.close()

    def power_cut(self):
        """Duvardaki anahtar kapatılıp açıldı: bağlantılar kopar, lamba kendi varsayılan rengiyle yanar."""
        self.end_music()
        self.state.update(power="on", color_mode="2", ct="4000", bright="100")
        for conn in self.controls:
            try:
                conn.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        self.controls.clear()


class Colors(unittest.TestCase):
    def test_vivid_minority_beats_dull_majority(self):
        c, _ = ColorPicker().pick(frame((0.7, (110, 95, 80)), (0.3, (20, 60, 240))))
        self.assertTrue(200 < hue(c) < 250, hue(c))

    def test_two_colors_do_not_blend_into_third(self):
        c, _ = ColorPicker().pick(frame((0.6, (230, 30, 20)), (0.4, (20, 60, 240))))
        self.assertTrue(hue(c) < 20 or hue(c) > 340, hue(c))

    def test_red_around_zero_degrees(self):
        c, _ = ColorPicker().pick(frame((0.5, (240, 20, 0)), (0.5, (240, 0, 20))))
        self.assertGreater(c[0], 0.95)
        self.assertLess(max(c[1], c[2]), 0.1)

    def test_gray_is_white_and_black_is_dark(self):
        c, level = ColorPicker().pick(frame((1, (128, 128, 128))))
        np.testing.assert_allclose(c, 1, atol=0.01)
        self.assertAlmostEqual(level, 0.5, delta=0.02)
        c, level = ColorPicker().pick(frame((1, (0, 0, 0))))
        self.assertTrue(np.isfinite(c).all())
        self.assertEqual(level, 0)

    def test_muted_scene_gets_vivid_but_keeps_hue(self):
        muted = frame((1, (62, 78, 48)))
        natural, _ = ColorPicker(vivid=0).pick(muted)
        strong, _ = ColorPicker().pick(muted)
        self.assertLess(min(strong), 0.6 * min(natural))
        self.assertAlmostEqual(hue(strong), hue(natural), delta=2)

    def test_faint_tint_shows_but_near_gray_stays_neutral(self):
        def saturation(rgb):
            c, _ = ColorPicker().pick(frame((1, rgb)))
            return 1 - min(c)
        self.assertGreater(saturation((95, 100, 110)), 0.5)  # God of War'ın mat mavisi
        self.assertLess(saturation((200, 202, 205)), 0.15)

    def test_corner_hud_does_not_take_over_dark_scene(self):
        img = frame((1, (34, 30, 24)))
        img[78:88, 3:50] = (25, 25, 230)  # sol altta kırmızı can barı
        img[2:22, 130:157] = (70, 200, 60)  # sağ üstte yeşil harita
        c, _ = ColorPicker().pick(img)
        self.assertTrue(20 < hue(c) < 50, hue(c))

    def test_near_tie_does_not_flicker(self):
        p, hues = ColorPicker(), []
        for i in range(10):
            red = 0.52 if i % 2 == 0 else 0.48
            c, _ = p.pick(frame((red, (230, 0, 0)), (1 - red, (0, 0, 230))))
            hues.append(round(hue(c)))
        self.assertEqual(len(set(hues)), 1, hues)

    def test_smoother_fast_on_cuts_slow_on_drift(self):
        def progress(size):
            s = Smoother()
            s.step([0.0], 0.05)
            return s.step([size], 0.05)[0] / size
        self.assertGreater(progress(1.0), 0.4)
        self.assertLess(progress(0.05), 0.2)


class EndToEnd(unittest.TestCase):
    def visible(self, s):
        keys = {"1": ("rgb",), "2": ("ct",), "3": ("hue", "sat")}[s["color_mode"]]
        return {k: s[k] for k in ("power", "bright", "color_mode", *keys)}

    def play(self, fake, seconds=1.0, grab=None):
        bulb = Bulb("127.0.0.1", fake.port)
        bulb.start()
        try:
            run(grab or (lambda: frame((1, (0, 200, 0)))), bulb, Look(), threading.Event(), seconds=seconds)
            time.sleep(0.1)
            live = dict(fake.state)
        finally:
            self.assertTrue(bulb.restore())
        return live

    def test_stream_then_restore_white(self):
        fake = FakeBulb()
        live = self.play(fake)
        self.assertEqual(int(live["rgb"]), 0x00FF00)
        self.assertGreater(int(live["bright"]), 60)
        self.assertEqual(self.visible(fake.state), self.visible(fake.before))

    def test_restore_color_hsv_and_off(self):
        for state in ({"color_mode": "1", "rgb": "16711752"}, {"color_mode": "3"}, {"power": "off"}):
            with self.subTest(state):
                fake = FakeBulb(**state)
                self.assertEqual(self.play(fake, 0.3)["power"], "on")
                self.assertEqual(self.visible(fake.state), self.visible(fake.before))

    def test_static_screen_sends_nothing_new(self):
        fake = FakeBulb()
        self.play(fake, 1.0)
        self.assertLessEqual(len(fake.streamed), 4, fake.streamed)

    def test_reconnects_when_stream_drops(self):
        fake, n = FakeBulb(), [0]

        def grab():
            n[0] += 1
            if n[0] == 8:
                fake.music[0].shutdown(socket.SHUT_RDWR)
                fake.music[0].close()
            return frame((1, tuple(int(c * 255) for c in colorsys.hsv_to_rgb(n[0] % 40 / 40, 1, 1))))
        self.play(fake, 2.0, grab)
        self.assertGreaterEqual(len(fake.music), 2)
        self.assertEqual(self.visible(fake.state), self.visible(fake.before))


class Sources(unittest.TestCase):
    """Rengi sabitleme ve kullanıcının kendi rengi."""

    def play(self, source, steps, scene=(0, 200, 0)):
        """steps: (saniye, işlev) sırası. Her adımdan önceki son rengi ve o ana dek okunan kare sayısını döndürür."""
        self.scene, seen, out, stop, frames = scene, [], [], threading.Event(), [0]

        def grab():
            frames[0] += 1
            return frame((1, self.scene))
        t = threading.Thread(target=run, args=(grab, None, Look(), stop),
                             kwargs={"on_color": lambda c, b: seen.append((c, b)), "source": source})
        t.start()
        for seconds, action in steps:
            time.sleep(seconds)
            out.append((seen[-1], frames[0]))
            action()
        stop.set()
        t.join(2)
        self.seen = seen
        return out

    def test_hold_keeps_color_and_resume_follows_again(self):
        source = Source()

        def hold():
            source.hold, self.scene = True, (200, 0, 0)
        (green, _), (_, n1), (held, n2), (red, _) = self.play(source, [
            (0.6, hold), (0.15, lambda: None), (0.6, lambda: setattr(source, "hold", False)), (1.2, lambda: None)])
        self.assertAlmostEqual(hue(green[0]), 120, delta=2)
        self.assertEqual(held, green)
        self.assertEqual(n1, n2)  # sabitken ekran okunmaz
        self.assertLess(hue(red[0]), 10)

    def test_own_color_ignores_screen_and_comes_back(self):
        source = Source(manual=True, color=(0.2, 0.0, 1.0), bright=33)

        def change():
            source.color, source.bright = (1.0, 0.5, 0.0), 90
        (own, n), (changed, n2), (game, _) = self.play(source, [
            (0.4, change), (0.8, lambda: setattr(source, "manual", False)), (1.3, lambda: None)])
        self.assertEqual((own[1], n, n2), (33, 0, 0))
        np.testing.assert_allclose(own[0], (0.2, 0, 1), atol=0.01)
        np.testing.assert_allclose(changed[0], (1, 0.5, 0), atol=0.02)
        self.assertEqual(changed[1], 90)
        self.assertAlmostEqual(hue(game[0]), 120, delta=2)

    def test_switching_is_gradual(self):
        source = Source(color=(1.0, 0.0, 0.0), bright=100)
        self.play(source, [(0.5, lambda: setattr(source, "manual", True)), (1.2, lambda: None)])
        red = [c[0] for c, _ in self.seen]
        self.assertLess(max(b - a for a, b in zip(red, red[1:])), 0.3)
        self.assertGreater(red[-1], 0.98)

    def test_steady_color_still_notices_a_restarted_bulb(self):
        fake = FakeBulb()
        bulb = Bulb("127.0.0.1", fake.port)
        bulb.start()
        try:
            bulb.show((255, 0, 0), 50)
            bulb.show((255, 0, 0), 50)
            bulb.sent_at -= 6
            bulb.show((255, 0, 0), 50)
            time.sleep(0.2)
            self.assertEqual([m for m, _ in fake.streamed], ["set_rgb", "set_bright", "set_bright"])
        finally:
            bulb.restore()


LAPTOP = Display((r"\\?\DISPLAY#BOE0A74#4&1&0&UID1#{x}",), "", r"\\.\DISPLAY1", 0, 0, True)
TV = Display((r"\\?\DISPLAY#SAM7788#4&1&0&UID9#{x}",), "SAMSUNG TV", r"\\.\DISPLAY5", 1920, 0, False, 2.5)


class Screens(unittest.TestCase):
    def test_choose(self):
        moved = Display((TV.id.replace("UID9", "UID4"),), TV.name, TV.port, 1920, 0, False)  # aynı televizyon, başka giriş
        twin = Display((TV.id.replace("UID9", "UID5"),), TV.name, r"\\.\DISPLAY6", 5760, 0, False)
        cloned = Display(LAPTOP.ids + TV.ids, "SAMSUNG TV", LAPTOP.port, 0, 0, False)  # "Yinele": iki ekranda aynı görüntü
        for found, wanted, index in (([LAPTOP, TV], TV.id, 1), ([LAPTOP, TV], LAPTOP.id, 0), ([LAPTOP], TV.id, 0), ([TV], LAPTOP.id, 0),
                                     ([LAPTOP, moved], TV.id, 1), ([LAPTOP, moved, twin], TV.id, 0), ([LAPTOP, cloned], TV.id, 1),
                                     ([LAPTOP, TV], "", 0), ([], TV.id, -1)):
            self.assertEqual(screens.choose(found, wanted), index, (found, wanted))

    def test_hdr_color_is_read_as_seen(self):
        for rgb in ((200, 100, 50), (40, 90, 200), (120, 120, 120), (0, 0, 0), (255, 255, 255)):
            v = np.array(rgb) / 255
            linear = np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)
            for white in (1.0, 3.0):
                got = screens.from_hdr((linear * white).astype(np.float16)[None, None], white)[0, 0, ::-1]
                self.assertLessEqual(np.abs(got.astype(int) - rgb).max(), 1, (rgb, white, got))
        flame = screens.from_hdr(np.array([[[12.0, 4.0, 0.5], [np.inf, 0, -1]]], np.float16), 2.5)[0, :, ::-1]  # beyazdan çok daha parlak
        self.assertTrue(flame[0][0] == 255 and 140 < flame[0][1] < 170 and flame[0][2] < 70, flame)
        self.assertEqual(flame[1].tolist(), [255, 0, 0])

    def test_unplugged_screen_never_blocks_and_main_screen_takes_over(self):
        plugged, opened = [LAPTOP, TV], []

        class Tap:
            def __init__(self, display):
                opened.append(display)
                self.display = display

            def read(self):
                if self.display not in plugged:
                    raise OSError("0x887A0026")
                return frame((1, (9, 9, 9)))
        before = screens.displays, screens._Tap
        screens.displays, screens._Tap = lambda: list(plugged), Tap
        try:
            s = screens.Screen(TV.id)
            self.assertIsNotNone(s.grab())
            plugged.remove(TV)
            started = time.monotonic()
            self.assertIsNone(s.grab())
            self.assertLess(time.monotonic() - started, 0.1)
            while s.grab() is None and time.monotonic() - started < 2:
                time.sleep(0.02)
            self.assertEqual(opened, [TV, LAPTOP])
            plugged.clear()  # hiç ekran yok: çökme, yalnız bekle
            self.assertIsNone(s.grab())
        finally:
            screens.displays, screens._Tap = before


class FakeScreen:
    opened = []

    def __init__(self, display):
        self.display = display
        FakeScreen.opened.append(display)

    def grab(self):
        return frame((1, (0, 200, 0) if self.display != "tv" else (200, 0, 0)))

    def close(self):
        pass


class EngineThread(unittest.TestCase):
    def engine(self, fake, **kw):
        self.states, self.colors = [], []
        FakeScreen.opened = []
        options = dict(screen=FakeScreen, bulb=lambda ip: Bulb(ip, fake.port), find=lambda: [Lamp("127.0.0.1")], check=lambda ip: True)
        return Engine(Look(), "127.0.0.1", on_state=lambda s, m: self.states.append((s, m)),
                      on_color=lambda c, b: self.colors.append((c, b)), **(options | kw))

    def until(self, test, seconds=5):
        end = time.monotonic() + seconds
        while time.monotonic() < end and not test():
            time.sleep(0.02)
        self.assertTrue(test(), self.states)

    def test_start_change_screen_stop_restores(self):
        fake = FakeBulb()
        e = self.engine(fake)
        e.start()
        self.until(lambda: fake.state["rgb"] == str(0x00FF00))
        e.display = "tv"  # çalışırken ekran değiştir
        self.until(lambda: fake.state["rgb"] == str(0xFF0000))
        e.look.low = e.look.high = 20  # çalışırken ayar değiştir
        self.until(lambda: fake.state["bright"] == "20")
        self.assertTrue(e.stop(wait=5))
        self.assertEqual([s for s, _ in self.states], ["searching", "connecting", "on", "stopping", "off"])
        self.assertEqual(FakeScreen.opened, ["", "tv"])
        self.assertEqual((fake.state["color_mode"], fake.state["ct"], fake.state["bright"]), ("2", "6500", "29"))
        e.start()  # ikinci kez de çalışmalı
        self.until(lambda: self.states[-1][0] == "on")
        self.assertTrue(e.stop(wait=5))

    def test_bulb_loses_power_and_comes_back(self):
        fake, real = FakeBulb(), FakeBulb.apply
        e = self.engine(fake)
        e.start()
        self.until(lambda: fake.state["rgb"] == str(0x00FF00))
        fake.apply = lambda method, p: ["ok"] if method == "set_music" else real(fake, method, p)
        import bulb
        waited, bulb.Bulb.connect_music.__defaults__ = bulb.Bulb.connect_music.__defaults__, (1, 0.3, None)
        try:
            fake.music[0].shutdown(socket.SHUT_RDWR)
            fake.music[0].close()
            for i in range(200):  # renk değişsin ki kopma fark edilsin
                e.look.low = e.look.high = 20 + i % 50
                time.sleep(0.02)
                if self.states[-1][0] == "lost":
                    break
            self.assertEqual(self.states[-1][0], "lost")
            fake.apply = lambda method, p: real(fake, method, p)
            self.until(lambda: self.states[-1][0] == "on")
        finally:
            bulb.Bulb.connect_music.__defaults__ = waited
        self.assertTrue(e.stop(wait=5))
        self.assertEqual((fake.state["color_mode"], fake.state["bright"]), ("2", "29"))

    def test_missing_bulb_is_explained(self):
        e = self.engine(FakeBulb(), check=lambda ip: False, find=lambda: [])
        e.start()
        self.until(lambda: self.states[-1][0] == "error")
        self.assertIn("Ampul bulunamadı", self.states[-1][1])

    def test_stop_while_bulb_never_connects_back(self):
        fake = FakeBulb()
        fake.apply = lambda method, p, real=fake.apply: ["ok"] if method == "set_music" else real(method, p)
        e = self.engine(fake)
        e.start()
        self.until(lambda: self.states[-1][0] == "connecting")
        time.sleep(0.3)
        began = time.monotonic()
        self.assertTrue(e.stop(wait=5))
        self.assertLess(time.monotonic() - began, 3)
        self.assertEqual(self.states[-1], ("off", ""))

    def test_unexpected_crash_still_restores_bulb(self):
        class Broken(FakeScreen):
            def grab(self):
                raise RuntimeError("x")
        fake = FakeBulb()
        e = self.engine(fake, screen=Broken)
        e.start()
        self.until(lambda: self.states[-1][0] == "error")
        self.assertEqual((fake.state["color_mode"], fake.state["bright"]), ("2", "29"))


class Hostile(unittest.TestCase):
    """Ağdaki bozuk ya da kötü niyetli bir aygıt uygulamayı kilitleyemez, belleği dolduramaz."""

    def device(self, answer):
        """Her bağlantıya answer'ı yollayan aygıt; answer sayı ise o kadar bayt çöp."""
        server = socket.create_server(("127.0.0.1", 0))
        self.addCleanup(server.close)

        def serve():
            while True:
                try:
                    conn, _ = server.accept()
                    if isinstance(answer, int):
                        for _ in range(answer // 65536):
                            conn.sendall(b"x" * 65536)
                    else:
                        conn.sendall(answer)
                except OSError:
                    if server.fileno() < 0:
                        return
        threading.Thread(target=serve, daemon=True).start()
        return server.getsockname()[1]

    ANSWERS = (b"[]\r\n", b"5\r\n", b"null\r\n", b"{}\r\n" * 50, b"\xff\xfe\r\n", b"[" * 60000 + b"\r\n", 5_000_000,
               b'{"id":1,"result":{"power":"on"}}\r\n', b'{"id":1,"result":["on"]}\r\n', b'{"id":1,"result":[[],{},null]}\r\n',
               b'{"method":"props","params":[1]}\r\n{"id":1,"error":{"code":-1}}\r\n', b"HTTP/1.1 400 Bad Request\r\n\r\n")

    def test_search_survives_every_answer(self):
        with ThreadPoolExecutor(len(self.ANSWERS)) as pool:
            for answer, lamp in zip(self.ANSWERS, pool.map(lambda a: describe("127.0.0.1", self.device(a)), self.ANSWERS), strict=True):
                self.assertIsNone(lamp, answer if isinstance(answer, int) else answer[:40])

    def test_link_and_engine_survive_every_answer(self):
        def attack(answer):
            port, said, ended = self.device(answer), [], []
            link = Link(lambda state, ping: said.append(state), lambda *a: None, port=port)
            link.open("127.0.0.1")
            engine = Engine(Look(), "127.0.0.1", on_state=lambda state, message: ended.append(state), screen=FakeScreen,
                            bulb=lambda ip: Bulb(ip, port), check=lambda ip: True)
            engine.start()
            engine._thread.join(8)
            end = time.monotonic() + 4
            while "unreachable" not in said and time.monotonic() < end:
                time.sleep(0.02)
            alive = link._thread.is_alive()
            link.shut()
            return ended[-1], alive
        with ThreadPoolExecutor(len(self.ANSWERS)) as pool:
            for answer, result in zip(self.ANSWERS, pool.map(attack, self.ANSWERS), strict=True):
                self.assertEqual(result, ("error", True), answer if isinstance(answer, int) else answer[:40])

    def test_long_or_broken_names_stay_on_one_line(self):
        fake = FakeBulb(name="Salon\n\t" + "çok uzun " * 500)
        name = describe("127.0.0.1", fake.port).name
        self.assertTrue(name.startswith("Salon çok uzun") and len(name) <= 60 and "\n" not in name)


class Privacy(unittest.TestCase):
    """Lumune ev ağının dışına çıkmaz."""

    def test_only_home_addresses_are_ever_reached(self):
        for ip in ("192.168.1.20", "10.0.0.7", "172.16.4.4", "172.31.255.1", "169.254.3.3", "127.0.0.1"):
            self.assertTrue(at_home(ip), ip)
        for ip in ("8.8.8.8", "172.32.0.1", "100.64.0.1", "192.169.0.1", "1.1.1.1", "example.com", "", "192.168.1", "::1"):
            self.assertFalse(at_home(ip), ip)
        opened, real = [], socket.create_connection
        socket.create_connection = lambda *a, **k: opened.append(a)
        try:
            self.assertIsNone(describe("8.8.8.8"))
            with self.assertRaises(ConnectionError):
                Bulb("example.com").start()
        finally:
            socket.create_connection = real
        self.assertEqual(opened, [])

    def test_no_part_of_the_app_can_talk_to_the_internet(self):
        root = Path(__file__).resolve().parents[1]
        code = "\n".join(p.read_text("utf-8") for p in root.glob("*.py"))
        self.assertEqual(re.findall(r"^\s*(?:import|from)\s+(?:http|urllib|ssl|ftplib|smtplib|requests|xmlrpc)\b.*", code, re.M), [])
        for file in root.glob("ui/**/*.qml"):
            self.assertNotRegex(file.read_text("utf-8"), r"https?://|XMLHttpRequest|WebSocket|LocalStorage")


class Settings(unittest.TestCase):
    def setUp(self):
        self.old = os.environ.get("APPDATA")
        self.dir = tempfile.TemporaryDirectory()
        os.environ["APPDATA"] = self.dir.name

    def tearDown(self):
        os.environ["APPDATA"] = self.old or ""
        self.dir.cleanup()

    def test_round_trip_and_damaged_file(self):
        self.assertEqual(settings.load(), settings.DEFAULTS)
        self.assertTrue(settings.save(settings.DEFAULTS | {"low": 12, "ip": "1.2.3.4"}))
        self.assertEqual((settings.load()["low"], settings.load()["ip"]), (12, "1.2.3.4"))
        settings.path().write_text("{bozuk", encoding="utf-8")
        self.assertEqual(settings.load(), settings.DEFAULTS)
        settings.path().write_text('{"low": 90, "high": 40, "vivid": 7, "speed": "x", "screen": null}', encoding="utf-8")
        s = settings.load()
        self.assertEqual((s["low"], s["high"], s["vivid"], s["speed"], s["screen"]), (40, 40, 1.0, 0.5, ""))

    def test_own_color_survives_and_is_kept_in_range(self):
        settings.path().parent.mkdir(parents=True, exist_ok=True)
        settings.path().write_text('{"manual": true, "hue": 0.75, "sat": 4, "bright": 0}', encoding="utf-8")
        s = settings.load()
        self.assertEqual((s["manual"], s["hue"], s["sat"], s["bright"]), (True, 0.75, 1.0, 1))

    def test_default_look_keeps_the_approved_feel(self):
        slow, fast = Look().smoothing()
        self.assertAlmostEqual(slow, Smoother().slow, places=3)
        self.assertAlmostEqual(fast, Smoother().fast, places=3)
        self.assertEqual(Look(), Look(*(settings.DEFAULTS[k] for k in ("vivid", "speed", "low", "high"))))


class Moon(unittest.TestCase):
    def test_matches_the_calendar(self):
        # Takvimdeki anlar (UTC). 0.01 = yaklaşık 3,5 saat
        for date, expected in (("2026-08-12 17:37", 0), ("2026-12-09 00:52", 0), ("2026-12-17 05:43", 0.5),
                               ("2026-03-03 11:38", 1), ("2026-12-24 01:28", 1), ("2026-12-30 18:59", 1.5)):
            when = datetime.fromisoformat(date + "+00:00").timestamp()
            off = (moon.phase(when) - expected + 1) % 2 - 1
            self.assertLess(abs(off), 0.01, date)

    def test_moves_forward_every_hour(self):
        start = datetime(2026, 12, 1, tzinfo=timezone.utc).timestamp()
        for hour in range(24 * 60):
            step = (moon.phase(start + 3600 * (hour + 1)) - moon.phase(start + 3600 * hour)) % 2
            self.assertTrue(0.001 < step < 0.005, hour)


class Language(unittest.TestCase):
    def test_every_language_has_every_text(self):
        import re
        import lang
        root = Path(lang.__file__).parent
        qml = "\n".join(line.split("//")[0] for f in (root / "ui").rglob("*.qml") for line in f.read_text(encoding="utf-8").splitlines())
        asked = set(re.findall(r'qsTr\("([^"]*)"\)', qml))
        self.assertGreater(len(asked), 60)
        self.assertIn("en", lang.LANGUAGES)
        python = "".join((root / f).read_text(encoding="utf-8") for f in ("app.py", "engine.py", "bulb.py"))
        said = set(re.findall(r'tr\("([^"]*)"\)', python)) | set(lang.LANGUAGES["en"][1])
        for code, (name, words) in lang.LANGUAGES.items():
            if code != "tr":
                self.assertEqual((asked | said) - set(words), set(), code)  # eksik
                self.assertEqual({t for t in words if t not in asked and t not in python}, set(), code)  # artık kullanılmayan
                self.assertTrue(name and all(words.values()), code)
        bare = {t for t in re.findall(r'"([^"]*)"', re.sub(r'qsTr\("[^"]*"\)', "", qml))
                if t in lang.LANGUAGES["en"][1] or re.search("[çğıöşüÇĞİÖŞÜ]", t)}
        self.assertEqual(bare, set())  # çevrilmeden yazılmış
        self.assertEqual({t for t in lang.LANGUAGES["en"][1].values() if re.search("[çğıöşüÇĞİÖŞÜ]", t)}, set())

    def test_language_follows_windows_until_chosen(self):
        import lang
        self.assertEqual([lang.choose("", ["tr-TR"]), lang.choose("", ["de-DE", "tr-TR"]), lang.choose("", []),
                          lang.choose("en", ["tr-TR"]), lang.choose("tr", ["en-US"]), lang.choose("xx", ["tr"])],
                         ["tr", "en", "en", "en", "tr", "tr"])

    def test_new_language_is_only_a_new_file(self):
        import lang
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "de.json").write_text('{"name": "Deutsch", "words": {"Ekran": "Bildschirm"}}', encoding="utf-8")
            (Path(d) / "xx.json").write_text("{bozuk", encoding="utf-8")
            old, lang.LANGUAGES = lang.LANGUAGES, lang.read(Path(d))
            try:
                self.assertEqual({k: v[0] for k, v in lang.LANGUAGES.items()}, {"tr": "Türkçe", "de": "Deutsch"})
                self.assertEqual(lang.choose("", ["de-AT", "tr-TR"]), "de")
                lang.current = "de"
                self.assertEqual((lang.tr("Ekran"), lang.tr("Ampul")), ("Bildschirm", "Ampul"))  # eksik söz Türkçe kalır
            finally:
                lang.LANGUAGES, lang.current = old, "tr"


class Lamps(unittest.TestCase):
    """Arayüz köprüsü + gerçek motor + gerçek bağlantı, sahte ampulle."""

    def setUp(self):
        import app
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        self.app, self.qt = app, QApplication.instance() or QApplication([])
        self.old = os.environ.get("APPDATA"), app.find_bulbs, app.Link, app.mac_of
        self.dir = tempfile.TemporaryDirectory()
        os.environ["APPDATA"] = self.dir.name
        app.mac_of = lambda ip: "mac-" + ip
        app.find_bulbs = lambda: []

    def tearDown(self):
        self.bridge.engine.stop(wait=5)
        self.bridge.link.shut()
        self.bridge._save_soon.stop()
        os.environ["APPDATA"] = self.old[0] or ""
        self.app.find_bulbs, self.app.Link, self.app.mac_of = self.old[1:]
        self.dir.cleanup()

    def open(self, fake, **saved):
        settings.save(settings.DEFAULTS | {"ip": fake.ip, "manual": True, "hue": 0.0, "sat": 1.0, "bright": 40} | saved)
        self.app.Link = lambda *a: Link(*a, port=fake.port)
        make = lambda *a, **k: Engine(*a, screen=FakeScreen, bulb=lambda ip: Bulb(ip, fake.port),  # noqa: E731
                                      check=lambda ip: True, find=lambda: [], **k)
        self.bridge = b = self.app.Bridge(lambda: [LAPTOP], make)
        b.begin()
        self.until(lambda: b.linkState == "connected" and b.lampKnown)
        return b

    def until(self, test, seconds=6):
        end = time.monotonic() + seconds
        while time.monotonic() < end and not test():
            self.qt.processEvents()
            time.sleep(0.01)
        self.assertTrue(test())

    def run_on(self, fake, **saved):
        b = self.open(fake, **saved)
        b.toggle()
        self.until(lambda: b.state == "on" and fake.state["bright"] == ("40" if b.manual else fake.state["bright"])
                   and fake.state["color_mode"] == "1")
        self.wait(1.2)
        return b

    def wait(self, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.qt.processEvents()
            time.sleep(0.01)

    def test_change_from_another_app_moves_the_sliders_and_stays(self):
        fake = FakeBulb()
        b = self.run_on(fake)
        self.assertEqual(int(fake.state["rgb"]), 0xFF0000)
        n = len(fake.streamed)
        fake.apply("set_rgb", [0x0000FF])
        fake.apply("set_bright", [77])
        self.until(lambda: b.bright == 77)
        self.assertAlmostEqual(b.hue, 2 / 3, delta=0.01)
        self.wait(1.5)
        self.assertEqual((len(fake.streamed), fake.state["rgb"], fake.state["bright"]), (n, str(0x0000FF), "77"))
        b.hue = 1 / 3  # sonra yine uygulamadan değiştirilebilmeli
        self.until(lambda: fake.state["rgb"] == str(0x00FF00))
        self.assertEqual(settings.load()["bright"], 77)

    def test_white_from_another_app_moves_to_the_white_page_and_stays(self):
        fake = FakeBulb()
        b = self.run_on(fake)
        n = len(fake.streamed)
        fake.apply("set_ct_abx", [2700])
        self.until(lambda: b.white)
        self.assertEqual(self.app.kelvin_of(b.cool), 2700)
        self.wait(1.5)
        self.assertEqual(len(fake.streamed), n)  # kendi verdiği beyaz ona geri yollanmaz
        b.bright = 15
        self.until(lambda: fake.state["bright"] == "15")
        self.wait(1.5)
        self.assertEqual((fake.state["color_mode"], fake.state["ct"], b.bright, b.white), ("2", "2700", 15, True))
        fake.apply("set_rgb", [0x0000FF])  # Yeelight'ta yeniden renge geçildi
        self.until(lambda: not b.white)
        self.assertAlmostEqual(b.hue, 2 / 3, delta=0.01)
        fake.apply("set_ct_abx", [2700])  # ve aynı beyaza geri dönüldü
        self.until(lambda: b.white)

    def test_own_white_uses_the_real_white_light(self):
        fake = FakeBulb()
        b = self.run_on(fake)
        b.white = True
        self.until(lambda: fake.state["color_mode"] == "2" and fake.state["ct"] == str(self.app.kelvin_of(0.5)))
        for cool, kelvin in ((0.0, "1700"), (1.0, "6500")):
            b.cool = cool
            self.until(lambda: fake.state["ct"] == kelvin)  # noqa: B023
        n = len(fake.streamed)
        for i in range(30):  # sürüklerken renkli ışığa geri düşmez
            b.cool, b.bright = 1 - i / 60, 40 + i
            self.wait(0.03)
        self.wait(1.6)
        self.assertEqual({m for m, _ in fake.streamed[n:]}, {"set_ct_abx", "set_bright"})
        self.assertEqual((fake.state["ct"], fake.state["bright"], b.white), (str(self.app.kelvin_of(b.cool)), "69", True))
        b.toggleLamp()
        self.until(lambda: fake.state["power"] == "off")
        self.wait(0.4)
        fake.state.update(ct="5000", color_mode="1")
        b.toggleLamp()  # yeniden yanınca aynı beyaz
        self.until(lambda: fake.state["color_mode"] == "2" and fake.state["ct"] == str(self.app.kelvin_of(b.cool)))
        self.assertEqual((settings.load()["white"], round(settings.load()["cool"], 3)), (True, round(1 - 29 / 60, 3)))
        b.white = False
        self.until(lambda: fake.state["color_mode"] == "1" and fake.state["rgb"] == str(0xFF0000))
        b.white = True
        self.until(lambda: fake.state["color_mode"] == "2")
        b.manual = False  # ekrana dönünce renkli ışık
        self.until(lambda: fake.state["rgb"] == str(0x00FF00) and fake.state["color_mode"] == "1")

    def test_starting_in_white_sends_no_color_first(self):
        fake = FakeBulb()
        b = self.open(fake, white=True, cool=0.2)
        b.toggle()
        self.until(lambda: fake.state["bright"] == "40" and fake.state["ct"] == str(self.app.kelvin_of(0.2)))
        self.wait(1.2)
        self.assertNotIn("set_rgb", [m for m, _ in fake.streamed])
        fake.power_cut()
        self.until(lambda: fake.state["ct"] == str(self.app.kelvin_of(0.2)) and fake.state["bright"] == "40", 10)

    def test_own_edits_are_not_mistaken_for_another_app(self):
        fake = FakeBulb()
        b = self.run_on(fake)
        for i in range(60):
            b.hue, b.bright = 0.2 + i / 200, 20 + i
            self.wait(0.05)
        self.wait(1.6)
        self.assertEqual((round(b.hue, 3), b.bright, fake.state["bright"]), (0.495, 79, "79"))

    def test_lamp_off_and_on_returns_to_the_same_light(self):
        for ends in (False, True):
            for manual in (True, False):
                with self.subTest(off_ends_music=ends, manual=manual):
                    fake = FakeBulb(off_ends_music=ends)
                    b = self.run_on(fake, manual=manual)
                    want = "16711680" if manual else str(0x00FF00)
                    b.toggleLamp()
                    self.until(lambda: fake.state["power"] == "off")
                    self.assertTrue(b.dark)
                    self.wait(1.5)
                    self.assertEqual((fake.state["power"], b.state, b.lampOn), ("off", "on", False))
                    fake.state["rgb"] = "1"
                    b.press()  # halkaya tıklamak da yakar
                    self.until(lambda: fake.state["power"] == "on" and fake.state["rgb"] == want)
                    self.assertFalse(b.dark)
                    b.toggleLamp()
                    self.until(lambda: fake.state["power"] == "off")
                    b.toggle()  # kapalıyken durdurunca kapalı kalır
                    self.until(lambda: b.state == "off")
                    self.wait(0.2)
                    self.assertEqual(fake.state["power"], "off")
                    b.link.shut()

    def test_lamp_can_be_switched_without_starting(self):
        fake = FakeBulb()
        b = self.open(fake)
        b.toggleLamp()
        self.until(lambda: fake.state["power"] == "off")
        self.wait(1.5)
        self.assertFalse(b.lampOn)
        b.toggleLamp()
        self.until(lambda: fake.state["power"] == "on")
        self.assertEqual((b.state, fake.state["color_mode"]), ("off", "2"))

    def test_switched_off_from_another_app_is_noticed(self):
        fake = FakeBulb()
        b = self.run_on(fake, manual=False)
        fake.apply("set_power", ["off"])
        self.until(lambda: b.dark)
        fake.apply("set_power", ["on"])
        self.until(lambda: not b.dark)

    def test_power_cut_brings_our_color_back(self):
        fake = FakeBulb()
        b = self.run_on(fake)
        fake.power_cut()
        self.until(lambda: fake.state["color_mode"] == "1" and fake.state["bright"] == "40", 10)
        self.wait(1.5)
        self.assertEqual((fake.state["rgb"], b.bright, b.sat), (str(0xFF0000), 40, 1.0))

    def test_disconnect_and_connect(self):
        fake = FakeBulb()
        b = self.run_on(fake)
        b.toggleLink()
        self.until(lambda: b.linkState == "closed" and b.state == "off")
        self.assertEqual((fake.state["color_mode"], fake.state["bright"], b.lampKnown), ("2", "29", False))
        self.wait(0.8)
        self.assertFalse(settings.load()["linked"])
        b.toggleLink()
        self.until(lambda: b.linkState == "connected" and b.lampKnown)

    def test_choose_another_lamp_while_running(self):
        first = FakeBulb()
        second = FakeBulb(ip="127.0.0.2", port=first.port)
        b = self.run_on(first)
        self.app.find_bulbs = lambda: [Lamp("127.0.0.1", mac="mac-127.0.0.1"), Lamp("127.0.0.2", "Salon", mac="m2"),
                                       Lamp("127.0.0.3", "Beyaz", color=False)]
        b.searchLamps()
        self.until(lambda: len(b.lamps) == 3)
        b.chooseLamp(2)
        self.assertEqual(b.lampIp, "127.0.0.1")  # renksiz ampul seçilmez
        b.chooseLamp(1)
        self.until(lambda: second.state["rgb"] == str(0xFF0000) and b.state == "on" and b.linkState == "connected")
        self.assertEqual((first.state["color_mode"], first.state["bright"]), ("2", "29"))
        self.wait(0.8)
        s = settings.load()
        self.assertEqual((s["ip"], s["mac"], s["name"]), ("127.0.0.2", "m2", "Salon"))

    def test_lamp_with_a_new_address_is_found_again(self):
        fake = FakeBulb(ip="127.0.0.2")
        self.app.find_bulbs = lambda: [Lamp("127.0.0.9", mac="başka"), Lamp("127.0.0.2", mac="m2")]
        settings.save(settings.DEFAULTS)
        with socket.create_server(("127.0.0.1", 0)) as s:
            s.getsockname()
        self.app.Link = lambda *a: Link(*a, port=fake.port)
        settings.save(settings.DEFAULTS | {"ip": "127.0.0.1", "mac": "m2"})
        self.bridge = b = self.app.Bridge(lambda: [LAPTOP], lambda *a, **k: Engine(*a, find=lambda: [], check=lambda ip: True, **k))
        b.begin()
        self.until(lambda: b.linkState == "connected", 10)
        self.assertEqual(b.lampIp, "127.0.0.2")

    # --- ilk açılış ---
    def first_open(self, fake, found=(), engine=Engine, **saved):
        """Yeni kurulmuş uygulama; found: ev ağında bulunanlar, aramadan önce değiştirilebilir."""
        settings.save(settings.DEFAULTS | {"manual": True, "hue": 0.0, "sat": 1.0, "bright": 40} | saved)
        self.found, self.searches = list(found), 0

        def find():
            self.searches += 1
            return list(self.found)
        self.app.find_bulbs = find
        self.app.Link = lambda *a: Link(*a, port=fake.port)
        make = lambda *a, **k: engine(*a, screen=FakeScreen, bulb=lambda ip: Bulb(ip, fake.port),  # noqa: E731
                                      check=lambda ip: True, find=find, **k)
        self.bridge = b = self.app.Bridge(lambda: [LAPTOP], make)
        self.steps = [b.step]
        b.stepChanged.connect(lambda: self.steps.append(b.step))
        b.begin()
        return b

    def test_first_open_greets_finds_the_lamp_and_really_connects(self):
        fake = FakeBulb()
        b = self.first_open(fake, [Lamp("127.0.0.1", mac="m1"), Lamp("127.0.0.3", "Beyaz", color=False)])
        self.wait(0.5)
        self.assertEqual((b.step, b.state, fake.state["color_mode"]), ("hello", "off", "2"))  # tıklanana kadar lambaya dokunma
        b.stepOn()
        self.until(lambda: b.step == "done" and fake.state["rgb"] == str(0xFF0000))
        self.assertEqual(settings.load()["welcomed"], "")  # son adım bitmeden kapatılırsa yine gelsin
        self.until(lambda: b.step == "")
        self.assertEqual((b.state, self.steps, bool(settings.load()["welcomed"])), ("on", ["hello", "connect", "done", ""], True))
        self.assertEqual(self.app.Bridge(lambda: [LAPTOP], lambda *a, **k: Engine(*a, **k)).step, "")

    def test_first_open_searches_twice_then_lets_you_retry(self):
        fake = FakeBulb()
        b = self.first_open(fake)
        self.until(lambda: not b.searching)
        b.stepOn()
        self.assertEqual(b.step, "search")
        self.until(lambda: b.step == "fail")
        self.assertEqual((self.searches, b.stepNote, b.state), (3, self.app.NO_LAMP, "off"))
        self.found = [Lamp("127.0.0.1", mac="m1")]  # LAN Kontrolü açıldı
        b.stepOn()
        self.until(lambda: b.step == "done")
        b.stepOn()  # beklemeden tıklanabilir
        self.assertEqual((b.step, b.state), ("", "on"))
        self.wait(3.4)
        self.assertEqual(self.steps[-1], "")

    def test_first_open_asks_which_lamp(self):
        first = FakeBulb()
        second = FakeBulb(ip="127.0.0.2", port=first.port)
        b = self.first_open(first, [Lamp("127.0.0.1", mac="m1"), Lamp("127.0.0.2", "Salon", mac="m2")])
        self.until(lambda: len(b.lamps) == 2)
        self.assertEqual(b.lampIp, "")
        b.stepOn()
        self.until(lambda: b.step == "choose")
        b.chooseLamp(1)
        self.until(lambda: b.step == "done" and second.state["rgb"] == str(0xFF0000))
        self.assertEqual((first.state["color_mode"], b.lampIp), ("2", "127.0.0.2"))

    def test_first_open_tells_why_it_could_not_connect(self):
        fake, blocked = FakeBulb(), [True]

        class Walled(Bulb):  # güvenlik duvarı: ampul geri bağlanamıyor
            def connect_music(self, *a, **k):
                if blocked[0]:
                    raise ConnectionError("Ampul bulundu ama bağlanamadı. Windows güvenlik duvarında Lumune için izin ver.")
                super().connect_music(*a, **k)

        def engine(*a, **k):
            return Engine(*a, **k | {"bulb": lambda ip: Walled(ip, fake.port)})
        b = self.first_open(fake, [Lamp("127.0.0.1", mac="m1")], engine)
        self.until(lambda: b.linkState == "connected")
        b.stepOn()
        self.until(lambda: b.step == "fail")
        self.assertIn("güvenlik duvarında", b.stepNote)
        blocked[0] = False
        b.stepOn()
        self.until(lambda: b.step == "done")

    def test_first_open_can_be_skipped(self):
        b = self.first_open(FakeBulb(), [Lamp("127.0.0.3", "Beyaz", color=False)])
        b.stepOn()
        self.until(lambda: b.step == "fail")
        self.assertIn("renk değiştiremiyor", b.stepNote)
        b.finishSteps()
        self.assertEqual((b.step, b.state, bool(settings.load()["welcomed"])), ("", "off", True))

    def test_every_new_install_greets_again_but_updates_do_not(self):
        fake, real = FakeBulb(), self.app.install_id
        self.addCleanup(setattr, self.app, "install_id", real)
        open_ = lambda: self.app.Bridge(lambda: [LAPTOP], lambda *a, **k: Engine(*a, **k))  # noqa: E731
        self.app.install_id = lambda: "20261226170000"
        b = self.first_open(fake, welcomed="20261201090000", ip="127.0.0.1")  # ayarlar önceki kurulumdan kalmış
        self.assertEqual(b.step, "hello")
        b.finishSteps()
        self.assertEqual(open_().step, "")  # güncelleme damgayı değiştirmez
        self.app.install_id = lambda: ""
        self.assertEqual(open_().step, "")  # kurulmamış kopya
        self.app.install_id = lambda: "20270101120000"
        self.assertEqual(open_().step, "hello")

    def test_install_stamp_is_read_next_to_the_program(self):
        app, dir_ = self.app, Path(self.dir.name)
        old = app.FROZEN, sys.executable
        self.bridge = app.Bridge(lambda: [LAPTOP], lambda *a, **k: Engine(*a, **k))
        try:
            self.assertEqual(app.install_id(), "")
            app.FROZEN, sys.executable = True, str(dir_ / "Lumune.exe")
            self.assertEqual(app.install_id(), "")
            (dir_ / "installed").write_bytes(b"20261226170000")
            self.assertEqual(app.install_id(), "20261226170000")
        finally:
            app.FROZEN, sys.executable = old

    def test_uninstaller_can_ask_the_running_app_to_quit(self):
        name, heard = f"Lumune-deneme-{os.getpid()}", []
        self.bridge = b = self.app.Bridge(lambda: [LAPTOP], lambda *a, **k: Engine(*a, **k))
        b.quitRequested.connect(lambda: heard.append("quit"))
        b.windowRequested.connect(lambda: heard.append("show"))
        self.assertFalse(self.app.already_running(name, b"quit"))
        server = self.app.QLocalServer()
        server.newConnection.connect(lambda: self.app.answer(server, b))
        self.assertTrue(server.listen(name))
        for request, expected in ((b"quit", ["quit"]), (b"show", ["quit", "show"])):
            code = f"import sys, app; sys.exit(not app.already_running({name!r}, {request!r}))"
            other = subprocess.Popen([sys.executable, "-B", "-c", code], cwd=Path(self.app.__file__).parent)  # gerçekteki gibi ayrı program
            self.until(lambda: heard == expected and other.poll() is not None)  # noqa: B023
            self.assertEqual(other.returncode, 0)
        server.close()

    def test_television_can_be_plugged_chosen_unplugged_and_plugged_again(self):
        plugged, seen = [LAPTOP], []
        self.bridge = b = self.app.Bridge(lambda: list(plugged), lambda *a, **k: Engine(*a, **k))
        b.screensChanged.connect(lambda: seen.append((list(b.screens), b.screen)))
        b.refreshScreens()  # değişen yok: arayüz boşuna tazelenmez
        self.assertEqual((b.screens, b.screen, b.engine.display, seen), (["Dizüstü ekranı"], 0, LAPTOP.id, []))
        plugged.append(TV)
        b.refreshScreens()
        self.assertEqual((seen[-1], b.engine.display), ((["Dizüstü ekranı", "SAMSUNG TV"], 0), LAPTOP.id))  # takılması seçimi değiştirmez
        b.screen = 1
        self.assertEqual((b.screen, b.engine.display), (1, TV.id))
        plugged.remove(TV)
        b.refreshScreens()
        self.assertEqual((seen[-1], b.engine.display), ((["Dizüstü ekranı"], 0), LAPTOP.id))
        b.save()
        self.assertEqual(settings.load()["screen"], TV.id)  # seçim unutulmaz
        plugged.insert(0, TV)
        b.refreshScreens()
        self.assertEqual((b.screens[b.screen], b.engine.display), ("SAMSUNG TV", TV.id))
        b.screen = 7
        self.assertEqual(b.screen, 0)
        plugged[:] = [LAPTOP, Display(("x",), "", "p", 1920, 0, False)]
        b.refreshScreens()
        b.language = "en"
        self.assertEqual(seen[-1][0], ["Laptop screen", "Screen 2"])
        b.language = "tr"

    def test_tray_menu_switches_between_screen_and_own_color(self):
        fake = FakeBulb()
        b = self.run_on(fake)
        tray = self.app.Tray(b, None)
        marks = lambda: (tray.screen.isChecked(), tray.own.isChecked())  # noqa: E731
        self.assertEqual((marks(), fake.state["rgb"]), ((False, True), "16711680"))
        tray.screen.trigger()
        self.until(lambda: fake.state["rgb"] == str(0x00FF00))  # ekran yeşil
        self.assertEqual((marks(), b.manual), ((True, False), False))
        tray.hold.trigger()
        self.assertTrue(b.held)
        tray.screen.trigger()  # zaten işaretliyken: sabit rengi bırakır
        self.assertEqual((marks(), b.held, b.manual), ((True, False), False, False))
        tray.own.trigger()
        self.until(lambda: fake.state["rgb"] == "16711680")
        self.assertEqual((marks(), b.manual, settings.load()["ip"]), ((False, True), True, fake.ip))
        b.manual = False  # pencereden değişince menü de uyar
        self.assertEqual(marks(), (True, False))
        b.language = "tr"
        b.language = "en"
        self.assertEqual((b.language, tray.screen.text(), tray.quit.text(), tray.icon.toolTip()),
                         ("en", "Follow the screen", "Quit", "Lumune, following your screen"))
        b.language = "tr"
        self.assertEqual((b.language, tray.screen.text(), b.saved["lang"]), ("tr", "Ekranı izle", "tr"))
        b.toggle()
        self.until(lambda: b.state == "off")
        tray.own.trigger()  # Lumune dururken yalnız seçim değişir, lambaya komut gitmez
        self.assertEqual((marks(), b.manual, b.state), ((False, True), True, "off"))
        tray.icon.hide()

    def test_describe_and_pick(self):
        from engine import pick_lamp
        fake, white = FakeBulb(name="Oda"), FakeBulb(rgb="")
        self.assertEqual((describe("127.0.0.1", fake.port).title, describe("127.0.0.1", fake.port).color), ("Oda", True))
        self.assertFalse(describe("127.0.0.1", white.port).color)
        lamps = [Lamp("1", color=False, mac="a"), Lamp("2", mac="b"), Lamp("3", mac="c")]
        self.assertEqual((pick_lamp(lamps).ip, pick_lamp(lamps, "c").ip), ("2", "3"))
        self.assertRaises(ConnectionError, pick_lamp, lamps, "z")
        self.assertRaises(ConnectionError, pick_lamp, [])
        self.bridge = self.app.Bridge(lambda: [LAPTOP])


if __name__ == "__main__":
    unittest.main()
