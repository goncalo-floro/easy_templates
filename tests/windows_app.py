"""Abre o Easy Templates.exe num Windows a sério e usa-o. Uso: python tests/windows_app.py PASTA_DA_APLICACAO"""
import os
import subprocess
import sys
import tempfile
import time

from playwright.sync_api import expect, sync_playwright

folder = os.path.abspath(sys.argv[1])
env = {**os.environ, "EASY_TEMPLATES_TEST_PORT": "9333"}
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
finally:
    subprocess.run(["taskkill", "/T", "/F", "/PID", str(app.pid)], capture_output=True)
