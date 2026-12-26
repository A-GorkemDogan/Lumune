# Lumune.exe tarifi. Derlemek iÃ§in: build_exe.ps1
from PyInstaller.utils.win32.versioninfo import (FixedFileInfo, StringFileInfo, StringStruct, StringTable, VarFileInfo,
                                                 VarStruct, VSVersionInfo)

VERSION = "1.12.0"
v = tuple(map(int, VERSION.split("."))) + (0,)
info = VSVersionInfo(ffi=FixedFileInfo(filevers=v, prodvers=v), kids=[
    StringFileInfo([StringTable("041f04b0", [StringStruct("FileDescription", "Lumune"), StringStruct("ProductName", "Lumune"),
                                             StringStruct("FileVersion", VERSION), StringStruct("ProductVersion", VERSION),
                                             StringStruct("OriginalFilename", "Lumune.exe")])]),
    VarFileInfo([VarStruct("Translation", [0x041F, 1200])])])

a = Analysis(["app.py"], datas=[("ui", "ui"), ("languages", "languages"), ("assets/lumune.ico", "assets"),
                              ("licenses", "licenses"), ("LICENSE", "licenses")],
             excludes=["dxcam", "comtypes", "tkinter", "PIL", "cv2", "unittest", "pydoc", "PySide6.QtQuickControls2",
                       # internetle konuÅŸmayÄ± bilen parÃ§alar: Lumune yalnÄ±z ev aÄŸÄ±ndaki ampulle konuÅŸur
                       "ssl", "_ssl", "_hashlib", "http", "ftplib", "smtplib", "xmlrpc", "urllib.request", "urllib.error"])

# ArayÃ¼z yalnÄ±z QtQuick + Templates kullanÄ±r; Qt'nin kalanÄ± exe'ye girmez.
KEEP_QML = ("qtqml/", "qtquick/templates/", "qtquick/window/")
DROP = ("opengl32sw", "qt6pdf", "qt6virtualkeyboard", "qt6quickcontrols2", "qt6quickdialogs", "qt6quicktimeline",
        "qt6quickparticles", "qt6quickeffects", "qt6quicklayouts", "qt6quickvectorimage", "qt6quickshapes", "qt6svg",
        "qt6sql", "qt6test", "qt6labs", "qt6quick3d", "qt6shadertools", "qt6designer", "qt6xml", "qt6dbus",
        "qt6quicktest", "libssl", "libcrypto")
# KullanÄ±lmayan eklentiler: ÅŸifreli internet baÄŸlantÄ±sÄ±, arayÃ¼zÃ¼ uzaktan inceleme, okunmayan resim tÃ¼rleri
UNUSED = ("tls", "qmltooling", "networkinformation", "generic", "iconengines", "platforminputcontexts", "sqldrivers")
IMAGES = ("qico",)


def needed(entry):
    name = entry[0].replace("\\", "/").lower()
    base = name.rsplit("/", 1)[-1]
    if "/qml/" in name:
        rest = name.split("/qml/", 1)[1]
        return rest.startswith(KEEP_QML) or (rest.startswith("qtquick/") and rest.count("/") == 1)
    if "/plugins/" in name:
        kind = name.split("/plugins/", 1)[1].split("/")[0]
        return kind not in UNUSED and (kind != "imageformats" or base.startswith(IMAGES)) and "direct2d" not in base
    if "/translations/" in name:
        return False
    return not base.startswith(DROP)


a.binaries = [e for e in a.binaries if needed(e)]
a.datas = [e for e in a.datas if needed(e) and not e[0].endswith(".frag")]
exe = EXE(PYZ(a.pure), a.scripts, exclude_binaries=True, name="Lumune", icon="assets/lumune.ico", console=False, upx=False,
          version=info)
COLLECT(exe, a.binaries, a.datas, name="Lumune", upx=False)
