"""Servidor local. Só aceita pedidos deste computador e desta página."""
import json
import os
import secrets
import string
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import lang
from .builder import create_project
from .lang import tr
from .paths import GENERAL, MINE, ROOT, WEB
from .scanner import scan
from .store import Store
from .tree import TemplateError

STATIC = {"/app.js": "text/javascript", "/local.js": "text/javascript",
          "/lang.js": "text/javascript", "/i18n.js": "text/javascript", "/app.css": "text/css", "/icon.svg": "image/svg+xml",
          "/icon-192.png": "image/png", "/icon-512.png": "image/png", "/manifest.webmanifest": "application/manifest+json"}
MAX_BODY = 5_000_000


class Server(ThreadingHTTPServer):
    daemon_threads = True
    # No Windows esta opção deixaria duas apps usarem a mesma porta ao mesmo tempo.
    allow_reuse_address = os.name != "nt"


def is_folder(entry):
    try:
        return entry.is_dir()
    except OSError:  # atalhos partidos e pastas de sistema
        return False


def browse(path):
    """Subpastas de uma pasta, para a janela de escolher o destino."""
    path = os.path.abspath(os.path.expanduser(path or "~"))
    if not os.path.isdir(path):
        raise TemplateError(tr("Essa pasta não existe."))
    try:
        folders = [e.name for e in os.scandir(path) if not e.name.startswith(".") and is_folder(e)]
    except OSError:
        raise TemplateError(tr("Não tenho permissão para abrir essa pasta.")) from None
    above = os.path.dirname(path)
    drives = [f"{c}:\\" for c in string.ascii_uppercase if os.path.exists(f"{c}:\\")] if os.name == "nt" else ["/"]
    return {"path": path, "parent": above if above != path else None, "sep": os.sep,
            "folders": sorted(folders, key=str.lower), "home": os.path.expanduser("~"), "drives": drives}


def open_folder(path):
    if os.name == "nt":
        os.startfile(path)  # noqa: S606
    else:
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", path],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _send(self, status, body, kind):
        self.send_response(status)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, data, status=200):
        self._send(status, json.dumps(data, ensure_ascii=False).encode(), "application/json")

    def _local(self):
        # Um site aberto noutro separador não pode usar esta app para mexer no disco.
        port = self.server.server_port
        return self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}")

    def do_GET(self):
        if not self._local():
            return self._json({"error": tr("Pedido recusado.")}, 403)
        path = self.path.split("?")[0]
        if path == "/":
            with open(os.path.join(WEB, "index.html"), encoding="utf-8") as file:
                return self._send(200, file.read().replace("%TOKEN%", self.server.token).encode(), "text/html")
        if path in STATIC:
            with open(os.path.join(WEB, path[1:]), "rb") as file:
                return self._send(200, file.read(), STATIC[path])
        self._json({"error": tr("Não encontrado.")}, 404)

    def do_POST(self):
        lang.use(self.headers.get("X-Lang", "pt"))
        if not self._local() or not secrets.compare_digest(
                self.headers.get("X-Token", "").encode(), self.server.token.encode()):
            return self._json({"error": tr("A app foi reiniciada. Atualiza a página.")}, 403)
        action = getattr(self, "api_" + self.path.removeprefix("/api/"), None)
        if not action or not self.path.startswith("/api/"):
            return self._json({"error": tr("Não encontrado.")}, 404)
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 <= size <= MAX_BODY:
                self.close_connection = True
                raise TemplateError(tr("O pedido é demasiado grande."))
            data = json.loads(self.rfile.read(size) or b"{}")
            if not isinstance(data, dict):
                raise TemplateError(tr("Pedido inválido."))
            self._json(action(data))
        except TemplateError as error:
            self._json({"error": str(error)}, 400)
        except (ValueError, TypeError, AttributeError, KeyError):
            self._json({"error": tr("Pedido inválido.")}, 400)
        except OSError as error:
            self._json({"error": tr("Erro de disco: {what}", what=error.strerror or error)}, 500)

    def api_templates(self, data):
        found, warnings = self.server.store.list()
        return {"templates": found, "warnings": warnings, "native": bool(self.server.pick_folder)}

    def api_save(self, data):
        return self.server.store.save(data["template"], data.get("id"))

    def api_delete(self, data):
        self.server.store.delete(data["id"])
        return {}

    def api_browse(self, data):
        return browse(data.get("path"))

    def api_pick(self, data):
        if not self.server.pick_folder:
            raise TemplateError(tr("Só disponível na aplicação."))
        return {"path": self.server.pick_folder(str(data.get("path") or ""))}

    def api_scan(self, data):
        return {"groups": scan(data["path"], bool(data.get("single")))}

    def api_create(self, data):
        template = self.server.store.get(data["source"], data["id"])
        result = create_project(template, data["parent"], data["name"], data.get("description", ""),
                                bool(data.get("gitkeep")), bool(data.get("git")))
        self.server.created.add(result["path"])
        return result

    def api_open(self, data):
        if data["path"] not in self.server.created:
            raise TemplateError(tr("Só abro pastas criadas nesta sessão."))
        open_folder(data["path"])
        return {}


def make_server(port=8765, mine_dir=None):
    server = Server(("127.0.0.1", port), Handler)
    server.token = secrets.token_urlsafe(24)
    server.store = Store(GENERAL, mine_dir or MINE)
    server.created = set()
    server.pick_folder = None  # a aplicação de Windows põe aqui a janela de pastas do sistema
    return server
