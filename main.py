"""Arranca o Easy Templates.

python main.py         abre no browser
python main.py --app   abre numa janela própria, como uma aplicação
"""
import argparse
import sys
import threading
import traceback
import webbrowser

if sys.version_info < (3, 9):
    sys.exit("O Easy Templates precisa de Python 3.9 ou mais recente.")

from easy_templates import window
from easy_templates.server import make_server


def main():
    parser = argparse.ArgumentParser(description="Cria pastas de projetos a partir de templates.")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--app", action="store_true", help="abrir numa janela própria; a app termina quando a fechares")
    parser.add_argument("--no-browser", action="store_true", help="não abrir o browser")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")  # terminais antigos sem acentos

    try:
        server = make_server(args.port)
    except OSError:
        server = make_server(0)  # porta ocupada: usa uma livre
    url = f"http://127.0.0.1:{server.server_port}/"
    print(f"Easy Templates em {url}  (Ctrl+C para sair)", flush=True)
    try:
        if args.app:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            window.wait_until_closed(server, window.open_window(url))
        else:
            if not args.no_browser:
                webbrowser.open(url)
            server.serve_forever()
    except KeyboardInterrupt:
        print("\nAté já!")
    finally:
        server.server_close()


def show_error():
    """Sem terminal, um erro ao arrancar passaria despercebido."""
    import ctypes
    ctypes.windll.user32.MessageBoxW(None, traceback.format_exc(), "Easy Templates", 0x10)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        if sys.stderr is None and sys.platform == "win32":
            show_error()
        raise
