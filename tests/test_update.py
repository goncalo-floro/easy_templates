"""Atualizar a app: comparar versões, descarregar, trocar e voltar atrás."""
import hashlib
import io
import json
import os
import shutil
import tempfile
import unittest
import zipfile
from unittest import mock

from easy_templates import tools, update
from easy_templates.tree import TemplateError


def put(folder, files):
    for path, text in files.items():
        path = os.path.join(folder, *path.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as file:
            file.write(text)


def read(*path):
    with open(os.path.join(*path), encoding="utf-8") as file:
        return file.read()


APP = {"app/iniciar.py": "nova", "app/myTemplates/exemplo.json": "nova", "python/python312.dll": "nova", "Easy Templates.exe": "nova", "LEIA-ME.txt": "nova"}


class UpdateTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)
        put(self.dir, {**{k: "antiga" for k in APP}, "app/velho.py": "x", "app/myTemplates/meu.json": "meu", "app/tools/jogo.draft": "rascunho"})

    def release(self, tag="v9.0.0", digest=None, files=APP):
        data = io.BytesIO()
        with zipfile.ZipFile(data, "w") as archive:
            for path, text in files.items():
                archive.writestr("Easy Templates/" + path, text)
        data = data.getvalue()
        answer = {"tag_name": tag, "assets": [{"name": "easy_templates-9-windows.zip", "browser_download_url": "zip", "digest": "sha256:" + (digest or hashlib.sha256(data).hexdigest())}]}
        patch = mock.patch.object(tools, "download", lambda url, limit=0: data if url == "zip" else json.dumps(answer).encode())
        patch.start()
        self.addCleanup(patch.stop)

    def test_versions(self):
        for tag, newer in (("v9.0.0", True), ("v1.10.0", True), ("v1.0.9", False), ("v" + update.__version__, False)):
            self.release(tag)
            found = update.check()
            self.assertEqual((found["newer"], found["latest"], found["tag"]), (newer, tag[1:], tag), tag)
        self.release("experiência")
        with self.assertRaises(TemplateError):
            update.check()

    def test_only_a_version_is_installed(self):
        with mock.patch.object(update.subprocess, "run") as run:
            for tag in ("main", "v1; rm", "../x", ""):
                with self.assertRaises(TemplateError, msg=tag):
                    update.install_here(tag)
            self.assertFalse(run.called)
            run.return_value = mock.Mock(returncode=1, stderr="sem espaço", stdout="")
            with self.assertRaisesRegex(TemplateError, "sem espaço"):
                update.install_here("v9.0.0")

    def test_update_keeps_what_is_yours(self):
        self.release()
        update.swap(update.prepare(self.dir), self.dir)
        self.assertEqual({read(self.dir, *p.split("/")) for p in APP if "myTemplates" not in p}, {"nova"})
        self.assertEqual((read(self.dir, "app", "myTemplates", "meu.json"), read(self.dir, "app", "tools", "jogo.draft")), ("meu", "rascunho"))
        self.assertFalse(os.path.exists(os.path.join(self.dir, "app", "velho.py")))
        self.assertEqual(read(self.dir, "app", "myTemplates", "exemplo.json"), "antiga")
        update.clean(self.dir)
        self.assertEqual(sorted(os.listdir(self.dir)), sorted(update.PARTS))

    def test_a_failure_changes_nothing(self):
        self.release()
        new, real = update.prepare(self.dir), os.rename
        for stop in range(1, 8):
            calls = []

            def rename(a, b):
                calls.append(a)
                if len(calls) == stop:
                    raise PermissionError("preso")
                real(a, b)
            with mock.patch.object(update.os, "rename", rename), self.assertRaises(PermissionError):
                update.swap(new, self.dir, 0)
            self.assertEqual({read(self.dir, *p.split("/")) for p in APP}, {"antiga"}, stop)
            self.assertEqual(read(self.dir, "app", "myTemplates", "meu.json"), "meu")

    def test_bad_downloads(self):
        for options in ({"digest": "0" * 64}, {"files": {"app/x": "x"}}, {"tag": "v" + update.__version__}):
            self.release(**options)
            with self.assertRaises(TemplateError, msg=options):
                update.prepare(self.dir)
            self.assertEqual(read(self.dir, "app", "iniciar.py"), "antiga")


if __name__ == "__main__":
    unittest.main()
