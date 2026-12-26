# Working on Lumune

## Windows

You need Python 3.12 or newer.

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
| `flow.py` | Writes and reads flows: the steps the bulb plays by itself |
| `engine.py` | Carries the color from the screen to the bulb |
| `app.py`, `ui/` | The window and the tray icon (Qt Quick) |
| `installer/` | The installer; its moon pictures are made by `assets/make_setup_moon.py` |

## Android

You need JDK 17 or newer and the Android SDK, platform 37. Android Studio brings both; open the `android` folder in it, or:

```powershell
cd android
.\gradlew :app:testDebugUnitTest    # test, no phone or bulb needed
.\gradlew :app:assembleDebug        # build app\build\outputs\apk\debug
```

A phone won't install your own build over the downloaded app, because the signatures differ. Remove the downloaded one first.

| In `android/app/src/main/kotlin/lumune/android` | What it does |
|---|---|
| `core/` | Everything that doesn't need Android: search, connection, colors, flows. This is what the tests cover |
| `ui/` | The screen (Jetpack Compose) and the moon (OpenGL) |
| `HomeNet.kt` | Ties every connection to the home network |
| `LampTile.kt` | The on/off button in Quick Settings |

## Both

**Flows are written twice,** in `flow.py` and in `core/Flow.kt`. The computer and the phone understand each other through the steps they send to the bulb, so the two must follow the same rules. The bulb reads back only the first 255 characters, so each waiting step carries a note in two numbers the bulb ignores; from those the other side rebuilds the whole flow. The tests on both sides compare the same texts; change both together.

**Adding another brand:** on Windows, everything specific to Yeelight is in `bulb.py` and `flow.py`. The rest of the app uses only `Bulb`, `Link`, `Walled`, `find_bulbs`, `is_yeelight`, `look_of` and `mac_of` from it, so a new brand needs a module that offers the same. On Android, look at `core/Link.kt`, `core/Search.kt` and `core/Switch.kt`. It has to work on the home network: Lumune never contacts the internet, and the tests check that.

**Adding a language:** copy `languages/en.json`, name it after the language code (for example `de.json`), write the language's own name in `name` and translate the texts on the right. It appears in the app by itself. On Android, copy `res/values/strings.xml` to `res/values-de/` and add the language to `res/xml/languages.xml` and to `localeFilters` in `app/build.gradle.kts`.

The comments in the code are in Turkish.

