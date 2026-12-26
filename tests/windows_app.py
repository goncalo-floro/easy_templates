"""Abre o Easy Templates.exe num Windows a sério e usa-o. Uso: python tests/windows_app.py PASTA_DA_APLICACAO"""
import hashlib
import http.server
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import zipfile

from playwright.sync_api import expect, sync_playwright

folder = os.path.abspath(sys.argv[1])
env = {**os.environ, "EASY_TEMPLATES_TEST_PORT": "9333"}


# Uma release a fingir: esta mesma aplicação, com o número 9.9.9
version_file = os.path.join("app", "easy_templates", "__init__.py")
package, answers = io.BytesIO(), {}
with zipfile.ZipFile(package, "w", zipfile.ZIP_DEFLATED) as file:
    for base, _, names in os.walk(folder):
        for name in names:
            path = os.path.join(base, name)
            inside = os.path.relpath(path, folder)
            with open(path, "rb") as source:
                data = b'__version__ = "9.9.9"\n' if inside == version_file else source.read()
            file.writestr("Easy Templates/" + inside.replace(os.sep, "/"), data)


class Releases(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(answers[self.path])

    def log_message(self, *args):
        pass


releases = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Releases)
address = f"http://127.0.0.1:{releases.server_port}"
answers["/app.zip"] = package.getvalue()
answers["/latest"] = json.dumps({"tag_name": "v9.9.9", "assets": [{"name": "easy_templates-9.9.9-windows.zip", "browser_download_url": address + "/app.zip",
                                                                    "digest": "sha256:" + hashlib.sha256(package.getvalue()).hexdigest()}]}).encode()
threading.Thread(target=releases.serve_forever, daemon=True).start()
env["EASY_TEMPLATES_TEST_RELEASES"] = address + "/latest"
app = subprocess.Popen([os.path.join(folder, "Easy Templates.exe")], env=env, cwd=tempfile.gettempdir())
try:
    with sync_playwright() as p, tempfile.TemporaryDirectory() as home:
        def windows():
            command = "(Get-Process | Where-Object MainWindowTitle).MainWindowTitle"
            return subprocess.run(["powershell", "-Command", command], capture_output=True, text=True).stdout

        browser = None
        for attempt in range(60):
            assert app.poll() is None, f"a aplicação fechou-se com o código {app.returncode}"
            try:
                browser = p.chromium.connect_over_cdp("http://127.0.0.1:9333")
                if browser.contexts[0].pages:
                    break
            except Exception:  # noqa: BLE001 - ainda está a abrir
                pass
            time.sleep(1)
        titles = windows()
        assert browser and "Easy Templates" in titles, f"janelas abertas: {titles}"
        page = browser.contexts[0].pages[0]
        print("janela aberta; línguas do sistema:", page.evaluate("navigator.languages"), flush=True)
        for lang, tab, name, create, done in (("en", "New project", "Project name", "Create project", "Project created"),
                                              ("pt", "Novo projeto", "Nome do projeto", "Criar projeto", "Projeto criado")):
            page.locator("select[data-lang]").select_option(lang)
            expect(page.locator("nav a").first).to_have_text(tab)
            page.get_by_label(name).fill("Ação " + lang)
            page.locator("form input[type=text]").nth(1).fill(home)
            page.get_by_role("button", name=create).click()
            expect(page.locator(".done")).to_contain_text(done)
            assert os.path.isdir(os.path.join(home, "Ação " + lang))
        assert page.locator("header").evaluate("e => e.scrollWidth <= innerWidth")
        page.goto(page.url.split("#")[0] + "#creator")
        page.get_by_label("Nome", exact=True).fill("Teste do Windows")
        page.get_by_role("button", name="Guardar template").click()
        saved = os.path.join(folder, "app", "myTemplates", "teste-do-windows.json")
        expect(page.locator(".list").first).to_contain_text("Teste do Windows")
        assert os.path.isfile(saved)
        print("OK aplicação de Windows", flush=True)

        # Atualizar: fecha-se, troca os ficheiros e volta a abrir, com os templates da pessoa
        page.get_by_role("button", name="Procurar atualizações").click()
        expect(page.locator("#picker")).to_contain_text("9.9.9")
        page.get_by_role("button", name="Atualizar", exact=True).click()
        app.wait(180)
        for attempt in range(120):
            time.sleep(1)
            try:
                browser = p.chromium.connect_over_cdp("http://127.0.0.1:9333")
                if browser.contexts[0].pages:
                    break
            except Exception:  # noqa: BLE001 - ainda está a trocar
                pass
        page = browser.contexts[0].pages[0]
        page.wait_for_url("http://127.0.0.1:*/**")
        expect(page.locator("nav a").first).to_be_visible()
        with open(os.path.join(folder, version_file), encoding="utf-8") as file:
            assert "9.9.9" in file.read()
        page.goto(page.url.split("#")[0] + "#meus")
        expect(page.locator(".list").first).to_contain_text("Teste do Windows")
        page.get_by_role("button", name="Procurar atualizações").click()
        expect(page.locator("#picker")).to_contain_text("9.9.9")
        for attempt in range(30):
            if not os.path.exists(os.path.join(folder, "update")):
                break
            time.sleep(1)
        assert not os.path.exists(os.path.join(folder, "update")), "sobrou a pasta update"
        print("OK atualização", flush=True)
finally:
    subprocess.run(["taskkill", "/T", "/F", "/IM", "Easy Templates.exe"], capture_output=True)
