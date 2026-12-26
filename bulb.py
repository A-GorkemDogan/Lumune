"""Yeelight ampulü yerel ağdan bulma, ışığını gönderme ve dışarıdan değiştirilince haber alma."""
import asyncio
import ctypes
import ipaddress
import json
import socket
import struct
import threading
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

import flow

PORT = 55443
PROPS = ("power", "bright", "color_mode", "ct", "rgb", "hue", "sat")
FLOWS = ("flowing", "flow_params")
ALL = (*PROPS, *FLOWS, "music_on")
LONGEST = 65536  # tek mesaj en çok bu kadar bayt: bozuk bir aygıt belleği dolduramasın


HOME = tuple(map(ipaddress.IPv4Network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "169.254.0.0/16", "127.0.0.0/8")))


def at_home(ip):
    """Ev ağının adresi mi? Lumune bunların dışına hiç bağlanmaz: internete ne bir şey sorar ne yollar."""
    try:
        return any(ipaddress.IPv4Address(ip) in network for network in HOME)
    except ValueError:
        return False


class _Control:
    """Ampulün normal (dakikada ~60 komut sınırlı) kontrol bağlantısı."""

    def __init__(self, ip, port=PORT, on_props=None):
        if not at_home(ip):
            raise ConnectionError("Bu adres ev ağında değil.")
        self.sock = socket.create_connection((ip, port), 3)
        self.on_props = on_props  # ampulün kendiliğinden bildirdiği değişiklikler
        self.buf = b""
        self.next_id = 0

    def send(self, method, *params):
        self.next_id += 1
        self.sock.sendall(_encode(self.next_id, method, params))
        return self.next_id

    def _next(self, end):
        """Sıradaki mesaj; süre dolduysa None."""
        while b"\r\n" not in self.buf:
            left = end - time.monotonic()
            if left <= 0:
                return None
            self.sock.settimeout(left)
            try:
                data = self.sock.recv(4096)
            except TimeoutError:
                return None
            if not data:
                raise ConnectionError("ampul bağlantıyı kapattı")
            self.buf += data
            if len(self.buf) > LONGEST:
                raise ConnectionError("anlaşılmayan cevap")
        line, self.buf = self.buf.split(b"\r\n", 1)
        try:
            msg = json.loads(line)
        except RecursionError:
            msg = None
        if not isinstance(msg, dict):  # 55443'ü dinleyen her aygıt Yeelight değildir
            raise ValueError("anlaşılmayan cevap")
        if msg.get("method") == "props" and self.on_props and isinstance(msg.get("params"), dict):
            self.on_props(msg["params"])
        return msg

    def call(self, method, *params, timeout=3):
        want = self.send(method, *params)
        end = time.monotonic() + timeout
        while (msg := self._next(end)) is not None:
            if msg.get("id") == want:
                return msg.get("result", msg.get("error"))
        raise TimeoutError(f"{method}: ampul cevap vermedi")

    def listen(self, seconds):
        """Bu süre boyunca gelenleri okur; emirlere verilen cevapları döndürür."""
        end, answers = time.monotonic() + seconds, []
        while (msg := self._next(end)) is not None:
            if isinstance(msg.get("id"), int):
                answers.append(msg)
        return answers

    def ask(self, names=PROPS, timeout=3):
        """Lambanın şu anki hâli; soruyu geri çevirdiyse None."""
        values = self.call("get_prop", *names, timeout=timeout)
        if isinstance(values, dict):
            return None
        if not isinstance(values, list) or len(values) < len(names):
            raise ConnectionError("Ampul beklenmeyen bir cevap verdi. Elektriğini kesip aç, yeniden dene.")
        return dict(zip(names, map(str, values)))

    def close(self):
        self.sock.close()


def _encode(msg_id, method, params):
    return (json.dumps({"id": msg_id, "method": method, "params": list(params)}) + "\r\n").encode()


def look_of(props):
    """Lambanın ışığı kısaca: "1:16711680:40" (kip, renk ya da beyaz, parlaklık) ya da "f:" ve akışın dizisi. Anlaşılmıyorsa boş."""
    if props.get("flowing") == "1" and props.get("flow_params"):
        return "f:" + props["flow_params"]
    mode, bright = props.get("color_mode"), props.get("bright")
    value = {"1": props.get("rgb"), "2": props.get("ct"), "3": f"{props.get('hue')},{props.get('sat')}"}.get(mode)
    return f"{mode}:{value}:{bright}" if value and bright else ""


class Walled(ConnectionError):
    """Lamba bilgisayara geri bağlanamıyor."""

    def __init__(self):
        super().__init__("Ampul bulundu ama bağlanamadı. Windows güvenlik duvarında Lumune için izin ver.")


class Pace:
    """Dakikada 60 emir sınırı için ağırdan alma: önce sık, sınıra yaklaştıkça seyrek."""
    MOST = 56  # son birkaç hak kip değiştirmeye kalır

    def __init__(self):
        self.times, self.rest_until = deque(), 0.0

    def used(self, now):
        self.times.append(now)

    def gap(self, now):
        while self.times and now - self.times[0] >= 60:
            self.times.popleft()
        return 0.2 + 0.063 * max(len(self.times) - 16, 0)

    def ready(self, now, hurry):
        gap = self.gap(now)
        if len(self.times) >= self.MOST or now < self.rest_until:
            return False
        return not self.times or now - self.times[-1] >= (0.12 if hurry else gap) - 0.02  # motor 0,05 saniyede bir sorar


class Bulb:
    """Işığı yollayan bağlantı. İki yolu var:

    show(): ekran izlenirken Music Mode, saniyede 20 renk. Lamba bu sırada değişenleri öbür uygulamalara söylemez.
    rest(): kendi rengimiz yanarken sıradan bağlantı, dakikada 60 emir. Telefondaki Lumune her değişikliği anında duyar.
    """

    def __init__(self, ip, port=PORT):
        self.ip, self.port = ip, port
        self.control = self.music = self.saved = None
        self.calm = False  # son istenen yol rest() mi
        self.msg_id = 0
        self.last_rgb = self.last_ct = self.last_bright = self.last_flow = None
        self.sent_at = 0.0
        self.dropped = False  # lamba yeniden başlamış: bağlantı ve renk baştan yollansın
        self._door, self._knocked, self._knocks = None, 0.0, 0  # lambanın geri bağlanacağı kapı
        self._streamed = deque(maxlen=100)  # Music Mode'da az önce yollananlar
        self._pace, self._waiting = Pace(), {}  # cevabı beklenen emirler ve ne zaman yollandıkları
        self._wish, self._since, self._turn = None, 0.0, False
        self._played, self._quick = None, False  # lambadaki akış ve ilk adımının kısaltılmış olup olmadığı

    def start(self, cancel=None, calm=False):
        """Şu anki durumu sakla, gerekiyorsa ampulü aç, ekran izlenecekse Music Mode'a geç."""
        self.calm = calm
        self.control = _Control(self.ip, self.port)
        self.saved = self.control.ask((*PROPS, *FLOWS))
        if self.saved is None:
            raise ConnectionError("Ampul beklenmeyen bir cevap verdi. Elektriğini kesip aç, yeniden dene.")
        if self.saved["power"] != "on":
            self.control.call("set_power", "on", "smooth", 300)
        if not calm:
            self.connect_music(cancel=cancel)

    def reconnect(self, cancel=None):
        if not self.calm:
            return self.connect_music(cancel=cancel)
        lost = self.dropped or self._waiting  # son renk lambaya varmamış olabilir
        self._close_sockets()
        self.control = _Control(self.ip, self.port)
        self._pace, self.dropped = Pace(), False
        if lost:
            self.forget()

    def forget(self):
        """Lambanın ne gösterdiği artık bilinmiyor: renk baştan yollansın."""
        self.last_rgb = self.last_ct = self.last_bright = self.last_flow = None

    # --- ekran izlenirken: Music Mode ---
    def connect_music(self, attempts=5, wait=6, cancel=None):
        self._close_sockets()
        self.control = _Control(self.ip, self.port)
        self._pace = Pace()
        self._open_door(0.25)
        for _ in range(attempts):
            self._knock()  # cevap bazen gecikiyor; asıl kanıt ampulün geri bağlanması
            end = time.monotonic() + wait
            while time.monotonic() < end:
                if cancel is not None and cancel():
                    raise ConnectionAbortedError("durduruldu")
                if self._answered():
                    return
        raise Walled

    def _open_door(self, patience):
        self._door = socket.create_server((self.control.sock.getsockname()[0], 0))
        self._door.settimeout(patience)
        self._knocks = 0

    def _knock(self):
        now = time.monotonic()
        self.control.send("set_music", 1, *self._door.getsockname())
        self._pace.used(now)
        self._knocked, self._knocks = now, self._knocks + 1

    def _answered(self):
        """Lamba geri bağlandıysa Music Mode başlar."""
        try:
            conn, addr = self._door.accept()
        except (TimeoutError, BlockingIOError):
            return False
        if addr[0] != self.ip:
            conn.close()
            return False
        conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        conn.settimeout(3)
        self._shut_door()
        self.music, self.sent_at, self.dropped = conn, 0.0, False
        self._streamed.clear()
        self._waiting.clear()
        self.forget()
        return True

    def _shut_door(self):
        if self._door is not None:
            self._door.close()
            self._door = None

    def show(self, rgb, bright, ms=100, keep=True):
        """rgb: 0-255 üçlüsü, bright: 1-100. Yalnızca değişeni gönderir.

        Sıradan bağlantıdan gelindiyse Music Mode açılana dek ışık ağır yoldan akmayı sürdürür, beklenmez.
        keep: renk sabitken de arada bir yoklar; elektriği kesilip gelen ampul ancak öyle fark edilir.
        """
        self.calm = False
        if self.dropped:
            raise ConnectionError("ampul bağlantıyı kapattı")
        if self.music is None:
            if self._door is None:
                self._open_door(0)
                self._knock()
            if not self._answered():
                if time.monotonic() - self._knocked > 6:
                    if self._knocks == 3:
                        self._shut_door()
                        raise Walled
                    self._knock()
                return self._tell(rgb, bright, 0)
        if self._closed():
            raise ConnectionError("ampul bağlantıyı kapattı")
        value = rgb[0] << 16 | rgb[1] << 8 | rgb[2]
        if value and value != self.last_rgb:
            self._stream("set_rgb", value, "smooth", ms)
            self.last_rgb, self.last_ct = value, None
        if bright != self.last_bright or keep and time.monotonic() - self.sent_at > 5:
            self._stream("set_bright", bright, "smooth", ms)
            self.last_bright = bright

    def _closed(self):
        try:
            self.music.setblocking(False)
            return self.music.recv(4096) == b""
        except BlockingIOError:
            return False
        except OSError:
            return True
        finally:
            self.music.settimeout(3)

    def _stream(self, method, *params):
        self.msg_id += 1
        self.music.sendall(_encode(self.msg_id, method, params))
        self.sent_at = time.monotonic()
        self._streamed.append((method, params[0]))

    def overruled(self):
        """Music Mode kesildi: başka bir uygulama lambaya kendi ışığını mı verdi, yoksa yalnızca bağlantı mı koptu?

        Öyleyse lambanın yeni hâli döner ve sıradan bağlantıya geçilir.
        """
        if self.music is None or self.dropped or self.last_rgb is None and self.last_bright is None:
            return None  # sonuncusu: bu bağlantıdan daha bir şey yollamadık, karşılaştıracak bir şey yok
        ours = {*self._streamed, ("set_rgb", self.last_rgb), ("set_bright", self.last_bright)}
        try:
            for wait in (0.25, 0.4):  # önce Music Mode'u bitirir, rengini hemen ardından yollar
                time.sleep(wait)
                now = self.control.ask(ALL, timeout=1)
                if not now or now["power"] != "on" or now["music_on"] != "0":
                    return None
                if now["color_mode"] != "1" or now["flowing"] == "1" or not {("set_rgb", int(now["rgb"])), ("set_bright", int(now["bright"]))} <= ours:
                    self.music.close()
                    self.music, self.calm, self.sent_at = None, True, 0.0
                    return now
        except (OSError, ValueError):
            pass
        return None

    # --- kendi rengimiz yanarken: sıradan bağlantı ---
    def rest(self, rgb, bright, kelvin=0):
        """kelvin: verilirse rgb yerine ampulün kendi beyaz ışığı yanar, 1700 (mum) - 6500 (soğuk)."""
        self._slow_down()
        self._tell(rgb, bright, kelvin)

    def _slow_down(self):
        self.calm = True
        if self.dropped:
            raise ConnectionError("ampul bağlantıyı kapattı")
        if self.music is not None or self._door is not None:
            self.control.send("set_music", 0)
            self._pace.used(time.monotonic())
            for s in (self.music, self._door):
                if s is not None:
                    s.close()
            self.music = self._door = None
            self.forget()  # yoldaki son renk varmamış olabilir

    def play(self, wish, place):
        """wish: istenen Flow. Lamba onu kendi başına sürdürür; yalnızca değişince yollanır.

        place: ışığın şu anki yeri, oradan sürsün. Yeni yollandıysa lambaya verilen adımlar döner.
        """
        self._slow_down()
        now, still = self._hear(wish)
        if self.last_flow is None or wish != self._played:
            quick = True  # önce sonucu hemen göster
        elif self._quick and now - self._since > 1.2:
            quick = False  # ayar bitti: ilk adımı kısaltılmamış hâliyle sürsün
        else:
            return None
        if not self._pace.ready(now, still):
            return None
        steps = wish.steps(place, quick)
        params = flow.encode(steps)
        count, action, expression = params.split(",", 2)
        self._send(now, "start_cf", int(count), int(action), expression)
        self.forget()
        self._played, self._quick, self.last_flow = wish, quick, params[:flow.ROOM]
        return steps

    def _hear(self, wish):
        """Lambanın cevaplarını okur -> (şu an, istek bir süredir aynı mı): sürükleme bittiyse son hâli bekletmeden gitsin."""
        for msg in self.control.listen(0.001):
            if self._waiting.pop(msg["id"], None) and "error" in msg:
                self._pace.rest_until = time.monotonic() + 2
                self.forget()
        now = time.monotonic()
        if self._waiting and now - min(self._waiting.values()) > 4:
            raise ConnectionError("ampul cevap vermedi")
        if wish != self._wish:
            self._wish, self._since = wish, now
        return now, now - self._since > 0.08

    def _send(self, now, *order):
        self._waiting[self.control.send(*order)] = now
        self._pace.used(now)
        self.sent_at = time.monotonic()

    def _tell(self, rgb, bright, kelvin):
        """Yalnızca en son istenen hâl gider; aradaki geçişi lamba yumuşatır."""
        now, still = self._hear((rgb, bright, kelvin))
        value = rgb[0] << 16 | rgb[1] << 8 | rgb[2]
        color = kelvin != self.last_ct if kelvin else value and value != self.last_rgb
        light = bright != self.last_bright
        if not (color or light) or not self._pace.ready(now, still):
            return
        ms = 300 if still else round(self._pace.gap(now) * 1000) + 120
        self._turn = bool(color and not (self._turn and light))  # ikisi birden değişiyorsa sırayla
        if not self._turn:
            order, self.last_bright = ("set_bright", bright), bright
        elif kelvin:
            order, self.last_ct, self.last_rgb = ("set_ct_abx", kelvin), kelvin, None
        else:
            order, self.last_rgb, self.last_ct = ("set_rgb", value), value, None
        self._send(now, *order, "smooth", ms)
        self.last_flow = None

    def assume(self, rgb, bright, kelvin=0):
        """Lamba dışarıdan bu hâle getirildi: aynısı geri yollanmaz, durunca da bu ışığa dönülür."""
        value = rgb[0] << 16 | rgb[1] << 8 | rgb[2]
        self.last_ct, self.last_rgb, self.last_bright, self.last_flow = kelvin or None, None if kelvin else value, bright, None
        light = {"power": "on", "bright": str(bright), "color_mode": "2" if kelvin else "1",
                 "ct": str(kelvin), "rgb": str(value), "hue": "0", "sat": "0"}
        if look_of(light) != look_of(self.saved):
            self.saved = light

    def assume_flow(self, wish, params):
        """Akışı başkası başlattı: olduğu gibi sürsün, durunca da ona dönülsün."""
        self.forget()
        self._wish = self._played = wish
        self._quick, self.last_flow = False, params
        if look_of(self.saved) != "f:" + params:
            self.saved = self.saved | {"power": "on", "flowing": "1", "flow_params": params}

    def restore(self):
        """Ampulü start() öncesindeki renk, parlaklık ve açık/kapalı durumuna döndür."""
        self._close_sockets()
        if self.saved is None:
            return True
        for _ in range(3):
            time.sleep(0.5)
            try:
                control = _Control(self.ip, self.port)
                try:
                    s = self.saved
                    if s["color_mode"] == "2":
                        control.call("set_ct_abx", int(s["ct"]), "sudden", 0)
                    elif s["color_mode"] == "3":
                        control.call("set_hsv", int(s["hue"]), int(s["sat"]), "sudden", 0)
                    else:
                        control.call("set_rgb", int(s["rgb"]), "sudden", 0)
                    control.call("set_bright", int(s["bright"]), "sudden", 0)
                    running = flow.whole(s["flow_params"]) if s.get("flowing") == "1" else None
                    if running:
                        control.call("start_cf", *running[:2], ",".join(map(str, running[2:])))
                    self.saved = (control.ask((*PROPS, *FLOWS)) or s) | {"power": s["power"]}  # tam olarak ne bıraktık
                    if s["power"] != "on":
                        control.call("set_power", "off", "smooth", 300)
                finally:
                    control.close()
                return True
            except (OSError, ValueError, TypeError):
                continue
        return False

    def _close_sockets(self):
        for s in (self.music, self.control, self._door):
            if s is not None:
                s.close()
        self.music = self.control = self._door = None
        self._waiting.clear()


@dataclass
class Lamp:
    """Ev ağında bulunan bir ampul."""
    ip: str
    name: str = ""
    model: str = ""
    color: bool = True  # renk değiştirebiliyor mu
    mac: str = ""  # adresi değişse de aynı ampulü tanımak için

    KINDS = (("strip", "Işık şeridi"), ("bslamp", "Gece lambası"), ("ceil", "Tavan lambası"), ("color", "Renkli ampul"))

    @property
    def title(self):
        kind = next((text for key, text in self.KINDS if key in self.model), "")
        return self.name or kind or ("Renkli ampul" if self.color else "Beyaz ampul")


def is_yeelight(ip, port=PORT):
    return describe(ip, port) is not None


def describe(ip, port=PORT):
    """Bu adresteki ampul; Yeelight değilse ya da cevap vermiyorsa None."""
    try:
        control = _Control(ip, port)
    except OSError:
        return None
    try:
        values = control.call("get_prop", "power", "rgb", "name")
    except (OSError, ValueError):
        return None
    finally:
        control.close()
    if not isinstance(values, list) or len(values) < 3 or values[0] not in ("on", "off"):
        return None
    return Lamp(ip, name=" ".join(str(values[2]).split())[:60], color=values[1] != "", mac=mac_of(ip))


def mac_of(ip):
    """Aynı ağdaki aygıtın değişmeyen donanım adresi; öğrenilemezse boş."""
    try:
        address = struct.unpack("I", socket.inet_aton(ip))[0]
        found, size = ctypes.create_string_buffer(8), ctypes.c_ulong(8)
        if ctypes.windll.iphlpapi.SendARP(address, 0, found, ctypes.byref(size)) == 0:
            return found.raw[:size.value].hex()
    except (OSError, AttributeError, struct.error):
        pass
    return ""


def find_bulbs():
    """Ev ağındaki bütün Yeelight ampulleri.

    Kimi ampul Yeelight'ın kendi aramasına (SSDP) cevap vermez, o yüzden ağ (/24) ayrıca port üzerinden taranır.
    """
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.connect(("192.0.2.1", 9))  # paket gitmez; yalnızca hangi ağ kartının kullanıldığını öğrenir
        mine = s.getsockname()[0]
    if not at_home(mine):  # bilgisayar doğrudan internette: komşu adresler ev değil, yabancı bilgisayarlardır
        return []
    with ThreadPoolExecutor(16) as pool:
        answers = pool.submit(_ask_network, mine)
        open_ports = asyncio.run(_scan(mine.rsplit(".", 1)[0]))
        answers = answers.result()
        lamps = [lamp for lamp in pool.map(describe, sorted({*open_ports, *answers}, key=socket.inet_aton)) if lamp]
    for lamp in lamps:
        said = answers.get(lamp.ip, {})
        lamp.model, lamp.name = said.get("model", ""), lamp.name or said.get("name", "")[:60]
        if "support" in said:
            lamp.color = "set_rgb" in said["support"].split()
    return lamps


def _ask_network(mine, seconds=1.5):
    """SSDP: cevap verenlerin {ip: başlıklar} sözlüğü."""
    found, group = {}, ("239.255.255.250", 1982)
    ask = f'M-SEARCH * HTTP/1.1\r\nHOST: {group[0]}:{group[1]}\r\nMAN: "ssdp:discover"\r\nST: wifi_bulb\r\n\r\n'
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.bind((mine, 0))
            s.sendto(ask.encode(), group)
            end = time.monotonic() + seconds
            while (left := end - time.monotonic()) > 0:
                s.settimeout(left)
                data, address = s.recvfrom(4096)
                lines = [line.split(":", 1) for line in data.decode("utf-8", "replace").splitlines() if ":" in line]
                found[address[0]] = {key.strip().lower(): value.strip() for key, value in lines}
    except OSError:  # süre doldu ya da ağ çoklu yayına kapalı
        pass
    return found


async def _scan(prefix):
    gate = asyncio.Semaphore(128)

    async def probe(ip):
        async with gate:
            try:
                _, writer = await asyncio.wait_for(asyncio.open_connection(ip, PORT), 1.5)
            except (OSError, asyncio.TimeoutError):
                return None
            writer.close()
            return ip
    return [ip for ip in await asyncio.gather(*(probe(f"{prefix}.{i}") for i in range(1, 255))) if ip]


class Link:
    """Seçili ampulle sürekli açık duran bağlantı: durumunu izler, lambayı açıp kapatır. Rengi Bulb yollar.

    on_state(durum, gecikme ms): none, closed, connecting, connected, unreachable
    on_props(özellikler, sorulduğu an, kopan bağlantı yeni mi kuruldu)
    İkisi de bu sınıfın iş parçacığından çağrılır.
    """

    def __init__(self, on_state, on_props, port=PORT):
        self.on_state, self.on_props, self.port = on_state, on_props, port
        self.ip, self.wanted, self.interval = "", False, 10
        self._state, self._orders, self._beat = None, [], 0.0
        self._wake, self._quit, self._thread = threading.Event(), False, None

    def open(self, ip):
        self.ip, self.wanted = ip, True
        if self._thread is None:
            self._thread = threading.Thread(target=self._work, name="lumune-link", daemon=True)
            self._thread.start()
        self._wake.set()

    def close(self):
        self.wanted = False
        self._wake.set()

    def power(self, on):
        self._orders.append(("set_power", "on" if on else "off", "smooth", 400))
        self._wake.set()

    def shut(self):
        self._quit = True
        self._wake.set()
        if self._thread is not None:
            self._thread.join(4)

    def _say(self, state, ping=0):
        if (state, ping) != self._state:
            self._state = state, ping
            self.on_state(state, ping)

    def _pause(self, seconds):
        self._wake.wait(seconds)
        self._wake.clear()

    def _work(self):
        control, ip, asked, due, wait_until = None, "", 0.0, 0.0, 0.0
        seen, known = "", {}  # en son sorunsuz konuşulan adres; lambanın bildiğimiz hâli

        def told(new):  # ampul bir şeyin değiştiğini söyledi: yalnızca değişen gelir, durulunca tamamı bir daha sorulur
            nonlocal due
            if known:
                now = time.monotonic()
                known.update((k, str(v)[:flow.ROOM]) for k, v in new.items() if k in ALL and isinstance(v, (str, int)))
                self.on_props(dict(known), now, False)
                due = now + 1.2

        self._beat = time.monotonic()
        while not self._quit:
            now = time.monotonic()
            if now - self._beat > 20:  # bilgisayar uyumuş: lamba bu arada bilerek değiştirilmiş olabilir
                seen = ""
            self._beat = now
            if control is not None and (not self.wanted or ip != self.ip):
                control.close()
                control = None
            if not self.wanted or not self.ip:
                seen = ""
                self._say("closed" if self.ip else "none")
                self._pause(None)
                continue
            fresh = control is None
            try:
                if fresh:
                    if self._state is None or self._state[0] != "unreachable":
                        self._say("connecting")
                    ip = self.ip
                    known.clear()
                    self._orders.clear()
                    control = _Control(ip, self.port, told)
                while self._orders:
                    order = self._orders.pop(0)
                    control.call(*order)
                    known.update(power=order[1])
                    self.on_props({"power": order[1], "done": True}, time.monotonic(), False)
                    due = wait_until = time.monotonic() + 1.2  # lamba yumuşakça sönsün, sonra sor
                now = time.monotonic()
                if now >= wait_until and (not known or now >= min(due, asked + self.interval)):
                    values = control.ask(ALL)
                    asked, due = now, float("inf")
                    if values is None:  # çok sık sormuşuz
                        if not known:
                            raise ValueError("beklenmeyen cevap")
                        wait_until = now + 10
                        continue
                    known.update(values)
                    self._say("connected", max(1, round((time.monotonic() - now) * 1000)))
                    self.on_props(dict(known), now, fresh and seen == ip)
                    seen = ip
                control.listen(0.2)
            except (OSError, ValueError):
                if control is not None:
                    control.close()
                    control = None
                if fresh:  # kurulu bağlantı koptuysa önce hemen yeniden denenir
                    self._say("unreachable")
                    self._pause(4)
        if control is not None:
            control.close()
