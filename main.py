"""Arranca o Easy Templates: python main.py [--port 8765] [--no-browser]"""
import argparse
import sys
import webbrowser

if sys.version_info < (3, 9):
    sys.exit("O Easy Templates precisa de Python 3.9 ou mais recente.")

from easy_templates.server import make_server


def main():
    parser = argparse.ArgumentParser(description="Cria pastas de projetos a partir de templates.")
    parser.add_argument("--port", type=int, default=8765)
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
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nAté já!")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
