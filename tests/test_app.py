import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

from easy_templates import scanner
from easy_templates.builder import create_project
from easy_templates.server import ROOT, make_server
from easy_templates.store import Store
from easy_templates.tree import TemplateError, clean_template


def folder(name, *children):
    return {"type": "dir", "name": name, "children": list(children)}


def file(name, content=""):
    return {"type": "file", "name": name, "content": content}


def template(*tree):
    return clean_template({"name": "T", "tree": list(tree)})


class Base(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = temp.name

    def make(self, *paths):
        for path in paths:
            full = os.path.join(self.dir, path)
            os.makedirs(full if path.endswith("/") else os.path.dirname(full), exist_ok=True)
            if not path.endswith("/"):
                open(full, "w").close()


class BuilderTest(Base):
    def test_creates_structure_and_fills_variables(self):
        t = template(folder("src", folder("{{slug}}")), file("README.md", "# {{nome}}\n{{descricao}}"),
                     file("package.json", '{"d": "{{descricao}}"}'))
        path = create_project(t, self.dir, "Olá Mundo", 'com "aspas"')["path"]
        self.assertTrue(os.path.isfile(os.path.join(path, "src", "ola-mundo", ".gitkeep")))
        with open(os.path.join(path, "README.md"), encoding="utf-8") as f:
            self.assertEqual(f.read(), '# Olá Mundo\ncom "aspas"')
        with open(os.path.join(path, "package.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["d"], 'com "aspas"')
        self.assertEqual(os.listdir(self.dir), ["Olá Mundo"])

    def test_never_overwrites(self):
        self.make("X/meu.txt")
        with self.assertRaises(TemplateError):
            create_project(template(file("a")), self.dir, "X")
        self.assertEqual(os.listdir(os.path.join(self.dir, "X")), ["meu.txt"])

    def test_rejects_unsafe_names(self):
        for name in ("..", "../x", "a/b", "a\\b", "", "CON", "a.", "x:y"):
            with self.subTest(name), self.assertRaises(TemplateError):
                create_project(template(), self.dir, name)
            with self.subTest(name), self.assertRaises(TemplateError):
                template(file(name))
        with self.assertRaises(TemplateError):  # inseguro só depois de preenchido
            create_project(template(folder("{{descricao}}")), self.dir, "ok", "../../fora")
        self.assertEqual(os.listdir(self.dir), [])

    def test_all_shipped_templates_work(self):
        store = Store(os.path.join(ROOT, "templates"), os.path.join(ROOT, "myTemplates"))
        found, warnings = store.list()
        self.assertEqual(warnings, [])
        self.assertTrue(found)
        for t in found:
            create_project(t, self.dir, t["source"] + "-" + t["id"], "Descrição")


class SiteTest(Base):
    def test_site_templates_work_and_hide_project_names(self):
        with open(os.path.join(ROOT, "docs", "templates.json"), encoding="utf-8") as f:
            templates = json.load(f)
        self.assertEqual(len({t["id"] for t in templates}), len(templates))
        for t in templates:
            self.assertNotIn("Baseado", t["description"])
            create_project(clean_template(t), self.dir, t["id"], "Descrição")


class StoreTest(Base):
    def test_save_update_delete(self):
        store = Store(os.path.join(self.dir, "g"), os.path.join(self.dir, "m"))
        first, second = store.save({"name": "Ação", "tree": []}), store.save({"name": "Ação", "tree": []})
        self.assertEqual((first["id"], second["id"]), ("acao", "acao-2"))
        store.save({"name": "Novo", "tree": [folder("a")]}, "acao")
        self.assertEqual(store.get("mine", "acao")["name"], "Novo")
        store.delete("acao")
        self.make("m/mau.json")
        found, warnings = store.list()
        self.assertEqual([t["id"] for t in found], ["acao-2"])
        self.assertEqual(len(warnings), 1)
        with self.assertRaises(TemplateError):
            store.delete("../g/x")


class ScannerTest(Base):
    def test_groups_similar_projects(self):
        self.make("a/assets/x.png", "a/src/player/p.gd", "a/project.godot", "a/proj_files/",
                  "b/assets/", "b/src/menus/", "b/project.godot", "b/proj-files/", "b/node_modules/lixo/",
                  "c/css/s.css", "c/index.html")
        groups = scanner.scan(self.dir)
        self.assertEqual([g["projects"] for g in groups], [["a", "b"], ["c"]])
        names = [n["name"] for n in groups[0]["template"]["tree"]]
        self.assertEqual(names, ["assets", "proj_files", "src", "project.godot"])
        clean_template(groups[0]["template"])


class ServerTest(Base):
    def setUp(self):
        super().setUp()
        self.server = make_server(0, os.path.join(self.dir, "mine"))
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def post(self, action, data, **headers):
        request = urllib.request.Request(f"http://127.0.0.1:{self.server.server_port}/api/{action}",
                                         json.dumps(data).encode(), {"X-Token": self.server.token, **headers})
        try:
            with urllib.request.urlopen(request) as response:
                return response.status, json.load(response)
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.load(error)

    def test_save_then_create(self):
        _, saved = self.post("save", {"template": {"name": "Meu", "tree": [folder("src")]}})
        status, result = self.post("create", {"source": "mine", "id": saved["id"], "parent": self.dir, "name": "P"})
        self.assertEqual(status, 200)
        self.assertTrue(os.path.isdir(os.path.join(result["path"], "src")))

    def test_folder_window_exists_only_in_the_app(self):
        self.assertFalse(self.post("templates", {})[1]["native"])
        self.assertEqual(self.post("pick", {})[0], 400)
        self.server.pick_folder = lambda start: start + "/escolhida"
        self.assertTrue(self.post("templates", {})[1]["native"])
        self.assertEqual(self.post("pick", {"path": "/a"}), (200, {"path": "/a/escolhida"}))

    def test_errors_in_the_language_of_the_person(self):
        self.assertEqual(self.post("browse", {"path": "/nao-existe"})[1]["error"], "Essa pasta não existe.")
        self.assertEqual(self.post("browse", {"path": "/nao-existe"}, **{"X-Lang": "de"})[1]["error"], "Diesen Ordner gibt es nicht.")
        self.assertEqual(self.post("browse", {"path": "/nao-existe"}, **{"X-Lang": "it"})[1]["error"], "That folder doesn't exist.")

    def test_refuses_other_sites_and_bad_input(self):
        self.assertEqual(self.post("templates", {}, **{"X-Token": "x"})[0], 403)
        self.assertEqual(self.post("templates", {}, Host="mau.example")[0], 403)
        self.assertEqual(self.post("create", {})[0], 400)
        self.assertEqual(self.post("open", {"path": "/"})[0], 400)


class LanguageTest(unittest.TestCase):
    def test_every_text_is_translated(self):
        with open(os.path.join(ROOT, "docs", "lang.js"), encoding="utf-8") as f:
            source = f.read()
        texts = json.loads(source[source.index("{"):source.rindex("}") + 1])
        used = set()
        for folder_name, names in (("docs", ["app.js", "local.js", "tools.js"]), ("easy_templates", os.listdir(os.path.join(ROOT, "easy_templates")))):
            for name in names:
                if name.endswith((".js", ".py")):
                    with open(os.path.join(ROOT, folder_name, name), encoding="utf-8") as f:
                        used.update(re.findall(r'\b(?:tr|fail)\("([^"\\\n]+)"', f.read()))
        with open(os.path.join(ROOT, "docs", "templates.json"), encoding="utf-8") as f:
            used.update(t["description"] for t in json.load(f))
        self.assertGreater(len(used), 100)
        with open(os.path.join(ROOT, "docs", "app.js"), encoding="utf-8") as f:
            script = f.read()
        same = {"myTemplates"}  # não se traduz
        loose = [t for t in texts if t not in same and re.search(r"(?<!tr\()" + re.escape(json.dumps(t, ensure_ascii=False)), script)]
        self.assertEqual(loose, [])
        self.assertEqual([t for t in used if t not in texts], [])
        self.assertTrue(all(len(t) == 4 and all(t) for t in texts.values()))


class StartTest(unittest.TestCase):
    def start(self, port):
        process = subprocess.Popen([sys.executable, os.path.join(ROOT, "main.py"), "--no-browser", "--port", str(port)],
                                   stdout=subprocess.PIPE, text=True, cwd=tempfile.gettempdir())
        self.addCleanup(process.stdout.close)
        self.addCleanup(process.wait)
        self.addCleanup(process.kill)
        return process.stdout.readline().split()[3]

    def test_opening_twice_uses_another_port(self):
        first = self.start(0)
        second = self.start(int(first.rstrip("/").rpartition(":")[2]))
        self.assertNotEqual(first, second)
        for url in (first, second):
            with urllib.request.urlopen(url) as page:
                self.assertIn(b"Easy Templates", page.read())


if __name__ == "__main__":
    unittest.main()
