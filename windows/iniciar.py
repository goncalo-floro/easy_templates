"""Easy Templates.exe: a app numa janela própria do Windows, com o motor WebView2. Não abre nenhum browser."""
import ctypes
import os
import sys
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
else:
    NO_WEBVIEW2 = ("A Windows component is missing, Microsoft WebView2. It's free and most computers already have it.\n\n"
                   "Do you want to download it from Microsoft's website?")
    FAILED = "The application couldn't start."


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


def main():
    unblock(os.path.join(HERE, "..", "python", "Lib", "site-packages"))
    import webview
    from webview.platforms import winforms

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
    window = webview.create_window("Easy Templates", f"http://127.0.0.1:{server.server_port}/",
                                   width=1240, height=860, min_size=(420, 480), text_select=True)

    def pick_folder(start):
        chosen = window.create_file_dialog(webview.FileDialog.FOLDER, directory=start if os.path.isdir(start) else "")
        return os.path.normpath(chosen[0]) if chosen else None

    server.pick_folder = pick_folder
    data = os.path.join(os.environ.get("LOCALAPPDATA") or HERE, "Easy Templates")
    webview.start(private_mode=False, storage_path=data)
    server.shutdown()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        message(FAILED + "\n\n" + traceback.format_exc()[-1500:], 0x10)
        sys.exit(1)
