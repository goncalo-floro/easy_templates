"""Usa a app como uma pessoa, em cada browser. Uso: python tests/browser.py [chromium firefox webkit]"""
import json
import os
import shutil
import sys
import tempfile
import threading

from playwright.sync_api import expect, sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from easy_templates.server import make_server  # noqa: E402

SIZES = [(320, 568), (390, 844), (768, 1024), (1024, 768), (1366, 768), (2560, 1440)]
PAGES = ["novo", "creator", "meus", "detetar"]


def button(page, text):
    return page.locator("button", has_text=text).first


def use_app(page, url, home):
    projects = os.path.join(home, "Os meus projetos")
    for name in ("Jogo A", "Jogo B"):
        for folder in ("assets", "src", "proj-files"):
            os.makedirs(os.path.join(projects, name, folder))
        open(os.path.join(projects, name, "project.godot"), "w").close()

    # Criar um projeto, escolhendo a pasta na janela
    page.goto(url)
    page.get_by_role("button", name="Jogo Godot").click()
    page.get_by_label("Nome do projeto").fill("Ação já")
    page.get_by_label("Descrição").fill('Com "aspas"')
    page.get_by_label("Criar em").fill(home)
    button(page, "Escolher pasta…").click()
    page.locator(".folders button", has_text="Os meus projetos").click()
    expect(page.locator(".path")).to_have_text(projects)
    page.get_by_role("button", name="Usar esta pasta").click()
    fold = page.locator(".open .fold", has_text="proj-files")
    inside = page.get_by_text(".gdignore")
    fold.click()
    expect(inside).to_be_hidden()
    fold.click()
    expect(inside).to_be_visible()
    page.get_by_role("button", name="Criar projeto").click()
    expect(page.locator(".done")).to_contain_text("Projeto criado")
    expect(page.locator(".done")).to_be_in_viewport()
    with open(os.path.join(projects, "Ação já", "README.md"), encoding="utf-8") as file:
        assert file.read() == '# Ação já\n\nCom "aspas"\n'

    # Criar, exportar, apagar e importar um template
    page.locator("nav a", has_text="Template Creator").click()
    page.get_by_label("Nome", exact=True).fill("Meu teste")
    button(page, "Adicionar pasta").click()
    page.keyboard.type("docs")
    page.keyboard.press("Enter")
    page.keyboard.type("imagens")
    button(page, "Guardar template").click()
    row = page.locator(".list > li", has=page.get_by_role("heading", name="Meu teste", exact=True))
    with page.expect_download() as download:
        row.get_by_role("button", name="Exportar").click()
    exported = os.path.join(home, "exportado.json")
    download.value.save_as(exported)
    with open(exported, encoding="utf-8") as file:
        assert [n["name"] for n in json.load(file)["tree"]] == ["src", "README.md", "docs", "imagens"]
    row.get_by_role("button", name="Apagar").click()
    expect(row).to_have_count(0)
    page.set_input_files("input[type=file]", exported)
    expect(row).to_have_count(1)

    # Detetar parecidos
    page.locator("nav a", has_text="Detetar").click()
    page.get_by_label("Pasta", exact=True).fill(projects)
    button(page, "Comparar projetos").click()
    expect(page.locator(".group")).to_have_count(1)
    expect(page.locator(".names li")).to_have_count(3)
    button(page, "Fazer template deste grupo").click()
    expect(page.locator(".item").first).to_be_visible()


def check_sizes(page, url):
    for width, height in SIZES:
        page.set_viewport_size({"width": width, "height": height})
        for name in PAGES:
            page.goto(url + "#" + name)
            expect(page.locator("nav a[aria-current]")).to_have_attribute("href", "#" + name)
            extra = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
            assert extra <= 0, f"{name} sai {extra}px do ecrã em {width}x{height}"
        page.goto(url + "#novo")
        button(page, "Escolher pasta…").click()
        expect(page.locator(".folders button").first).to_be_visible()
        box = page.locator("dialog").bounding_box()
        assert box["x"] >= 0 and box["y"] >= 0 and box["x"] + box["width"] <= width and box["y"] + box["height"] <= height, \
            f"janela de pastas cortada em {width}x{height}: {box}"
        page.get_by_role("button", name="Cancelar").click()


def run(playwright, name):
    with tempfile.TemporaryDirectory() as home:
        home = os.path.realpath(home)
        mine = os.path.join(home, "myTemplates")
        shutil.copytree(os.path.join(ROOT, "myTemplates"), mine)
        server = make_server(0, mine)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        browser = getattr(playwright, name).launch()
        page = browser.new_page(viewport={"width": 1366, "height": 768})
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("dialog", lambda dialog: dialog.accept())
        url = f"http://127.0.0.1:{server.server_port}/"
        try:
            use_app(page, url, home)
            check_sizes(page, url)
            assert not errors, errors
            print(f"OK {name} {browser.version} em {sys.platform}", flush=True)
        finally:
            browser.close()
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    with sync_playwright() as p:
        for browser_name in sys.argv[1:] or ["chromium", "firefox", "webkit"]:
            run(p, browser_name)
