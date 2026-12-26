"""Yeelight ampulü yerel ağdan bulma ve Music Mode ile hızlı renk gönderme."""
import asyncio
import ctypes
import ipaddress
import json
import socket
import struct
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

PORT = 55443
PROPS = ("power", "bright", "color_mode", "ct", "rgb", "hue", "sat")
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
        end = time.monotonic() + seconds
        while self._next(end) is not None:
            pass

    def close(self):
        self.sock.close()


def _encode(msg_id, method, params):
    return (json.dumps({"id": msg_id, "method": method, "params": list(params)}) + "\r\n").encode()


class Bulb:
    def __init__(self, ip, port=PORT):
        self.ip, self.port = ip, port
        self.control = self.music = self.saved = None
        self.msg_id = 0
        self.last_rgb = self.last_ct = self.last_bright = None
        self.sent_at = 0.0
        self.dropped = False  # lamba yeniden başlamış: bağlantı ve renk baştan yollansın

    def start(self, cancel=None):
        """Şu anki durumu sakla, gerekiyorsa ampulü aç, Music Mode'a geç."""
        self.control = _Control(self.ip, self.port)
        values = self.control.call("get_prop", *PROPS)
        if not isinstance(values, list) or len(values) < len(PROPS):
            raise ConnectionError("Ampul beklenmeyen bir cevap verdi. Elektriğini kesip aç, yeniden dene.")
        self.saved = dict(zip(PROPS, values))
        if self.saved["power"] != "on":
            self.control.call("set_power", "on", "smooth", 300)
        self.connect_music(cancel=cancel)

    def connect_music(self, attempts=5, wait=6, cancel=None):
        self._close_sockets()
        self.control = _Control(self.ip, self.port)
        my_ip = self.control.sock.getsockname()[0]
        with socket.create_server((my_ip, 0)) as server:
            server.settimeout(0.25)
            for _ in range(attempts):
                # Cevap bazen gecikiyor; asıl kanıt ampulün geri bağlanması.
                self.control.send("set_music", 1, my_ip, server.getsockname()[1])
                end = time.monotonic() + wait
                while time.monotonic() < end:
                    if cancel is not None and cancel():
                        raise ConnectionAbortedError("durduruldu")
                    try:
                        conn, addr = server.accept()
                    except TimeoutError:
                        continue
                    if addr[0] != self.ip:
                        conn.close()
                        continue
                    conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                    conn.settimeout(3)
                    self.music = conn
                    self.last_rgb = self.last_ct = self.last_bright = None
                    self.sent_at, self.dropped = 0.0, False
                    return
        raise ConnectionError("Ampul bulundu ama bağlanamadı. Windows güvenlik duvarında Lumune için izin ver.")

    def show(self, rgb, bright, ms=100, keep=True, kelvin=0):
        """rgb: 0-255 üçlüsü, bright: 1-100. Yalnızca değişeni gönderir.

        kelvin: verilirse rgb yerine ampulün kendi beyaz ışığı yanar, 1700 (mum) - 6500 (soğuk).
        keep: renk sabitken de arada bir yoklar; elektriği kesilip gelen ampul ancak öyle fark edilir.
        """
        value = rgb[0] << 16 | rgb[1] << 8 | rgb[2]
        new_ct = kelvin and kelvin != self.last_ct
        new_rgb = not kelvin and value and value != self.last_rgb
        new_bright = bright != self.last_bright or keep and time.monotonic() - self.sent_at > 5
        if self.dropped or (new_ct or new_rgb or new_bright) and self._closed():
            raise ConnectionError("ampul bağlantıyı kapattı")
        if new_ct:  # renkli ışıktan beyaz ışığa geçerken biraz daha yumuşak
            self._stream("set_ct_abx", kelvin, "smooth", ms if self.last_ct else 400)
            self.last_ct, self.last_rgb = kelvin, None
        if new_rgb:
            self._stream("set_rgb", value, "smooth", ms)
            self.last_rgb, self.last_ct = value, None
        if new_bright:
            self._stream("set_bright", bright, "smooth", ms)
            self.last_bright = bright

    def assume(self, rgb, bright, kelvin=0):
        """Lamba dışarıdan bu hâle getirildi: aynısını bir daha yollama."""
        self.last_ct = kelvin or None
        self.last_rgb, self.last_bright = None if kelvin else rgb[0] << 16 | rgb[1] << 8 | rgb[2], bright

    def _closed(self):
        if self.music is None:
            return True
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
        if self.music is None:
            raise ConnectionError("Music Mode bağlı değil")
        self.msg_id += 1
        self.music.sendall(_encode(self.msg_id, method, params))
        self.sent_at = time.monotonic()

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
                    if s["power"] != "on":
                        control.call("set_power", "off", "smooth", 300)
                finally:
                    control.close()
                return True
            except (OSError, ValueError, TypeError):
                continue
        return False

    def _close_sockets(self):
        for s in (self.music, self.control):
            if s is not None:
                s.close()
        self.music = self.control = None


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
        self._state, self._orders = None, []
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
        control, ip, asked, wait_until = None, "", 0.0, 0.0
        seen = ""  # en son sorunsuz konuşulan adres

        def told(new):  # ampul bir şeyin değiştiğini söyledi: yalnızca değişen gelir, tamamı az sonra sorulur
            nonlocal asked
            now = time.monotonic()
            self.on_props(new, now, False)
            asked = min(asked, now - self.interval + 1) or 0.0

        while not self._quit:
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
                    ip, asked = self.ip, 0.0
                    self._orders.clear()
                    control = _Control(ip, self.port, told)
                while self._orders:
                    order = self._orders.pop(0)
                    control.call(*order)
                    self.on_props({"power": order[1], "done": True}, time.monotonic(), False)
                    asked, wait_until = 0.0, time.monotonic() + 1.2  # lamba yumuşakça sönsün, sonra sor
                now = time.monotonic()
                if now >= wait_until and (not asked or now >= asked + self.interval):
                    asked = now
                    values = control.call("get_prop", *PROPS, "music_on")
                    if not isinstance(values, list):
                        raise ValueError("beklenmeyen cevap")
                    self._say("connected", max(1, round((time.monotonic() - now) * 1000)))
                    self.on_props(dict(zip((*PROPS, "music_on"), values)), now, fresh and seen == ip)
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
