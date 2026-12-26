# Licenses of the parts Lumune is built with

Lumune's own code is under the MIT license, see `LICENSE`. The downloadable app also contains the parts below, unchanged.

| Part | License | Text | Source |
|---|---|---|---|
| Qt 6 and Qt for Python (PySide6, Shiboken6) | LGPL 3.0 | [LGPL-3.0.txt](LGPL-3.0.txt), [GPL-3.0.txt](GPL-3.0.txt) | https://code.qt.io |
| Python, with the libraries it ships (libffi, bzip2, Zstandard and others) | PSF License and others | [Python.txt](Python.txt) | https://www.python.org |
| NumPy, with OpenBLAS | BSD 3-Clause and others | [NumPy.txt](NumPy.txt) | https://github.com/numpy/numpy |
| PyInstaller's starter program | GPL 2.0 with an exception that allows it in any app | | https://github.com/pyinstaller/pyinstaller |

Qt is used as separate library files. In the downloaded app they are in `_internal/PySide6` and `_internal/shiboken6`, and you may replace them with your own compatible build.
