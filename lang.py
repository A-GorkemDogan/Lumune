"""Arayüzün dili. Kodda metinler Türkçe yazılır: QML'de qsTr("..."), Python'da tr("...").

Yeni dil eklemek için languages klasörüne en.json gibi bir dosya koymak yeter (örneğin de.json):
"name" listede görünen ad, "words" ise Türkçe metinlerin karşılıklarıdır. Arayüz dosyayı kendiliğinden bulur.
"""
import json
import sys
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QLocale, QTranslator

FOLDER = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)) / "languages"


def read(folder=FOLDER):
    """{kod: (ad, sözlük)}. Türkçe hep vardır; bozuk bir dosya yalnızca kendi dilini listeden düşürür."""
    found = {"tr": ("Türkçe", {})}
    for file in sorted(folder.glob("*.json")):
        try:
            data = json.loads(file.read_text(encoding="utf-8"))
            found[file.stem.lower()] = str(data["name"]), dict(data["words"])
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return found


LANGUAGES = read()
current = "tr"


def tr(text):
    words = LANGUAGES[current][1]
    if text in words:
        return words[text]
    head, mark, detail = text.partition(" (")  # sondaki ayrıntı çevrilmez: "Beklenmeyen bir sorun oldu. (ValueError)"
    return words.get(head, head) + mark + detail


class _Translator(QTranslator):
    """qsTr'nin sorduğu metni sözlükten verir; ayrı bir çeviri dosyası derlemek gerekmez."""

    def isEmpty(self):
        return False

    def translate(self, context, text, note=None, n=-1):
        return tr(text)


_translator = None


def choose(saved, system):
    """Kullanıcının seçtiği dil; seçmediyse Windows'un dili, o da yoksa İngilizce."""
    if saved in LANGUAGES:
        return saved
    first = system[0].split("-")[0].lower() if system else ""
    return first if first in LANGUAGES else "en" if "en" in LANGUAGES else "tr"


def use(saved):
    global current, _translator
    current = choose(saved, QLocale.system().uiLanguages())
    if _translator is None:
        _translator = _Translator()
        QCoreApplication.installTranslator(_translator)
