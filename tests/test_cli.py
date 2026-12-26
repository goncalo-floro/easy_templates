import contextlib
import io
import json
import os
import re
import tempfile
import unittest
from unittest import mock

from easy_templates import cli, lang
from easy_templates.paths import ROOT
from easy_templates.store import Store


class CliTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = os.path.realpath(temp.name)
        self.mine = os.path.join(self.dir, "mine")
        self.addCleanup(lang.use, "pt")

    def run_cli(self, *args, lang="pt", answers=None, bundle=False):
        """Devolve (código, saída, erros). Com answers, responde às perguntas como numa janela de terminal."""
        general = os.path.join(ROOT, *(["docs", "templates.json"] if bundle else ["templates"]))
        out, err, left = io.StringIO(), io.StringIO(), list(answers or [])

        def reply(_=""):
            if not left:
                raise EOFError
            return left.pop(0)
        with mock.patch.dict(os.environ, {"EASY_TEMPLATES_LANG": lang}), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), \
                mock.patch.object(cli, "interactive", lambda: answers is not None), mock.patch("builtins.input", reply):
            code = cli.main(list(args), Store(general, self.mine))
        self.assertEqual(left, [], "sobraram respostas")
        return code, out.getvalue(), err.getvalue()

    def ok(self, *args, **options):
        code, out, err = self.run_cli(*args, **options)
        self.assertEqual((code, err), (0, ""), out)
        return out

    def test_new(self):
        self.assertIn("simulação", self.ok("new", "website", "Olá", "--in", self.dir, "--dry-run"))
        self.assertEqual(os.listdir(self.dir), [])
        self.ok("new", "website", "--in", self.dir, "Olá", "--desc", "Uma descrição", "--git")
        with open(os.path.join(self.dir, "Olá", "README.md"), encoding="utf-8") as file:
            self.assertEqual(file.read(), "# Olá\n\nUma descrição\n")
        self.assertTrue(os.path.isdir(os.path.join(self.dir, "Olá", ".git")))
        self.assertIn("Já existe", self.run_cli("new", "website", "Olá", "--in", self.dir)[2])
        self.assertEqual(self.run_cli("new", "website", "../x", "--in", self.dir)[0], 1)
        self.assertEqual(self.run_cli("new")[0], 2)

    def test_new_step_by_step(self):
        out = self.ok("new", answers=["Website", "Meu", "", self.dir, "n", "s"])
        self.assertIn("Projeto criado", out)
        self.assertTrue(os.path.isfile(os.path.join(self.dir, "Meu", "index.html")))
        self.ok("new", answers=["1", "Outro", "", self.dir, "n", "n"])
        self.assertFalse(os.path.exists(os.path.join(self.dir, "Outro")))

    def test_list_search_show(self):
        self.assertIn("website", self.ok("list"))
        self.assertIn("jogo-godot", self.ok("search", "JOGO", "godot", bundle=True))
        self.assertIn("jogo-godot", self.ok("search", "game", bundle=True, lang="en"))
        self.assertIn("Godot game", self.ok("show", "godot game", bundle=True, lang="en"))
        self.assertIn("--- README.md", self.ok("show", "website", "--content"))
        self.assertEqual(self.run_cli("search", "xyzxyz")[0], 1)
        self.assertIn("website?", self.run_cli("show", "websit")[2])

    def test_templates(self):
        text = os.path.join(self.dir, "main.txt")
        with open(text, "w", encoding="utf-8") as file:
            file.write("olá")
        self.ok("create", "Jogo 2D", "--tags", "jogo, 2d", "--add", "src/", "--add", "assets/sons/", "--add", "src/main.py", "--content", "src/main.py", text)
        self.ok("edit", "jogo-2d", "--name", "Jogo 3D", "--remove", "assets", "--rename", "src", "código", "--note", "código", "O jogo")
        with open(os.path.join(self.mine, "jogo-2d.json"), encoding="utf-8") as file:
            self.assertEqual(json.load(file), {"name": "Jogo 3D", "description": "", "tags": ["jogo", "2d"], "tree": [
                {"type": "dir", "name": "código", "note": "O jogo", "children": [{"type": "file", "name": "main.py", "note": "", "content": "olá"}]}]})
        self.assertEqual(self.run_cli("edit", "jogo-2d", "--remove", "nada")[0], 1)
        self.assertEqual(self.run_cli("edit", "jogo-2d", "--add", "código/")[0], 1)
        self.assertIn("copy website", self.run_cli("edit", "website", "--name", "X")[2])
        self.ok("copy", "jogo 3d")
        self.assertIn("Jogo 3D (cópia)", self.ok("list", "--mine"))
        self.assertIn("--yes", self.run_cli("delete", "jogo-2d")[2])
        self.ok("delete", "jogo-2d", answers=["n"])
        self.ok("export", "--all", "--out", os.path.join(self.dir, "out"))
        self.assertEqual(len(os.listdir(os.path.join(self.dir, "out"))), 2)
        exported = os.path.join(self.dir, "out", "jogo-2d.json")
        self.assertIn("--force", self.run_cli("export", "jogo-2d", "--out", exported)[2])
        self.ok("export", "jogo-2d", "--out", exported, "--force")
        self.ok("delete", "jogo-2d", "--yes")
        self.ok("import", exported)
        self.assertIn("jogo-3d ", self.ok("list", "--mine"))
        self.assertEqual(self.run_cli("import", exported, text)[0], 1)

    def test_editor(self):
        self.ok("create", answers=["Site", "Para a escola", "add docs/guia.md imagens/", "add docs", "content docs/guia.md", "# Guia", "", ".",
                                   'note docs "Tudo escrito"', "rename imagens fotos", "remove src", "tags web, escola", "asneira", 'add "a', "show", "save"])
        template = Store("", self.mine).get("mine", "site")
        self.assertEqual([n["name"] for n in template["tree"]], ["README.md", "docs", "fotos"])
        self.assertEqual(template["tree"][1]["children"][0]["content"], "# Guia\n\n")
        self.assertEqual((template["tags"], template["tree"][1]["note"]), (["web", "escola"], "Tudo escrito"))
        self.ok("edit", "site", answers=["remove docs", "cancel", "s"])
        self.assertEqual(Store("", self.mine).get("mine", "site"), template)

    def test_scan_and_from(self):
        for path in ("p/a/src", "p/a/assets", "p/b/src", "p/b/assets", "p/c/css"):
            os.makedirs(os.path.join(self.dir, path))
        projects = os.path.join(self.dir, "p")
        self.assertIn("1. a, b  (100% de semelhança média)", self.ok("scan", projects))
        self.ok("scan", projects, "--save", "1", "--name", "Os dois")
        self.assertIn("os-dois", self.ok("list", "--mine"))
        self.ok("scan", projects, answers=["2", ""])
        self.assertIn("  c ", self.ok("list", "--mine"))
        self.assertEqual(self.run_cli("scan", projects, "--save", "9")[0], 1)
        self.ok("from", os.path.join(projects, "a"), "--yes", "--name", "Do A")
        self.assertIn("do-a", self.ok("list", "--mine"))

    def test_help(self):
        general = self.ok("help")
        for name in cli.COMMANDS:
            self.assertTrue(hasattr(cli.Cli, "do_" + name.replace("-", "_")))
            self.assertIn("\n  " + name, general)
            for language in ("pt", "en"):
                text = self.ok("help", name, lang=language)
                self.assertEqual(self.ok(name, "--help", lang=language), text)
            # A ajuda e o comando têm de ter as mesmas opções.
            real = {o for a in cli.parser_for(name)._actions for o in a.option_strings if o.startswith("--")}
            shown = {o for flag, _ in cli.COMMANDS[name][4] for o in re.findall(r"--[a-z-]+", flag[0])}
            self.assertEqual(real, shown, name)
        self.assertIn("Usage", self.ok("help", lang="fr"))
        self.assertEqual(self.run_cli("nwe")[:2], (1, ""))
        self.assertEqual(self.run_cli("list", "--nada")[0], 2)
        self.assertIn("{{nome}}", self.ok("vars"))


if __name__ == "__main__":
    unittest.main()
