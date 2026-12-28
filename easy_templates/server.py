"""Servidor local. Só aceita pedidos deste computador e desta página."""
import json
import os
import secrets
import string
import subprocess
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import lang, tools, update
from .builder import create_project
from .lang import tr
from .paths import GENERAL, MINE, ROOT, TOOLS, WEB
from .scanner import scan
from .store import Store
from .tree import TemplateError, check_name

STATIC = {"/app.js": "text/javascript", "/local.js": "text/javascript", "/scenes.js": "text/javascript", "/letra.woff2": "font/woff2",
          "/lang.js": "text/javascript", "/i18n.js": "text/javascript", "/app.css": "text/css", "/icon.svg": "image/svg+xml",
          "/icon-192.png": "image/png", "/icon-512.png": "image/png", "/manifest.webmanifest": "application/manifest+json"}
MAX_BODY = 5_000_000
MAX_TOOL_BODY = 100_000_000  # a interface de uma ferramenta pode mandar imagens e sons
# Sem depender do registo do Windows, que às vezes tem os tipos trocados.
TYPES = {".html": "text/html", ".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css", ".json": "application/json", ".svg": "image/svg+xml",
         ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".gif": "image/gif", ".ico": "image/x-icon", ".wasm": "application/wasm",
         ".ogg": "audio/ogg", ".wav": "audio/wav", ".mp3": "audio/mpeg", ".woff": "font/woff", ".woff2": "font/woff2", ".ttf": "font/ttf", ".otf": "font/otf"}


class Server(ThreadingHTTPServer):
    request_queue_size = 64  # o Windows recusa ligações quando a fila enche, e a página pede vários ficheiros de uma vez
    daemon_threads = True
    # No Windows esta opção deixaria duas apps usarem a mesma porta ao mesmo tempo.
    allow_reuse_address = os.name != "nt"


def is_folder(entry):
    try:
        return entry.is_dir()
    except OSError:  # atalhos partidos e pastas de sistema
        return False


def browse(path, accept=None):
    """Subpastas de uma pasta, para a janela de escolher. Com accept, também os ficheiros com essas extensões."""
    path = os.path.abspath(os.path.expanduser(path or "~"))
    if not os.path.isdir(path):
        raise TemplateError(tr("Essa pasta não existe."))
    try:
        folders = [e.name for e in os.scandir(path) if not e.name.startswith(".") and is_folder(e)]
    except OSError:
        raise TemplateError(tr("Não tenho permissão para abrir essa pasta.")) from None
    files = []
    if accept:
        files = [e.name for e in os.scandir(path) if not e.name.startswith(".") and e.name.lower().endswith(tuple(accept)) and e.is_file()]
    above = os.path.dirname(path)
    drives = [f"{c}:\\" for c in string.ascii_uppercase if os.path.exists(f"{c}:\\")] if os.name == "nt" else ["/"]
    return {"path": path, "parent": above if above != path else None, "sep": os.sep,
            "folders": sorted(folders, key=str.lower), "files": sorted(files, key=str.lower), "home": os.path.expanduser("~"), "drives": drives}


def open_folder(path):
    if os.name == "nt":
        os.startfile(path)  # noqa: S606
    else:
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", path],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _send(self, status, body, kind, policy="default-src 'self'; frame-ancestors 'none'"):
        self.send_response(status)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", policy)
        if policy.startswith("sandbox"):
            self.send_header("Access-Control-Allow-Origin", "null")  # é assim que se chama uma página isolada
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
        if path.startswith("/tools/"):
            return self._tool_file(path)
        self._json({"error": tr("Não encontrado.")}, 404)

    def _tool_file(self, path):
        """A interface de uma ferramenta. Corre isolada: não vê a app, não tem internet e não mexe no disco."""
        here = "http://" + self.headers["Host"]
        policy = (f"sandbox allow-scripts allow-forms allow-pointer-lock; default-src {here} data: blob:; "
                  f"script-src {here} 'unsafe-inline' 'wasm-unsafe-eval' blob:; style-src {here} 'unsafe-inline'; form-action 'none'; frame-ancestors {here}")
        try:
            _, _, tool_id, *inside = [urllib.parse.unquote(p) for p in path.split("/")]
            if len(inside) == 2 and inside[0] == "files":
                target = self.server.tools.file(tool_id, inside[1])
                with open(target, "rb") as file:
                    return self._send(200, file.read(tools.MAX_BYTES), TYPES.get(os.path.splitext(target)[1].lower(), "application/octet-stream"), policy)
            if len(inside) < 2 or inside[0] not in ("ui", "common", "extras", "bases"):
                raise TemplateError("")
            root = os.path.realpath(self.server.tools.folder(tool_id))
            target = os.path.realpath(os.path.join(root, *map(check_name, inside)))
            if not target.startswith(root + os.sep):
                raise TemplateError("")
            with open(target, "rb") as file:
                body = file.read()
        except (TemplateError, OSError, ValueError):
            return self._send(404, b"", "text/plain", policy)
        self._send(200, body, TYPES.get(os.path.splitext(target)[1].lower(), "application/octet-stream"), policy)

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
            if not 0 <= size <= (MAX_TOOL_BODY if self.path in ("/api/tool_create", "/api/tool_save") else MAX_BODY):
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
        return browse(data.get("path"), [str(x) for x in data.get("accept") or []])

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


    # ---------- atualizações ----------
    def api_update_check(self, data):
        found = update.check(bool(self.server.install_update), self.server.releases)
        return {k: found[k] for k in ("version", "latest", "newer", "page")}

    def api_tool_updates(self, data):
        return {"tools": [{k: t[k] for k in ("id", "name", "version", "latest")} for t in self.server.tools.updates()]}

    def api_tool_update(self, data):
        for tool in self.server.tools.updates():
            if tool["id"] == data["id"]:
                return self.server.tools.install(tool["from"])
        return self.server.tools.get(data["id"])  # entretanto já ficou atualizada

    def api_update_install(self, data):
        if self.server.install_update:
            self.server.install_update()
            return {"closes": True}
        update.install_here(update.check(latest=self.server.releases)["tag"])
        return {"closes": False}

    # ---------- ferramentas ----------
    def api_tools(self, data):
        found, warnings = self.server.tools.list()
        return {"tools": found, "warnings": warnings}

    def api_tools_approved(self, data):
        return {"tools": tools.available()}

    def api_tool_install(self, data):
        source = self.server.tools.resolve(data["what"])
        if source["kind"] == "repo" and data.get("trust") is not True:
            return {"ask": source["repo"]}
        return self.server.tools.install(source)

    def api_tool_remove(self, data):
        self.server.tools.remove(data["id"])
        return {}

    def api_tool_allow(self, data):
        return {"files": self.server.tools.allow(data["id"], [str(p) for p in data["paths"]])}

    def api_tool_near(self, data):
        return {"files": self.server.tools.near(data["id"], data["file"], [str(p) for p in data["paths"]])}

    def api_tool_draft(self, data):
        return {"draft": self.server.tools.draft(data["id"])}

    def api_tool_save(self, data):
        self.server.tools.save_draft(data["id"], data["draft"])
        return {}

    def api_tool_create(self, data):
        tool = self.server.tools.get(data["id"])
        result = tools.create(self.server.tools.folder(data["id"]), tool, data["parent"], data["name"], data.get("description", ""),
                              data.get("base"), data.get("options"), data.get("files"), bool(data.get("git")),
                              lambda code: self.server.tools.file(data["id"], code))
        self.server.created.add(result["path"])
        return result


def make_server(port=8765, mine_dir=None, tools_dir=None):
    server = Server(("127.0.0.1", port), Handler)
    server.token = secrets.token_urlsafe(24)
    server.store = Store(GENERAL, mine_dir or MINE)
    from .cli import COMMANDS
    server.tools = tools.Tools(tools_dir or TOOLS, COMMANDS)
    server.created = set()
    server.releases = update.LATEST
    server.install_update = None  # e aqui a forma de se atualizar
    server.pick_folder = None  # a aplicação de Windows põe aqui a janela de pastas do sistema
    return server
