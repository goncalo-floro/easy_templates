"""Arranque da aplicação de Windows (Easy Templates.exe): abre numa janela própria e termina quando ela fecha."""
import os
import sys
import threading
import traceback

# O Python que vem com o .exe corre isolado, por isso a pasta da app é indicada aqui.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from easy_templates import window  # noqa: E402
from easy_templates.server import make_server  # noqa: E402


def main():
    try:
        server = make_server()
    except OSError:
        server = make_server(0)  # porta ocupada: usa uma livre
    threading.Thread(target=server.serve_forever, daemon=True).start()
    window.wait_until_closed(server, window.open_window(f"http://127.0.0.1:{server.server_port}/"))
    server.server_close()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        if sys.platform == "win32":  # não há terminal onde o erro apareça
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, traceback.format_exc(), "Easy Templates", 0x10)
        raise
