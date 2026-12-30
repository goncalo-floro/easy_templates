"""Subferramentas: pastas com um tool.json que sabem criar um tipo de projeto.

tool.json             nome, versão, bases e opções
ui/index.html         a interface própria (opcional); sem ela, a app faz um formulário com as opções
bases/<base>/         o projeto já feito, copiado tal e qual. Pode haver várias, por exemplo uma por motor de jogo
common/               vai também para o projeto, seja qual for a base (opcional)
extras/<opção>/       só entra quando essa opção está ligada. Numa escolha, é extras/<opção>/<valor>/

Com @<base> no fim, common@web/ ou extras/<opção>@web/ entram em vez das normais nessa base. Vazias (só com um .gitkeep),
não acrescentam nada.

A ferramenta decide o que criar. Quem escreve no disco é sempre o Easy Templates.
"""
import base64
import binascii
import io
import json
import os
import re
import secrets
import shutil
import stat
import subprocess
import urllib.error
import urllib.request
import zipfile

from . import lang
from .builder import build, render, variables
from .lang import tr
from .tree import TemplateError, check_name

FORMAT = 1
MARK = ".easytp.json"  # fica no projeto, a dizer de onde veio
APPROVED = "https://raw.githubusercontent.com/goncalo-floro/easy-templates-tools/HEAD/tools.json"
MAX_FILES, MAX_BYTES = 5000, 200 * 1024 * 1024
RESERVED_OPTIONS = {"in", "desc", "base", "git", "open", "help", "nome", "slug", "descricao", "data", "ano"}
_ID = re.compile(r"[a-z][a-z0-9]*(-[a-z0-9]+)*")
_REPO = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9._-]+")
_ESCAPED = (".json", ".toml", ".godot", ".tscn", ".tres", ".gd", ".cs", ".js", ".py")


# ---------- tool.json ----------
def _bad(what):
    raise TemplateError(tr("O tool.json não está certo: {what}", what=what))


def _text(value, where, limit=200, needed=True):
    """Um texto, ou {"pt": "...", "en": "..."}."""
    if isinstance(value, dict) and value and all(isinstance(v, str) for v in value.values()):
        value = value.get(lang.current.get()) or value.get("en") or next(iter(value.values()))
    if value is None and not needed:
        return ""
    if not isinstance(value, str) or (needed and not value.strip()) or len(value) > limit:
        _bad(where)
    return value.strip()


def _option(key, data):
    if not _ID.fullmatch(key) or key in RESERVED_OPTIONS or key.startswith("no-") or not isinstance(data, dict):
        _bad(f"options.{key}")
    kind = data.get("type", "bool")
    option = {"id": key, "type": kind, "name": _text(data.get("name"), f"options.{key}.name")}
    if kind == "choice":
        choices = data.get("choices")
        if not isinstance(choices, dict) or not choices:
            _bad(f"options.{key}.choices")
        if not all(_ID.fullmatch(k) for k in choices):
            _bad(f"options.{key}.choices")
        option["choices"] = {k: _text(v, f"options.{key}.choices.{k}") for k, v in choices.items()}
    elif kind == "number":
        for limit in ("min", "max"):
            if limit in data:
                if isinstance(data[limit], bool) or not isinstance(data[limit], (int, float)):
                    _bad(f"options.{key}.{limit}")
                option[limit] = data[limit]
    elif kind not in ("bool", "text"):
        _bad(f"options.{key}.type")
    empty = {"bool": False, "text": "", "number": option.get("min", 0), "choice": next(iter(option.get("choices", {"": ""})))}
    option["default"] = data.get("default", empty[kind])
    try:
        check_value(option, option["default"])
    except TemplateError:
        _bad(f"options.{key}.default")
    return option


def check_value(option, value):
    kind = option["type"]
    good = {"bool": isinstance(value, bool), "text": isinstance(value, str) and len(value) <= 1000,
            "number": isinstance(value, (int, float)) and not isinstance(value, bool)
            and option.get("min", value) <= value <= option.get("max", value),
            "choice": isinstance(value, str) and value in option.get("choices", {})}[kind]
    if not good:
        raise TemplateError(tr("“{value}” não serve para {name}.", value=value, name=option["name"]))
    return value


def _line(value, where, limit=200):
    """Um texto para o terminal: uma linha, sem os caracteres que mandam nele."""
    text = _text(value, where, limit)
    if not text.isprintable():
        _bad(where)
    return text


def abilities(data):
    """O que a ferramenta sabe fazer, dito por ela: "can" é uma lista de frases, "commands" os comandos do seu programa. São opcionais."""
    can, commands = data.get("can", []), data.get("commands", {})
    if not isinstance(can, list) or len(can) > 8:
        _bad("can")
    if not isinstance(commands, dict) or len(commands) > 20:
        _bad("commands")
    out = {}
    for key, c in commands.items():
        where = f"commands.{key}"
        if not _ID.fullmatch(key) or key in ("help", "open", "version") or not isinstance(c, dict):
            _bad(where)
        flags, examples = c.get("options", {}), c.get("examples", [])
        if not isinstance(flags, dict) or not isinstance(examples, list) or not all(re.fullmatch(r"--?[a-z][a-z0-9-]*", f) and isinstance(v, dict) for f, v in flags.items()):
            _bad(where)
        out[key] = {"about": _line(c.get("about"), where), "use": _line(c["use"], where) if c.get("use") else "", "more": _line(c["more"], where, 300) if c.get("more") else "",
                    "folder": c.get("folder") is True, "options": [(f + (" " + _line(v["arg"], where) if v.get("arg") else ""), _line(v.get("about"), where)) for f, v in flags.items()], "examples": [_line(e, where) for e in examples]}
    return {"can": [_line(c, "can") for c in can], "commands": out}


def read(folder):
    """Lê e confirma uma ferramenta."""
    try:
        with open(os.path.join(folder, "tool.json"), encoding="utf-8-sig") as file:
            data = json.load(file)
    except FileNotFoundError:
        raise TemplateError(tr("Isto não é uma ferramenta: falta o tool.json.")) from None
    except ValueError:
        raise TemplateError(tr("O tool.json não está certo: {what}", what="JSON")) from None
    if not isinstance(data, dict):
        _bad("JSON")
    if data.get("easytp") != FORMAT:
        raise TemplateError(tr("Esta ferramenta precisa de outra versão do Easy Templates."))
    tool_id = data.get("id")
    if not isinstance(tool_id, str) or not _ID.fullmatch(tool_id) or len(tool_id) > 40:
        _bad("id")
    bases, options = data.get("bases"), data.get("options", {})
    if not isinstance(bases, dict) or not bases:
        _bad("bases")
    for key in bases:
        if not _ID.fullmatch(key) or not os.path.isdir(os.path.join(folder, "bases", key)):
            _bad(f"bases.{key}")
    if not isinstance(options, dict):
        _bad("options")
    return {"id": tool_id, "name": _text(data.get("name"), "name", 60), "version": _text(data.get("version"), "version", 20),
            "description": _text(data.get("description"), "description", 300, False),
            "bases": {k: _text(v, f"bases.{k}") for k, v in bases.items()},
            "options": [_option(k, v) for k, v in options.items()], **abilities(data),
            "ui": os.path.isfile(os.path.join(folder, "ui", "index.html"))}


# ---------- as que estão instaladas ----------
class Tools:
    def __init__(self, folder, reserved=()):
        self.root, self.reserved = folder, set(reserved)

    def folder(self, tool_id):
        if not isinstance(tool_id, str) or not _ID.fullmatch(tool_id):
            raise TemplateError(tr("Essa ferramenta não está instalada."))
        try:  # instalada a partir de uma pasta: usa-se essa pasta, para quem a está a fazer ver logo as mudanças
            with open(os.path.join(self.root, tool_id + ".json"), encoding="utf-8") as file:
                return json.load(file)["path"]
        except FileNotFoundError:
            pass
        except (ValueError, KeyError, TypeError):
            raise TemplateError(tr("Essa ferramenta não está instalada.")) from None
        path = os.path.join(self.root, tool_id)
        if not os.path.isdir(path):
            raise TemplateError(tr("Essa ferramenta não está instalada."))
        return path

    def has(self, tool_id):
        try:
            return bool(self.folder(tool_id))
        except TemplateError:
            return False

    def get(self, tool_id):
        folder = self.folder(tool_id)
        tool = read(folder)
        if tool["id"] != tool_id:
            _bad("id")
        return {**tool, "linked": os.path.exists(os.path.join(self.root, tool_id + ".json")), "source": self._source(folder)}

    @staticmethod
    def _source(folder):
        try:
            with open(os.path.join(folder, ".source"), encoding="utf-8") as file:
                return file.read(200)
        except OSError:
            return folder

    # ---------- correr os comandos de uma ferramenta ----------
    def _verified(self, tool_id):
        return os.path.join(self.root, tool_id + ".verified")

    def verified(self, tool_id):
        """Se o que está instalado é a versão que foi vista e aceite na lista."""
        return os.path.isfile(self._verified(tool_id))

    def program(self, tool_id):
        """O programa em Node de uma ferramenta. Só das verificadas, e das pastas da própria pessoa: corre no computador sem estar isolado."""
        folder = os.path.realpath(self.folder(tool_id))
        if not os.path.exists(os.path.join(self.root, tool_id + ".json")) and not self.verified(tool_id):
            raise TemplateError(tr("Só corro comandos de ferramentas verificadas."))
        try:
            with open(os.path.join(folder, "package.json"), encoding="utf-8-sig") as file:
                path = os.path.realpath(os.path.join(folder, next(iter(json.load(file)["bin"].values()))))
        except (OSError, ValueError, KeyError, TypeError, AttributeError, StopIteration):
            raise TemplateError(tr("Essa ferramenta não tem comandos.")) from None
        if not path.startswith(folder + os.sep) or not os.path.isfile(path):
            raise TemplateError(tr("Essa ferramenta não tem comandos."))
        return path

    def run(self, tool_id, args, called):
        """Corre-o na pasta onde a pessoa está. Devolve o código com que acabou."""
        path, node = self.program(tool_id), shutil.which("node")
        if not node:
            raise TemplateError(tr("Os comandos das ferramentas precisam do Node: https://nodejs.org"))
        env = {**os.environ, "EASYTP_COMMAND": called, "EASY_TEMPLATES_LANG": "pt" if lang.current.get() == "pt" else "en"}
        for other in self.list()[0]:  # umas usam as outras, mas só as que também se podem correr
            try:
                env["EASYTP_" + other["id"].upper().replace("-", "_")] = self.program(other["id"])
            except TemplateError:
                pass
        return subprocess.run([node, path, *args], env=env).returncode

    def list(self):
        """Devolve (ferramentas, avisos). Uma estragada não esconde as outras."""
        found, warnings = [], []
        names = os.listdir(self.root) if os.path.isdir(self.root) else []
        for name in sorted({n[:-5] if n.endswith(".json") else n for n in names}):
            if _ID.fullmatch(name):
                try:
                    found.append(self.get(name))
                except TemplateError as error:
                    warnings.append(f"{name}: {error}")
        return found, warnings

    def resolve(self, what):
        """De onde vem: {"kind": "folder" | "approved" | "repo", ...}."""
        what = (what or "").strip() if isinstance(what, str) else ""
        what = re.sub(r"^https?://(www\.)?github\.com/", "", what).rstrip("/")
        what = what[:-4] if what.endswith(".git") else what
        folder = os.path.abspath(os.path.expanduser(what)) if what else ""
        if what and (what.startswith((".", "~", os.sep)) or os.path.isabs(what)):
            return {"kind": "folder", "path": folder}
        if _ID.fullmatch(what):
            for tool in available():
                if tool["id"] == what:
                    return {"kind": "approved", **tool}
            raise TemplateError(tr("Não há nenhuma ferramenta aprovada chamada “{name}”.", name=what))
        if _REPO.fullmatch(what) and what.split("/")[1] not in (".", ".."):
            try:  # se for uma das verificadas, é a versão que foi verificada
                for tool in available():
                    if tool["repo"].lower() == what.lower():
                        return {"kind": "approved", **tool}
            except TemplateError:
                pass
            return {"kind": "repo", "repo": what, "ref": "HEAD"}
        raise TemplateError(tr("Escreve o nome de uma ferramenta, utilizador/repositório, ou o caminho de uma pasta."))

    # O que se estava a fazer em cada ferramenta. Fica mesmo que ela seja removida.
    def _draft(self, tool_id):
        self.folder(tool_id)
        return os.path.join(self.root, tool_id + ".draft")

    def draft(self, tool_id):
        try:
            with open(self._draft(tool_id), encoding="utf-8") as file:
                return file.read()
        except (OSError, UnicodeDecodeError):
            return ""

    def save_draft(self, tool_id, text):
        if not isinstance(text, str):
            raise TemplateError(tr("Pedido inválido."))
        path = self._draft(tool_id)
        temp = path + "." + secrets.token_hex(4)
        with open(temp, "w", encoding="utf-8", newline="") as file:
            file.write(text)
        os.replace(temp, path)

    # Ficheiros do computador que a pessoa escolheu para uma ferramenta. A ferramenta só vê um código, e nunca o caminho.
    def _files(self, tool_id):
        self.folder(tool_id)
        path = os.path.join(self.root, tool_id + ".files")
        try:
            with open(path, encoding="utf-8") as file:
                data = json.load(file)
            return path, {k: v for k, v in data.items() if isinstance(v, str)}
        except (OSError, ValueError, AttributeError):
            return path, {}

    def allow(self, tool_id, paths):
        """Deixa a ferramenta ler estes ficheiros, e só estes. Guarda o caminho, não faz nenhuma cópia."""
        where, known = self._files(tool_id)
        codes, out = {v: k for k, v in known.items()}, []
        for path in paths:
            path = os.path.abspath(path)
            if not os.path.isfile(path):
                raise TemplateError(tr("Não encontro o ficheiro {what}.", what=os.path.basename(path)))
            code = codes.setdefault(path, secrets.token_hex(12))
            known[code] = path
            out.append({"file": code, "name": os.path.basename(path)})
        temp = where + "." + secrets.token_hex(4)
        with open(temp, "w", encoding="utf-8") as file:
            json.dump(known, file, ensure_ascii=False)
        os.replace(temp, where)
        return out

    def file(self, tool_id, code):
        path = self._files(tool_id)[1].get(code) if isinstance(code, str) else None
        if not path or not os.path.isfile(path):
            raise TemplateError(tr("Não encontro o ficheiro {what}.", what=os.path.basename(path or "?")))
        return path

    def near(self, tool_id, code, names):
        """Ficheiros ao lado de um que a pessoa já escolheu, para abrir um projeto inteiro. Nunca sai dessa pasta."""
        root, out = os.path.realpath(os.path.dirname(self.file(tool_id, code))), {}
        for name in names:
            path = os.path.realpath(os.path.join(root, *map(check_name, name.split("/"))))
            if path.startswith(root + os.sep) and os.path.isfile(path):
                out[name] = self.allow(tool_id, [path])[0]["file"]
        return out

    def _allowed(self, tool):
        if tool["id"] in self.reserved:
            raise TemplateError(tr("Uma ferramenta não se pode chamar “{name}”: já é um comando.", name=tool["id"]))
        return tool

    def install(self, source):
        """Instala, ou atualiza se já lá estiver."""
        os.makedirs(self.root, exist_ok=True)
        if source["kind"] == "folder":
            tool = self._allowed(read(source["path"]))
            self.remove(tool["id"], missing=True)
            with open(os.path.join(self.root, tool["id"] + ".json"), "w", encoding="utf-8") as file:
                json.dump({"path": source["path"]}, file, ensure_ascii=False)
            return self.get(tool["id"])
        if source["ref"] == "HEAD":
            source = {**source, "ref": released(source["repo"])}
        temp = os.path.join(self.root, ".novo-" + secrets.token_hex(6))
        try:
            unpack(download(f"https://codeload.github.com/{source['repo']}/zip/{source['ref']}"), temp)
            tool = self._allowed(read(temp))
            if source["kind"] == "approved" and tool["id"] != source["id"]:
                _bad("id")
            with open(os.path.join(temp, ".source"), "w", encoding="utf-8") as file:
                file.write(source["repo"])
            self.remove(tool["id"], missing=True)
            os.rename(temp, os.path.join(self.root, tool["id"]))
            if source["kind"] == "approved":
                with open(self._verified(tool["id"]), "w", encoding="utf-8") as file:
                    file.write(source["ref"])
        finally:
            shutil.rmtree(temp, ignore_errors=True)
        return self.get(tool["id"])

    def updates(self):
        """As que têm uma versão mais recente. Uma aprovada só avança até à versão que foi aprovada."""
        mine = [t for t in self.list()[0] if not t["linked"] and _REPO.fullmatch(t["source"])]
        try:
            approved = {(t["id"], t["repo"].lower()): t for t in available()} if mine else {}
        except TemplateError:
            approved = {}
        out = []
        for tool in mine:
            source = approved.get((tool["id"], tool["source"].lower()))
            try:
                source = {"kind": "approved", **source} if source else {"kind": "repo", "repo": tool["source"], "ref": released(tool["source"])}
                data = json.loads(download(f"https://raw.githubusercontent.com/{source['repo']}/{source['ref']}/tool.json", 1024 * 1024))
                version = _text(data["version"], "version", 20)
            except (ValueError, KeyError, TypeError):  # sem internet, ou já não existe: fica como está
                continue
            if data.get("id") == tool["id"] and newer(version, tool["version"]):
                out.append({"id": tool["id"], "name": tool["name"], "version": tool["version"], "latest": version, "from": source})
        return out

    def remove(self, tool_id, missing=False):
        """Uma pasta ligada nunca é apagada: só deixa de estar ligada."""
        if not self.has(tool_id):
            if missing:
                return
            raise TemplateError(tr("Essa ferramenta não está instalada."))
        link = os.path.join(self.root, tool_id + ".json")
        if self.verified(tool_id):
            os.remove(self._verified(tool_id))
        if os.path.exists(link):
            os.remove(link)
        else:
            shutil.rmtree(os.path.join(self.root, tool_id))


# ---------- descarregar ----------
class NotFound(TemplateError):
    pass


def download(url, limit=MAX_BYTES):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "easytp"}), timeout=30) as answer:
            data = answer.read(limit + 1)
    except urllib.error.HTTPError as error:
        if error.code == 404:
            raise NotFound(tr("Não encontrei isso no GitHub. O repositório existe e é público?")) from None
        raise TemplateError(tr("Não consegui descarregar: {what}", what=error.code)) from None
    except OSError as error:
        raise TemplateError(tr("Não consegui descarregar: {what}", what=getattr(error, "reason", error))) from None
    if len(data) > limit:
        raise TemplateError(tr("A ferramenta é demasiado grande."))
    return data


def released(repo):
    """A última release publicada, como "refs/tags/v1.2". Um repositório sem releases usa o que está no ramo principal."""
    try:
        with urllib.request.urlopen(urllib.request.Request(f"https://github.com/{repo}/releases/latest", headers={"User-Agent": "easytp"}), timeout=30) as answer:
            found = re.fullmatch(r"https://github\.com/[^/]+/[^/]+/releases/tag/([A-Za-z0-9][A-Za-z0-9._+-]*)", answer.geturl())  # o GitHub reencaminha para ela
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return "HEAD"
        raise TemplateError(tr("Não consegui descarregar: {what}", what=error.code)) from None
    except OSError as error:
        raise TemplateError(tr("Não consegui descarregar: {what}", what=getattr(error, "reason", error))) from None
    return "refs/tags/" + found[1] if found and ".." not in found[1] else "HEAD"


def _listed(data):
    """O que a lista diz que cada uma faz. Se vier mal, a ferramenta aparece na mesma, sem isso."""
    try:
        return abilities({"can": data.get("can", []), "commands": {k: {"about": v} for k, v in data.get("commands", {}).items()}})
    except (TemplateError, AttributeError):
        return {"can": [], "commands": {}}


def available():
    """As ferramentas aprovadas. Cada uma fica presa à versão (ref) que foi aprovada."""
    try:
        data = json.loads(download(APPROVED, 1024 * 1024))
        return [{"id": k, "repo": v["repo"], "ref": v["ref"], "name": _text(v.get("name", k), k), "description": _text(v.get("description"), k, 300, False),
                 "version": _text(v.get("version"), k, 20, False), **_listed(v)}
                for k, v in data.items() if _ID.fullmatch(k) and _REPO.fullmatch(v["repo"]) and re.fullmatch(r"[0-9a-f]{40}", v["ref"])]
    except NotFound:
        return []  # ainda não há lista
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        if isinstance(error, TemplateError):
            raise
        raise TemplateError(tr("Não consegui ler a lista de ferramentas.")) from None


def newer(version, than):
    """Compara 1.10 com 1.9 como números. Se não forem números, basta serem diferentes."""
    try:
        return [int(n) for n in version.split(".")] > [int(n) for n in than.split(".")]
    except ValueError:
        return version != than


def unpack(data, folder):
    """Abre o zip do GitHub, que traz tudo dentro de uma pasta. Nada pode sair de folder."""
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
        items = [i for i in archive.infolist() if not i.is_dir()]
        if len(items) > MAX_FILES or sum(i.file_size for i in items) > MAX_BYTES:
            raise TemplateError(tr("A ferramenta é demasiado grande."))
        os.mkdir(folder)
        for item in items:
            parts = [check_name(p) for p in item.filename.split("/")[1:]]
            if not parts or stat.S_ISLNK(item.external_attr >> 16):
                continue
            path = os.path.join(folder, *parts)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "xb") as file:
                file.write(archive.read(item))
    except (zipfile.BadZipFile, FileExistsError):
        raise TemplateError(tr("O ficheiro descarregado está estragado.")) from None


# ---------- criar um projeto ----------
def _walk(root):
    """[(caminho no projeto, ficheiro)], sem ligações nem pastas .git."""
    out = []
    for base, folders, files in os.walk(root):
        folders[:] = sorted(f for f in folders if f != ".git" and not os.path.islink(os.path.join(base, f)))
        for name in sorted(files):
            path = os.path.join(base, name)
            if name not in (".DS_Store", ".gitkeep") and not os.path.islink(path):
                out.append((os.path.relpath(path, root).replace(os.sep, "/"), path))
    return out


def _content(value, path, find):
    """O que a interface manda: um texto, {"base64": "..."}, ou {"file": "..."} para copiar um ficheiro que a pessoa escolheu."""
    if isinstance(value, dict) and "file" in value and find:
        with open(find(value["file"]), "rb") as file:
            return file.read(MAX_BYTES + 1)
    try:
        if isinstance(value, str):
            return value.encode("utf-8")
        return base64.b64decode(value["base64"], validate=True)
    except (KeyError, TypeError, ValueError, binascii.Error):
        raise TemplateError(tr("{what}: conteúdo inválido.", what=path)) from None


def plan(folder, tool, name, description="", base=None, options=None, files=None, find=None):
    """{caminho: conteúdo} de tudo o que vai ser criado."""
    base = base or next(iter(tool["bases"]))
    if base not in tool["bases"]:
        raise TemplateError(tr("Esta ferramenta não tem a base “{name}”.", name=base))
    options, files = options or {}, files or {}
    known = {o["id"]: o for o in tool["options"]}
    if not isinstance(options, dict) or not isinstance(files, dict) or set(options) - set(known):
        raise TemplateError(tr("Pedido inválido."))
    chosen = {k: check_value(o, options.get(k, o["default"])) for k, o in known.items()}
    values = {**variables(name, description), **{k: str(v).lower() if isinstance(v, bool) else str(v) for k, v in chosen.items()}}

    def part(*path):
        own = os.path.join(folder, *path) + "@" + base
        return own if os.path.isdir(own) else os.path.join(folder, *path)
    parts = _walk(os.path.join(folder, "bases", base)) + _walk(part("common"))
    for key, value in chosen.items():
        if value is True:
            parts += _walk(part("extras", key))
        elif known[key]["type"] == "choice":
            parts += _walk(os.path.join(part("extras", key), value))
    out, seen, size = {}, {}, 0

    def put(path, data, replace=False):
        nonlocal size
        pieces = [check_name(p) for p in path.split("/")]
        if any(p.lower() == ".git" for p in pieces):
            raise TemplateError(tr("{what}: conteúdo inválido.", what=path))
        key = "/".join(pieces).lower()
        if key in seen and not replace:
            raise TemplateError(tr("Há dois ficheiros para o mesmo sítio: {what}", what=path))
        if key in seen:
            path = seen[key]
        size += len(data)
        if size > MAX_BYTES or len(out) >= MAX_FILES:
            raise TemplateError(tr("O projeto é demasiado grande."))
        out[path], seen[key] = data, path

    for path, source in parts:
        with open(source, "rb") as file:
            data = file.read()
        if len(data) <= 1024 * 1024 and b"\0" not in data:
            try:
                data = render(data.decode("utf-8"), values, path, _ESCAPED).encode("utf-8")
            except UnicodeDecodeError:
                pass  # não é texto: fica como está
        put(render(path, values), data)
    for path, value in files.items():
        put(path, _content(value, path, find), replace=True)
    for path in seen:  # o mesmo nome não pode ser um ficheiro e uma pasta
        pieces = path.split("/")
        for i in range(1, len(pieces)):
            if "/".join(pieces[:i]) in seen:
                raise TemplateError(tr("Há dois ficheiros para o mesmo sítio: {what}", what=path))
    put(MARK, (json.dumps({"tool": tool["id"], "version": tool["version"], "base": base, "options": chosen},
                          ensure_ascii=False, indent=2) + "\n").encode("utf-8"), replace=True)
    return out


def create(folder, tool, parent, name, description="", base=None, options=None, files=None, git=False, find=None):
    name = check_name((name or "").strip())

    def write(work):
        for path, data in contents.items():
            target = os.path.join(work, *path.split("/"))
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(target, "xb") as file:
                file.write(data)
    contents = plan(folder, tool, name, description or "", base, options, files, find)
    return build(parent, name, write, git)


def folders(paths):
    """Uma árvore como a dos templates, para mostrar o que vai ser criado."""
    root = []
    for path in sorted(paths):
        nodes, pieces = root, path.split("/")
        for piece in pieces[:-1]:
            node = next((n for n in nodes if n["type"] == "dir" and n["name"] == piece), None)
            if not node:
                node = {"type": "dir", "name": piece, "note": "", "children": []}
                nodes.append(node)
            nodes = node["children"]
        nodes.append({"type": "file", "name": pieces[-1], "note": "", "content": ""})
    return root


# ---------- começar uma ferramenta nova ----------
def _starter_path(path):
    """Os nomes que começam por ponto estão guardados sem ele, para o Git e o pip não lhes mexerem."""
    return re.sub(r"^github/", ".github/", path.replace("gitignore.txt", ".gitignore"))


def starter(parent, name):
    from .paths import PACKAGE
    from .tree import slugify
    title = (name or "").strip()
    if not title or len(title) > 60:
        raise TemplateError(tr("Dá um nome à ferramenta."))
    tool_id = slugify(title)
    if not _ID.fullmatch(tool_id) or len(tool_id) > 40:
        raise TemplateError(tr("O nome da ferramenta tem de começar por uma letra."))
    source = os.path.join(PACKAGE, "starter")

    def write(work):
        for path, file in _walk(source):
            with open(file, encoding="utf-8") as f:
                text = f.read()
            quoted = json.dumps(title, ensure_ascii=False)[1:-1] if path.endswith(".json") else title
            text = text.replace("TOOL_ID", tool_id).replace("TOOL_NAME", quoted)
            target = os.path.join(work, *_starter_path(path).split("/"))
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(target, "x", encoding="utf-8", newline="\n") as f:
                f.write(text)
    return {**build(parent, "easytp-" + tool_id, write), "id": tool_id}
