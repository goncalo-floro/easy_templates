"""Mostra a app numa janela própria, sem barra de endereço nem separadores.

Usa o motor do Edge ou do Chrome já instalado, com um perfil só da app. Quando a janela fecha, a app termina.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import time
import webbrowser

SILENCE = 150  # segundos sem sinais da página até a app terminar

_WINDOWS = [r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe",
            r"BraveSoftware\Brave-Browser\Application\brave.exe"]
_MAC = ["Google Chrome", "Microsoft Edge", "Brave Browser", "Chromium"]
_LINUX = ["google-chrome", "google-chrome-stable", "microsoft-edge", "brave-browser", "chromium", "chromium-browser"]


def find_browser():
    if os.name == "nt":
        roots = [os.environ.get(v) for v in ("ProgramFiles(x86)", "ProgramFiles", "ProgramW6432", "LOCALAPPDATA")]
        options = [os.path.join(root, path) for path in _WINDOWS for root in roots if root]
    elif sys.platform == "darwin":
        options = [f"/Applications/{name}.app/Contents/MacOS/{name}" for name in _MAC]
    else:
        options = [shutil.which(name) for name in _LINUX]
    return next((path for path in options if path and os.path.isfile(path)), None)


def profile_dir():
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or tempfile.gettempdir()
    elif sys.platform == "darwin":
        base = os.path.expanduser("~/Library/Application Support")
    else:
        base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    return os.path.join(base, "Easy Templates", "janela")


def open_window(url):
    """Devolve o processo da janela, ou None se só houver um browser normal."""
    browser = find_browser()
    if browser:
        try:
            return subprocess.Popen([browser, f"--app={url}", f"--user-data-dir={profile_dir()}", "--window-size=1240,860",
                                     "--no-first-run", "--no-default-browser-check", "--disable-background-mode",
                                     "--disable-features=Translate"],
                                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            pass
    webbrowser.open(url)
    return None


def wait_until_closed(server, window):
    """Espera que a janela feche.

    Se já havia outra janela da app aberta, este processo entrega-lhe o pedido e acaba logo;
    nesse caso contam só os sinais que a página envia de tempos a tempos.
    """
    started = last_check = time.monotonic()
    server.last_seen = started
    while True:
        time.sleep(0.5)
        now = time.monotonic()
        if now - last_check > 10:  # o computador esteve suspenso
            server.last_seen = now
        last_check = now
        if window and window.poll() is not None:
            if now - started > 5:
                return
            window = None
        if now - server.last_seen > SILENCE:
            return
