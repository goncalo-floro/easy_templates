import base64
import contextlib
import io
import json
import os
import shutil
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import zipfile
from unittest import mock

from easy_templates import cli, tools
from easy_templates.server import make_server
from easy_templates.tree import TemplateError

PNG = b"\x89PNG\r\n\x1a\n\0\0"


def put(root, files):
    for path, data in files.items():
        target = os.path.join(root, *path.split("/"))
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "wb") as file:
            file.write(data if isinstance(data, bytes) else data.encode())


def read(*path):
    with open(os.path.join(*path), "rb") as file:
        return file.read()


def manifest(**changes):
    return json.dumps({"easytp": 1, "id": "jogo", "name": {"pt": "Jogo", "en": "Game"}, "version": "1", "bases": {"godot": "Godot", "web": "Web"},
                       "options": {"vidas": {"type": "number", "name": "Vidas", "min": 1, "max": 9, "default": 3}, "voar": {"name": "Voar"},
                                   "cor": {"type": "choice", "name": "Cor", "choices": {"azul": "Azul", "verde": "Verde"}}}, **changes})


FILES = {"tool.json": manifest(), "ui/index.html": "<p>olá</p>", "bases/godot/src/jogo.gd": 'var nome = "{{nome}}" # {{vidas}} {{cor}} {{voar}} {{outra}}',
         "bases/godot/src/boneco.png": PNG, "bases/web/src/index.html": "{{nome}}", "common/assets/sprites/a.png": PNG, "extras/voar/src/asas.gd": "asas", "extras/cor/verde/src/cor.gd": "verde", "extras/cor/azul/src/cor.gd": "azul"}


def package(files, top="repo-abc/"):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        for path, data in files.items():
            archive.writestr(top + path, data)
    return out.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = os.path.realpath(temp.name)
        self.source, self.root = os.path.join(self.dir, "fonte"), os.path.join(self.dir, "tools")
        put(self.source, FILES)
        self.tools = tools.Tools(self.root, cli.COMMANDS)

    def install(self):
        return self.tools.install({"kind": "folder", "path": self.source})

    def create(self, name="Meu", **options):
        return tools.create(self.tools.folder("jogo"), self.tools.get("jogo"), self.dir, name, **options)["path"]


class ProjectTest(Base):
    def test_base_common_and_extras_together(self):
        self.install()
        path = self.create('Olá', options={"voar": True, "vidas": 5})
        self.assertEqual(sorted(os.listdir(path)), [".easytp.json", "assets", "src"])
        self.assertEqual(sorted(os.listdir(os.path.join(path, "src"))), ["asas.gd", "boneco.png", "cor.gd", "jogo.gd"])
        self.assertEqual(read(path, "src", "jogo.gd").decode(), 'var nome = "Olá" # 5 azul true {{outra}}')
        self.assertEqual((read(path, "src", "boneco.png"), read(path, "assets", "sprites", "a.png")), (PNG, PNG))
        self.assertEqual(json.loads(read(path, ".easytp.json"))["options"], {"vidas": 5, "voar": True, "cor": "azul"})
        self.assertEqual((read(path, "src", "cor.gd"), read(self.create("V", options={"cor": "verde"}), "src", "cor.gd")), (b"azul", b"verde"))
        with self.assertRaises(TemplateError):
            self.create("Olá")
        self.assertFalse(os.path.exists(os.path.join(self.create("Outro", base="web"), "src", "asas.gd")))

    def test_a_base_with_its_own_parts(self):
        put(self.source, {"common@web/web.txt": "só na web", "extras/voar@web/.gitkeep": "", "extras/cor@web/azul/azul.css": "azul"})
        files = tools.plan(self.source, tools.read(self.source), "Teste", base="web", options={"voar": True, "cor": "azul"})
        self.assertEqual(set(files), {"src/index.html", "web.txt", "azul.css", ".easytp.json"})
        files = tools.plan(self.source, tools.read(self.source), "Teste", base="godot", options={"voar": True})
        self.assertIn("src/asas.gd", files)
        self.assertNotIn("web.txt", files)

    def test_files_from_the_interface(self):
        self.install()
        path = self.create(files={"src/jogo.gd": "{{nome}}", "assets/sprites/b.png": {"base64": base64.b64encode(PNG).decode()}, "solto.txt": "x"})
        self.assertEqual(read(path, "solto.txt"), b"x")
        self.assertEqual((read(path, "src", "jogo.gd"), read(path, "assets", "sprites", "b.png")), (b"{{nome}}", PNG))
        for i, bad in enumerate([{"": ""}, {"src/../../fora": ""}, {"src/.git/config": ""}, {"assets/a": {"base64": "*"}}, {"assets/a": 3}, {"src/con.txt": ""},
                                 {"src//a": ""}, {"src/x": "", "src/x/y": ""}, {"/src/a": ""}, {"src/a\\b": ""}]):
            with self.assertRaises(TemplateError, msg=bad):
                self.create(f"mau{i}", files=bad)
            self.assertFalse(os.path.exists(os.path.join(self.dir, f"mau{i}")))

    def test_bad_options(self):
        self.install()
        for bad in ({"vidas": 0}, {"vidas": True}, {"vidas": "3"}, {"cor": "rosa"}, {"voar": 1}, {"x": 1}):
            with self.assertRaises(TemplateError, msg=bad):
                self.create(options=bad)
        with self.assertRaises(TemplateError):
            self.create(base="unity")

    def test_two_parts_never_fight_for_a_file(self):
        put(self.source, {"extras/voar/src/JOGO.gd": "x"})
        self.install()
        self.create("sem")
        with self.assertRaisesRegex(TemplateError, "mesmo sítio"):
            self.create("com", options={"voar": True})


class InstallTest(Base):
    def test_a_linked_folder_shows_changes_and_is_never_deleted(self):
        self.assertTrue(self.install()["linked"])
        put(self.source, {"tool.json": manifest(version="2")})
        self.assertEqual(self.tools.list()[0][0]["version"], "2")
        self.tools.remove("jogo")
        self.assertEqual((self.tools.list(), os.path.exists(os.path.join(self.source, "tool.json"))), (([], []), True))

    def test_files_stay_where_they_are(self):
        self.install()
        put(self.dir, {"fotos/a.png": PNG, "fotos/sub/b.png": PNG, "segredo.txt": "x"})
        path = os.path.join(self.dir, "fotos", "a.png")
        [chosen] = self.tools.allow("jogo", [path])
        self.assertEqual((chosen["name"], self.tools.allow("jogo", [path]), self.tools.file("jogo", chosen["file"])), ("a.png", [chosen], path))
        self.assertNotIn(self.dir, json.dumps(chosen))
        project = tools.create(self.tools.folder("jogo"), self.tools.get("jogo"), self.dir, "P", files={"assets/x.png": {"file": chosen["file"]}}, find=lambda c: self.tools.file("jogo", c))["path"]
        self.assertEqual(read(project, "assets", "x.png"), PNG)
        self.assertEqual(sorted(self.tools.near("jogo", chosen["file"], ["sub/b.png", "nada.png"])), ["sub/b.png"])
        for bad in ("../segredo.txt", "/etc/passwd", "sub/../../segredo.txt"):
            with self.assertRaises(TemplateError, msg=bad):
                self.tools.near("jogo", chosen["file"], [bad])
        os.remove(path)
        for code in (chosen["file"], "inventado", None, path):
            with self.assertRaises(TemplateError):
                self.tools.file("jogo", code)
        self.assertEqual(len(self.tools.list()[0]), 1)

    def test_drafts(self):
        self.install()
        self.assertEqual(self.tools.draft("jogo"), "")
        self.tools.save_draft("jogo", "olá\r\n")
        self.tools.save_draft("jogo", "olá 2")
        self.assertEqual((self.tools.draft("jogo"), sorted(os.listdir(self.root)), len(self.tools.list()[0])), ("olá 2", ["jogo.draft", "jogo.json"], 1))
        for bad in ("../x", "nada", None):
            with self.assertRaises(TemplateError):
                self.tools.save_draft(bad, "x")
        self.tools.remove("jogo")
        self.install()
        self.assertEqual(self.tools.draft("jogo"), "olá 2")

    def test_from_github(self):
        source = {"kind": "repo", "repo": "ana/jogo", "ref": "HEAD"}
        patch = mock.patch.object(tools, "released", lambda repo: "refs/tags/v2")  # instala a última release, e não o ramo
        patch.start()
        self.addCleanup(patch.stop)
        with mock.patch.object(tools, "download", return_value=package(FILES)) as download:
            self.assertEqual(self.tools.install(source)["source"], "ana/jogo")
        download.assert_called_once_with("https://codeload.github.com/ana/jogo/zip/refs/tags/v2")
        # Uma atualização estragada deixa ficar a que lá estava
        for bad in (b"nada", package({"tool.json": "{"}), package({**FILES, "../../fora.txt": "x"}), package({**FILES, "tool.json": manifest(id="list")}), package({**FILES, "tool.json": manifest(easytp=2)})):
            with mock.patch.object(tools, "download", return_value=bad), self.assertRaises(TemplateError):
                self.tools.install(source)
            self.assertEqual((os.listdir(self.root), self.tools.has("jogo")), (["jogo"], True))
        self.assertFalse(os.path.exists(os.path.join(self.dir, "fora.txt")))
        self.create()
        self.tools.remove("jogo")
        self.assertEqual(os.listdir(self.root), [])

    def test_latest_release(self):
        page = "https://github.com/ana/jogo/releases"
        for url, ref in ((page + "/tag/v1.2", "refs/tags/v1.2"), (page, "HEAD"), (page + "/tag/../../x", "HEAD"), ("https://mau.example/releases/tag/v1", "HEAD")):
            with mock.patch.object(tools.urllib.request, "urlopen") as urlopen:
                urlopen.return_value.__enter__.return_value.geturl.return_value = url
                self.assertEqual(tools.released("ana/jogo"), ref, url)
        with mock.patch.object(tools.urllib.request, "urlopen", side_effect=OSError("sem rede")), self.assertRaises(TemplateError):
            tools.released("ana/jogo")

    def test_updates(self):
        web, ref = {}, "b" * 40
        raw = "https://raw.githubusercontent.com/ana/jogo/{}/tool.json"

        def download(url, limit=0):
            if url not in web:
                raise tools.NotFound("x")
            return web[url]
        with mock.patch.object(tools, "download", download), mock.patch.object(tools, "released", lambda repo: "HEAD"):
            web["https://codeload.github.com/ana/jogo/zip/HEAD"] = package(FILES)
            self.tools.install({"kind": "repo", "repo": "ana/jogo", "ref": "HEAD"})
            self.assertEqual(self.tools.updates(), [])  # sem internet
            for version, found in (("1", False), ("0.9", False), ("1.10", True)):
                web[raw.format("HEAD")] = manifest(version=version).encode()
                self.assertEqual(bool(self.tools.updates()), found, version)
            # Se estiver aprovada, só conta a versão que foi aprovada
            web[tools.APPROVED] = json.dumps({"jogo": {"repo": "Ana/jogo", "ref": ref}}).encode()
            web[raw.format(ref).replace("ana", "Ana")] = manifest(version="1.5").encode()
            web[f"https://codeload.github.com/Ana/jogo/zip/{ref}"] = package({**FILES, "tool.json": manifest(version="1.5")})
            [new] = self.tools.updates()
            self.assertEqual((new["version"], new["latest"]), ("1", "1.5"))
            self.assertEqual(self.tools.install(new["from"])["version"], "1.5")
            self.assertEqual(self.tools.updates(), [])
        self.tools.remove("jogo")
        self.install()
        self.assertEqual(self.tools.updates(), [])  # uma pasta da pessoa nunca se atualiza sozinha

    def test_approved_list_is_tied_to_a_version(self):
        ref = "a" * 40
        with mock.patch.object(tools, "download", return_value=json.dumps({"jogo": {"repo": "ana/jogo", "ref": ref}, "solto": {"repo": "ana/x", "ref": "main"}}).encode()):
            self.assertEqual(self.tools.resolve("jogo")["ref"], ref)
            with self.assertRaises(TemplateError):
                self.tools.resolve("solto")
        with mock.patch.object(tools, "download", side_effect=tools.NotFound("x")):
            self.assertEqual(tools.available(), [])

    def test_where_it_comes_from(self):
        for text in ("ana/jogo", "https://github.com/ana/jogo", "https://github.com/ana/jogo.git"):
            for listed, kind in (({}, "repo"), ({"jogo": {"repo": "Ana/jogo", "ref": "a" * 40}}, "approved")):
                with mock.patch.object(tools, "download", return_value=json.dumps(listed).encode()):
                    found = self.tools.resolve(text)
                self.assertEqual((found["repo"].lower(), found["kind"]), ("ana/jogo", kind))
        self.assertEqual(self.tools.resolve(self.source), {"kind": "folder", "path": self.source})
        for text in ("", None, "a b", "ana/..", "https://mau.example/ana/jogo"):
            with self.assertRaises(TemplateError, msg=text):
                self.tools.resolve(text)

    def test_bad_manifests(self):
        for change in ({"id": "Jogo"}, {"id": "../x"}, {"name": ""}, {"bases": {}}, {"bases": {"unity": "Unity"}}, {"options": {"git": {"name": "x"}}},
                       {"options": {"a": {"name": "x", "type": "date"}}}, {"options": {"a": {"name": "x", "default": 3}}}, {"options": []}, {"version": None}):
            put(self.source, {"tool.json": manifest(**change)})
            with self.assertRaises(TemplateError, msg=change):
                self.install()


class ToolCommandTest(Base):
    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(cli, "TOOLS", self.root), mock.patch.object(cli, "available", lambda: []), mock.patch.dict(os.environ, {"EASY_TEMPLATES_LANG": "pt"}), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), mock.patch.object(cli, "interactive", lambda: False):
            return cli.main(list(args)), out.getvalue(), err.getvalue()

    def test_new_tool_works_straight_away(self):
        code, out, err = self.run_cli("new-tool", 'O meu "RPG"', "--in", self.dir)
        self.assertEqual((code, err), (0, ""))
        self.assertIn("easytp o-meu-rpg", out)
        self.assertIn('O meu "RPG"', self.run_cli("tools")[1])
        self.assertIn("--message TEXTO", self.run_cli("o-meu-rpg", "help")[1])
        self.assertEqual(self.run_cli("o-meu-rpg", "new", "P", "--in", self.dir, "--notes", "--message", "Oi")[0], 0)
        self.assertEqual(read(self.dir, "P", "message.txt"), b"Oi\n")
        self.assertEqual(sorted(os.listdir(os.path.join(self.dir, "P"))), [".easytp.json", "NOTES.md", "README.md", "images", "message.txt"])
        self.assertTrue(os.path.isfile(os.path.join(self.dir, "easytp-o-meu-rpg", ".github", "workflows", "verificar.yml")))

    PROGRAM = {"package.json": '{"bin": {"x": "x.mjs"}}', "x.mjs": "console.log(process.argv.slice(2).join('+'), process.env.EASYTP_COMMAND); process.exit(3)"}
    ABLE = {"can": [{"pt": "Saltar", "en": "Jump"}], "commands": {"check": {"use": "JOGO.json", "about": {"pt": "Ver erros", "en": "Find mistakes"}, "options": {"--deep": {"arg": "N", "about": "Mais"}}, "examples": ["check a.json"]}, "new": {"about": "Fazer", "examples": ["new a.json"]}}}

    def test_what_a_tool_can_do(self):
        put(self.source, {**self.PROGRAM, "tool.json": manifest(**self.ABLE)})
        self.assertEqual(self.run_cli("install", self.source)[0], 0)
        out = self.run_cli("tools")[1]
        self.assertIn("- Saltar", out)
        self.assertIn("uma pasta tua", out)
        self.assertIn("check, new", out)
        for args in (("help", "jogo", "check"), ("jogo", "help", "check"), ("jogo", "check", "--help")):
            self.assertIn("--deep N  Mais", self.run_cli(*args)[1], args)
        self.assertIn("jogo [COMANDO]", self.run_cli("help")[1])
        self.assertIn("1", self.run_cli("jogo", "--version")[1])
        self.assertEqual(self.run_cli("help", "jogo", "voar")[0], 1)
        for change in ({"can": "x"}, {"can": ["\x1b[2J"]}, {"commands": {"help": {"about": "x"}}}, {"commands": {"check": {}}}, {"commands": {"check": {"about": "x", "options": {"mau": {"about": "x"}}}}}):
            put(self.source, {"tool.json": manifest(**change)})
            with self.assertRaises(TemplateError, msg=change):
                tools.read(self.source)

    @unittest.skipUnless(shutil.which("node"), "sem Node")
    def test_only_verified_tools_run(self):
        put(self.source, {**self.PROGRAM, "tool.json": manifest(**self.ABLE)})
        self.assertEqual(self.run_cli("install", self.source)[0], 0)
        self.assertEqual(self.run_cli("jogo", "check", "a.json")[0], 3)  # uma pasta da própria pessoa
        self.assertEqual(self.run_cli("jogo", "new", "a.json")[0], 3)  # um ficheiro é para a ferramenta, um nome é para o Easy Templates
        self.assertEqual(self.run_cli("jogo", "new", "X", "--in", self.dir)[0], 0)
        files = {**FILES, **self.PROGRAM, "tool.json": manifest(**self.ABLE), "jogo.verified": "x", ".verified": "x"}
        with mock.patch.object(tools, "download", return_value=package(files)), mock.patch.object(tools, "released", return_value="HEAD"):
            self.tools.install({"kind": "repo", "repo": "ana/jogo", "ref": "HEAD"})
            self.assertEqual(self.run_cli("jogo", "check", "a.json")[0], 1)
            self.tools.install({"kind": "approved", "id": "jogo", "repo": "ana/jogo", "ref": "a" * 40})
            self.assertEqual(self.run_cli("jogo", "check", "a.json")[0], 3)
            self.tools.install({"kind": "repo", "repo": "ana/jogo", "ref": "HEAD"})
            self.assertFalse(self.tools.verified("jogo"))
        put(self.source, {"package.json": '{"bin": {"x": "../fora.mjs"}}'})
        put(self.dir, {"fora.mjs": ""})
        self.run_cli("install", self.source)
        self.assertEqual(self.run_cli("jogo", "check")[0], 1)

    def test_list_says_the_status(self):
        put(self.source, {"tool.json": manifest(**self.ABLE)})
        entry = {"repo": "ana/jogo", "ref": "a" * 40, "version": "2", "name": "Jogo", "can": ["Saltar"], "commands": {"check": "Ver"}}
        with mock.patch.object(tools, "download", return_value=json.dumps({"jogo": entry, "mau": {**entry, "can": 3}}).encode()):
            listed = tools.available()
        self.assertEqual((listed[0]["can"], listed[0]["commands"]["check"]["about"], listed[1]["can"]), (["Saltar"], "Ver", []))

        def shown(*args):
            out = io.StringIO()
            with mock.patch.object(cli, "TOOLS", self.root), mock.patch.object(cli, "available", lambda: listed), mock.patch.dict(os.environ, {"EASY_TEMPLATES_LANG": "pt"}), contextlib.redirect_stdout(out), contextlib.redirect_stderr(out), mock.patch.object(cli, "interactive", lambda: False):
                cli.main(list(args))
            return out.getvalue()
        self.assertIn("[por instalar]", shown("tools"))
        self.assertIn("easytp install jogo", shown("jogo", "check"))
        self.assertIn("easytp install jogo", shown("help", "jogo"))
        with mock.patch.object(tools, "download", return_value=package(FILES)):
            self.tools.install({"kind": "approved", **listed[0]})
        self.assertIn("instalada, há a 2", shown("tools"))
        self.assertIn("1 com versão nova", shown("tools", "--short"))

    def test_commands(self):
        self.assertEqual(self.run_cli("install", self.source)[0], 0)
        self.assertIn("jogo.gd", self.run_cli("jogo", "new", "X", "--dry-run")[1])
        self.assertEqual(self.run_cli("jogo", "new", "X", "--in", self.dir, "--vidas", "4", "--voar", "--cor", "verde", "--base", "godot")[0], 0)
        self.assertIn(b"4 verde true", read(self.dir, "X", "src", "jogo.gd"))
        for bad, code in ((("jogo", "new"), 2), (("jogo", "new", "Y", "--vidas", "muitas"), 2), (("jogo", "voar"), 1), (("jgo",), 1), (("install", "ana/jogo"), 1), (("uninstall", "jogo"), 1)):
            self.assertEqual(self.run_cli(*bad)[0], code, bad)
        self.assertEqual(self.run_cli("uninstall", "jogo", "--yes")[0], 0)
        self.assertEqual(self.run_cli("jogo")[0], 1)


    def test_update(self):
        new = {"id": "jogo", "name": "Jogo", "version": "1", "latest": "2", "from": {}}
        app = {"version": "1.0", "latest": "2.0", "newer": True, "tag": "v2.0"}
        with mock.patch.object(tools.Tools, "updates", lambda s: [new]), mock.patch.object(tools.Tools, "install") as tool, \
                mock.patch.object(cli.update, "check", lambda: app), mock.patch.object(cli.update, "install_here") as here:
            self.assertEqual(self.run_cli("update", "--check")[1].splitlines(), ["Jogo: 1 -> 2", "Easy Templates: 1.0 -> 2.0"])
            self.assertFalse(tool.called or here.called)
            self.assertEqual(self.run_cli("update")[0], 0)
            tool.assert_called_once_with({})
            here.assert_called_once_with("v2.0")
        self.assertEqual(self.run_cli("update", "jogo")[0], 1)  # não está instalada


class ToolServerTest(Base):
    def setUp(self):
        super().setUp()
        self.install()
        self.server = make_server(0, os.path.join(self.dir, "mine"), self.root)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def get(self, path):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{self.server.server_port}{path}") as answer:
                return answer.status, answer.headers
        except urllib.error.HTTPError as error:
            with error:
                return error.code, error.headers

    def test_only_chosen_files_are_served(self):
        put(self.dir, {"a.png": PNG, "b.png": PNG})
        [chosen] = self.server.tools.allow("jogo", [os.path.join(self.dir, "a.png")])
        status, headers = self.get("/tools/jogo/files/" + chosen["file"])
        self.assertEqual((status, headers["Content-Type"].split(";")[0], headers["Content-Security-Policy"][:7]), (200, "image/png", "sandbox"))
        for bad in ("x", "b.png", "..%2f..%2fb.png", ""):
            self.assertEqual(self.get("/tools/jogo/files/" + bad)[0], 404)

    def test_the_interface_is_isolated(self):
        status, headers = self.get("/tools/jogo/ui/index.html")
        self.assertEqual(status, 200)
        self.assertTrue(headers["Content-Security-Policy"].startswith("sandbox allow-scripts"))
        self.assertNotIn("allow-same-origin", headers["Content-Security-Policy"])
        self.assertEqual(self.get("/tools/jogo/common/assets/sprites/a.png")[1]["Content-Type"].split(";")[0], "image/png")
        put(self.dir, {"segredo.txt": "x"})
        for path in ("/tools/jogo/tool.json", "/tools/jogo/ui/../tool.json", "/tools/jogo/ui/%2e%2e/tool.json", "/tools/jogo/ui/..%2f..%2f..%2fsegredo.txt", "/tools/nada/ui/index.html",
                     "/tools/..%2f/ui/index.html", "/tools/jogo/ui", "/tools/"):
            self.assertEqual(self.get(path)[0], 404, path)
        if hasattr(os, "symlink") and os.name != "nt":
            os.symlink(os.path.join(self.dir, "segredo.txt"), os.path.join(self.source, "ui", "atalho.txt"))
            self.assertEqual(self.get("/tools/jogo/ui/atalho.txt")[0], 404)
