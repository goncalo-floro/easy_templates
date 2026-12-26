"""Easy Templates.exe: a app numa janela própria do Windows, com o motor WebView2. Não abre nenhum browser."""
import ctypes
import os
import subprocess
import sys
import tempfile
import threading
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

WEBVIEW2 = "https://go.microsoft.com/fwlink/p/?LinkId=2124703"
PORTUGUESE = ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x16
if PORTUGUESE:
    NO_WEBVIEW2 = ("Falta um componente do Windows, o Microsoft WebView2. É grátis e já vem na maioria dos computadores.\n\n"
                   "Queres descarregá-lo do site da Microsoft?")
    FAILED = "A aplicação não conseguiu arrancar."
    NOT_UPDATED = "Não consegui atualizar. Ficou a versão que tinhas."
else:
    NO_WEBVIEW2 = ("A Windows component is missing, Microsoft WebView2. It's free and most computers already have it.\n\n"
                   "Do you want to download it from Microsoft's website?")
    FAILED = "The application couldn't start."
    NOT_UPDATED = "The update didn't work. You still have the version you had."


def message(text, flags):
    return ctypes.windll.user32.MessageBoxW(None, text, "Easy Templates", flags)


def unblock(folder):
    """O Windows marca os ficheiros vindos da internet, e o .NET recusa-se a carregar DLLs com essa marca."""
    for base, _, files in os.walk(folder):
        for name in files:
            if name.lower().endswith(".dll"):
                try:
                    os.remove(os.path.join(base, name) + ":Zone.Identifier")
                except OSError:
                    pass  # não tinha a marca


ROOT = os.path.dirname(HERE)
EXE = "Easy Templates.exe"


def open_app(folder, **extra):
    env = {k: v for k, v in os.environ.items() if not k.startswith("EASY_TEMPLATES_NEW_")}
    subprocess.Popen([os.path.join(folder, EXE)], env={**env, **extra}, cwd=tempfile.gettempdir(), close_fds=True)


def finish_update(target, old):
    """Esta é a versão nova, ainda na pasta update. Espera que a antiga feche e toma o lugar dela."""
    from easy_templates import update
    process = ctypes.windll.kernel32.OpenProcess(0x100000, False, old)  # SYNCHRONIZE
    if process:
        ctypes.windll.kernel32.WaitForSingleObject(process, 60000)
        ctypes.windll.kernel32.CloseHandle(process)
    try:
        update.swap(ROOT, target)
    except Exception:
        message(NOT_UPDATED + "\n\n" + traceback.format_exc()[-800:], 0x30)
    open_app(target)


def main():
    if os.environ.get("EASY_TEMPLATES_NEW_TARGET"):
        return finish_update(os.environ["EASY_TEMPLATES_NEW_TARGET"], int(os.environ["EASY_TEMPLATES_NEW_WAIT"]))
    unblock(os.path.join(HERE, "..", "python", "Lib", "site-packages"))
    import webview
    from webview.platforms import winforms

    from easy_templates import update
    from easy_templates.server import make_server

    if winforms.renderer != "edgechromium":
        if message(NO_WEBVIEW2, 0x34) == 6:  # Sim
            os.startfile(WEBVIEW2)
        return

    try:
        server = make_server()
    except OSError:
        server = make_server(0)  # porta ocupada: usa uma livre
    threading.Thread(target=server.serve_forever, daemon=True).start()

    webview.settings["ALLOW_DOWNLOADS"] = True  # exportar templates
    if os.environ.get("EASY_TEMPLATES_TEST_PORT"):  # tests/windows_app.py
        webview.settings["REMOTE_DEBUGGING_PORT"] = int(os.environ["EASY_TEMPLATES_TEST_PORT"])
        server.releases = os.environ.get("EASY_TEMPLATES_TEST_RELEASES") or server.releases
    window = webview.create_window("Easy Templates", f"http://127.0.0.1:{server.server_port}/",
                                   width=1240, height=860, min_size=(420, 480), text_select=True)

    def pick_folder(start):
        chosen = window.create_file_dialog(webview.FileDialog.FOLDER, directory=start if os.path.isdir(start) else "")
        return os.path.normpath(chosen[0]) if chosen else None

    server.pick_folder = pick_folder

    def install_update():
        new = update.prepare(ROOT, server.releases)
        open_app(new, EASY_TEMPLATES_NEW_TARGET=ROOT, EASY_TEMPLATES_NEW_WAIT=str(os.getpid()))
        threading.Timer(1, window.destroy).start()  # dá tempo à página de receber a resposta

    server.install_update = install_update
    threading.Thread(target=update.clean, args=(ROOT,), daemon=True).start()
    data = os.path.join(os.environ.get("LOCALAPPDATA") or HERE, "Easy Templates")
    webview.start(private_mode=False, storage_path=data)
    server.shutdown()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        message(FAILED + "\n\n" + traceback.format_exc()[-1500:], 0x10)
        sys.exit(1)
