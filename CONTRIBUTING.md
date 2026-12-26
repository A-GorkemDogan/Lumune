# Working on Lumune

You need Python 3.12 or newer on Windows.

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python app.py               # run
.venv\Scripts\python tests\test_app.py    # test, no real bulb needed
.venv\Scripts\pip install pyinstaller
.\build_exe.ps1                           # build dist\Lumune
```

When you run it this way, choose *Allow* when Windows Firewall asks: the bulb connects back to your computer.

If [Inno Setup 7](https://jrsoftware.org/isinfo.php) is installed, `build_exe.ps1` also makes the installer, `dist\Lumune-Setup.exe`.

| File | What it does |
|---|---|
| `screens.py` | Finds the connected screens and reads them (Desktop Duplication, HDR) |
| `colors.py` | Picks the color of a scene and smooths the changes |
| `bulb.py` | Finds and drives Yeelight bulbs |
| `engine.py` | Carries the color from the screen to the bulb |
| `app.py`, `ui/` | The window and the tray icon (Qt Quick) |
| `installer/` | The installer; its moon pictures are made by `assets/make_setup_moon.py` |

**Adding another brand:** everything specific to Yeelight is in `bulb.py`. The rest of the app uses only `Bulb`, `Link`, `find_bulbs`, `is_yeelight` and `mac_of` from it, so a new brand needs a module that offers the same. It has to work on the home network: Lumune never contacts the internet, and the tests check that.

**Adding a language:** copy `languages/en.json`, name it after the language code (for example `de.json`), write the language's own name in `name` and translate the texts on the right. It appears in the app by itself.

The comments in the code are in Turkish.

