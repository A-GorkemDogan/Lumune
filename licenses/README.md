# Licenses of the parts Lumune is built with

Lumune's own code is under the MIT license, see `LICENSE`. The downloadable apps also contain the parts below, unchanged.

## Windows

| Part | License | Text | Source |
|---|---|---|---|
| Qt 6 and Qt for Python (PySide6, Shiboken6) | LGPL 3.0 | [LGPL-3.0.txt](LGPL-3.0.txt), [GPL-3.0.txt](GPL-3.0.txt) | https://code.qt.io |
| Python, with the libraries it ships (libffi, bzip2, Zstandard and others) | PSF License and others | [Python.txt](Python.txt) | https://www.python.org |
| NumPy, with OpenBLAS | BSD 3-Clause and others | [NumPy.txt](NumPy.txt) | https://github.com/numpy/numpy |
| PyInstaller's starter program | GPL 2.0 with an exception that allows it in any app | | https://github.com/pyinstaller/pyinstaller |

Qt is used as separate library files. In the downloaded app they are in `_internal/PySide6` and `_internal/shiboken6`, and you may replace them with your own compatible build.

## Android

| Part | License | Text | Source |
|---|---|---|---|
| AndroidX, with Jetpack Compose | Apache 2.0 | [Apache-2.0.txt](Apache-2.0.txt) | https://android.googlesource.com/platform/frameworks/support |
| Kotlin and its coroutines | Apache 2.0 | same text | https://github.com/JetBrains/kotlin |
| Guava's ListenableFuture, JSpecify | Apache 2.0 | same text | https://github.com/google/guava, https://github.com/jspecify/jspecify |

The app carries the same text inside, in `assets/licenses.txt`.
