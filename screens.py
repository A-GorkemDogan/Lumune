"""Bağlı ekranları bulur ve okur: dizüstü, monitör, televizyon, kablosuz görüntü.

Doğrudan Windows'a sorar (DisplayConfig + Desktop Duplication). Her açılışta liste baştan alınır; bu yüzden
sonradan takılan ekran görülür, çekilen ekran beklenmez. HDR ekranın rengi kırpılmadan normal renge çevrilir.
"""
import ctypes as C
import time
import uuid
from dataclasses import dataclass

import numpy as np

SAMPLES = 45  # kısa kenardan alınan nokta sayısı: her çözünürlükte aynı, 4K daha ağır olmaz
user32, dxgi, d3d11 = C.WinDLL("user32"), C.WinDLL("dxgi"), C.WinDLL("d3d11")
BGRA8, FLOAT16 = 87, 10  # DXGI_FORMAT
NO_NEW_FRAME = 0x887A0027
BUILT_IN = (0x80000000, 6, 11, 13)  # dahili, LVDS, gömülü DisplayPort / UDI


@dataclass(frozen=True)
class Display:
    ids: tuple  # aygıt yolları; "Yinele" kipinde aynı görüntüyü gösteren ekranlar tek satırdır
    name: str  # üreticinin verdiği ad; yoksa boş
    port: str  # Windows'un o anki adı: \\.\DISPLAY2
    x: int
    y: int
    built_in: bool
    white: float = 1.0  # HDR açıkken normal beyazın değeri

    @property
    def id(self):
        return self.ids[0]

    @property
    def main(self):
        return self.x == self.y == 0


def _info(kind, size, path):
    """DisplayConfigGetDeviceInfo: path (adaptör, adaptör, numara)."""
    raw = (C.c_uint8 * size)()
    C.cast(raw, C.POINTER(C.c_uint32 * 5))[0][:] = [kind, size, *path]
    return bytes(raw) if user32.DisplayConfigGetDeviceInfo(raw) == 0 else bytes(size)


def _text(raw):
    return raw.decode("utf-16-le", "replace").split("\0")[0]


def displays():
    """Açık ekranlar, masadaki yerlerine göre soldan sağa. Windows cevap vermezse boş liste."""
    paths, modes = C.c_uint32(), C.c_uint32()
    for _ in range(3):  # ekran takılırken liste büyüyebilir
        if user32.GetDisplayConfigBufferSizes(2, C.byref(paths), C.byref(modes)):
            return []
        p, m = (C.c_uint32 * (18 * max(paths.value, 1)))(), (C.c_int32 * (16 * max(modes.value, 1)))()
        if user32.QueryDisplayConfig(2, C.byref(paths), p, C.byref(modes), m, None) == 0:
            break
    else:
        return []
    found = {}
    for i in range(paths.value):
        path = p[18 * i:18 * i + 18]
        port = _text(_info(1, 84, path[:3])[20:])
        target = _info(2, 420, path[5:8])
        where = 16 * path[3]
        if not port or where + 9 > len(m):
            continue
        here = Display((_text(target[164:]) or port,), _text(target[36:164]).strip(), port, m[where + 7], m[where + 8],
                       path[9] in BUILT_IN, int.from_bytes(_info(11, 24, path[5:8])[20:24], "little") / 1000 or 1.0)
        twin = found.get(port)
        if twin:
            names = [n for n in (twin.name, here.name) if n]
            here = Display(twin.ids + here.ids, " + ".join(names), port, twin.x, twin.y, twin.built_in and here.built_in,
                           max(twin.white, here.white))
        found[port] = here
    return sorted(found.values(), key=lambda d: (d.x, d.y))


def choose(found, wanted=""):
    """İstenen ekranın sırası. Bağlı değilse ana ekran; liste boşsa -1."""
    model = wanted.split("#")[1] if wanted.count("#") > 1 else None
    same = [i for i, d in enumerate(found) if model and any(model in one.split("#") for one in d.ids)]
    return next((i for i, d in enumerate(found) if wanted in d.ids),
                same[0] if len(same) == 1 else  # aynı ekran başka girişe takılmış
                next((i for i, d in enumerate(found) if d.main), 0 if found else -1))


class _Com:
    """Bir COM nesnesi; işi bitince kendini bırakır."""

    def __init__(self):
        self.ptr = C.c_void_p()

    def bind(self, index, *types, result=C.c_long):
        table = C.cast(self.ptr, C.POINTER(C.POINTER(C.c_void_p)))[0]
        call, ptr = C.WINFUNCTYPE(result, C.c_void_p, *types)(table[index]), self.ptr
        return lambda *args: call(ptr, *args)

    def ask(self, name):
        other = _Com()
        _ok(self.bind(0, C.c_char_p, C.c_void_p)(uuid.UUID(name).bytes_le, C.byref(other.ptr)))
        return other

    def __del__(self):
        if self.ptr:
            self.bind(2)()
            self.ptr = C.c_void_p()


def _ok(code):
    if code < 0:
        raise OSError(f"0x{code & 0xFFFFFFFF:08X}")


class _FrameInfo(C.Structure):
    _fields_ = [("presented", C.c_int64), ("mouse", C.c_int64), ("rest", C.c_uint32 * 8)]


class _Texture(C.Structure):
    _fields_ = [(n, C.c_uint32) for n in ("width", "height", "mips", "array", "format", "samples", "quality", "usage",
                                          "bind", "cpu", "misc")]


class _Mapped(C.Structure):
    _fields_ = [("data", C.c_void_p), ("pitch", C.c_uint32), ("depth", C.c_uint32)]


class _Tap:
    """Tek bir ekrandan görüntü alır. Görüntünün tamamı değil, yalnız gereken satırlar bilgisayar belleğine iner."""

    def __init__(self, display):
        self.display, self.checked = display, time.monotonic()
        output, adapter = self._output(display.port if display else None)
        self.device, self.context, self.copy = _Com(), _Com(), _Com()
        _ok(d3d11.D3D11CreateDevice(adapter.ptr, 0, None, 0, None, 0, 7, C.byref(self.device.ptr), None,
                                             C.byref(self.context.ptr)))
        self.dup = _Com()
        try:  # HDR ekranda gerçek değerleri verir (Windows 10 1703 ve sonrası)
            formats = (C.c_uint32 * 2)(FLOAT16, BGRA8)
            _ok(output.ask("80A07424-AB52-42EB-833C-0C42FD282D98").bind(26, C.c_void_p, C.c_uint32, C.c_uint32, C.c_void_p, C.c_void_p)(
                self.device.ptr, 0, 2, formats, C.byref(self.dup.ptr)))
        except OSError:
            _ok(output.ask("00CDDEA8-939B-4B83-A340-A685226666CC").bind(22, C.c_void_p, C.c_void_p)(
                self.device.ptr, C.byref(self.dup.ptr)))
        self.acquire = self.dup.bind(8, C.c_uint32, C.c_void_p, C.c_void_p)
        self.release = self.dup.bind(14)
        self.copy_part = self.context.bind(46, C.c_void_p, *[C.c_uint32] * 4, C.c_void_p, C.c_uint32, C.c_void_p, result=None)
        self.map = self.context.bind(14, C.c_void_p, C.c_uint32, C.c_uint32, C.c_uint32, C.c_void_p)
        self.unmap = self.context.bind(15, C.c_void_p, C.c_uint32, result=None)
        self.shape = None

    @staticmethod
    def _output(port):
        factory = _Com()
        _ok(dxgi.CreateDXGIFactory1(uuid.UUID("770AAE78-F26F-4DBA-A829-253C83D1B387").bytes_le, C.byref(factory.ptr)))
        a = 0
        while True:
            adapter = _Com()
            if factory.bind(12, C.c_uint32, C.c_void_p)(a, C.byref(adapter.ptr)) < 0:
                raise OSError("ekran bulunamadı")
            o = 0
            while True:
                output, desc = _Com(), (C.c_uint8 * 96)()
                if adapter.bind(7, C.c_uint32, C.c_void_p)(o, C.byref(output.ptr)) < 0:
                    break
                _ok(output.bind(7, C.c_void_p)(desc))
                if port in (None, _text(bytes(desc)[:64])):
                    return output, adapter
                o += 1
            a += 1

    def read(self):
        """Küçültülmüş BGR kare; ekran değişmediyse None. Ekran gittiyse OSError."""
        info, resource = _FrameInfo(), _Com()
        code = self.acquire(0, C.byref(info), C.byref(resource.ptr))
        if code & 0xFFFFFFFF == NO_NEW_FRAME:
            return None
        _ok(code)
        try:
            if not info.presented:  # yalnız fare oynadı; açılışta bir de içi boş kare gelebilir
                return None
            texture, now = resource.ask("6F15AAF2-D208-4E89-9AB4-489535D34F9C"), _Texture()
            texture.bind(10, C.c_void_p, result=None)(C.byref(now))
            if self.shape != (now.width, now.height, now.format):
                self._fit(now)
            for i, y in enumerate(self.rows):
                self.copy_part(self.copy.ptr, 0, 0, i, 0, texture.ptr, 0, (C.c_uint32 * 6)(0, y, 0, now.width, y + 1, 1))
        finally:
            self.release()
        return self._fetch()

    def _fit(self, now):
        step = max(min(now.width, now.height) // SAMPLES, 1)
        self.rows, self.columns = range(step // 2, now.height, step), slice(step // 2, now.width, step)
        want = _Texture(now.width, len(self.rows), 1, 1, now.format, 1, 0, 3, 0, 0x20000, 0)  # yalnız okunacak kopya
        self.copy = _Com()
        _ok(self.device.bind(5, C.c_void_p, C.c_void_p, C.c_void_p)(C.byref(want), None, C.byref(self.copy.ptr)))
        self.shape = now.width, now.height, now.format

    def _fetch(self):
        width, _, kind = self.shape
        mapped = _Mapped()
        _ok(self.map(self.copy.ptr, 0, 1, 0, C.byref(mapped)))
        try:
            size = mapped.pitch * (len(self.rows) - 1) + width * (8 if kind == FLOAT16 else 4)
            raw = np.frombuffer((C.c_uint8 * size).from_address(mapped.data), np.float16 if kind == FLOAT16 else np.uint8)
            each = raw.itemsize
            pixels = np.lib.stride_tricks.as_strided(raw, (len(self.rows), width, 4), (mapped.pitch, 4 * each, each))
            pixels = pixels[:, self.columns, :3].copy()
        finally:
            self.unmap(self.copy.ptr, 0)
        return from_hdr(pixels, self._white()) if kind == FLOAT16 else pixels

    def _white(self):
        """Kullanıcı HDR parlaklığını değiştirmiş olabilir: ara sıra yeniden sor."""
        if self.display and time.monotonic() - self.checked > 3:
            self.checked = time.monotonic()
            self.display = next((d for d in displays() if d.port == self.display.port), self.display)
        return self.display.white if self.display else 1.0


def from_hdr(rgb, white):
    """Doğrusal HDR RGB -> normal BGR. Beyazdan parlak renk beyaza kaçmaz, tonunu korur."""
    x = np.maximum(np.nan_to_num(rgb.astype(np.float32), posinf=100, neginf=0) / white, 0)
    x /= np.maximum(x.max(axis=2, keepdims=True), 1)
    x = np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.maximum(x, 1e-6) ** (1 / 2.4) - 0.055)
    return (x[:, :, ::-1] * 255 + 0.5).astype(np.uint8)


class Screen:
    """İstenen ekranı okur; o ekran bağlı değilse ana ekranı. Görüntü yalnız bellekte tutulur, kaydedilmez."""

    def __init__(self, wanted=""):
        self.wanted, self.tap, self.retry_at = wanted, None, 0.0

    def grab(self):
        """Küçültülmüş BGR kare; yeni kare yoksa ya da ekran şu an okunamıyorsa None. Hiç beklemez."""
        try:
            if self.tap is None:
                if time.monotonic() < self.retry_at:
                    return None
                self.retry_at = time.monotonic() + 0.5
                found = displays()
                self.tap = _Tap(found[choose(found, self.wanted)] if found else None)
            return self.tap.read()
        except Exception:  # çözünürlük ya da HDR değişti, ekran çekildi, kilit ekranı: az sonra yeniden dene
            self.close()
            return None

    def close(self):
        self.tap = None
