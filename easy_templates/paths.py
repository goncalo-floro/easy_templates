"""Onde estão os ficheiros: no repositório, ou dentro do pacote quando foi instalado com o pip."""
import os

PACKAGE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(PACKAGE)
INSTALLED = os.path.isdir(os.path.join(PACKAGE, "docs"))

WEB = os.path.join(PACKAGE if INSTALLED else ROOT, "docs")
# Instalado, os gerais são os mesmos do site, todos num só ficheiro.
GENERAL = os.path.join(WEB, "templates.json") if INSTALLED else os.path.join(ROOT, "templates")
MINE = os.environ.get("EASY_TEMPLATES_DIR") or (
    os.path.join(os.path.expanduser("~"), ".easy-templates", "myTemplates") if INSTALLED else os.path.join(ROOT, "myTemplates"))
TOOLS = os.environ.get("EASY_TEMPLATES_TOOLS") or (
    os.path.join(os.path.expanduser("~"), ".easy-templates", "tools") if INSTALLED else os.path.join(ROOT, "tools"))
