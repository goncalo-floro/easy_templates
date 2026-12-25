"""Textos na língua da pessoa. Escrevem-se em português e as traduções estão em docs/lang.js, as mesmas do site."""
import json
import locale
import os
import re
from contextvars import ContextVar

from .paths import WEB

ORDER = ("en", "es", "fr", "de")
current = ContextVar("lang", default="pt")
_texts = None


def _load():
    global _texts
    if _texts is None:
        with open(os.path.join(WEB, "lang.js"), encoding="utf-8") as file:
            source = file.read()
        _texts = json.loads(source[source.index("{"):source.rindex("}") + 1])
    return _texts


def use(lang):
    """Escolhe a língua dos textos seguintes. Uma que não exista passa a inglês."""
    current.set(lang if lang == "pt" or lang in ORDER else "en")


def tr(text, **values):
    lang = current.get()
    if lang != "pt":
        found = _load().get(text)
        text = found[ORDER.index(lang)] if found else text
    return re.sub(r"\{(\w+)\}", lambda m: str(values.get(m.group(1), m.group(0))), text)


def system():
    """A língua do computador, como "pt" ou "en"."""
    for name in ("EASY_TEMPLATES_LANG", "LC_ALL", "LC_MESSAGES", "LANG"):
        if os.environ.get(name):
            return re.split(r"[_.-]", os.environ[name].lower())[0]
    if os.name == "nt":
        import ctypes
        code = ctypes.windll.kernel32.GetUserDefaultUILanguage()
        return locale.windows_locale.get(code, "en").split("_")[0]
    return (locale.getlocale()[0] or "en").lower().split("_")[0]
