"""Usa a app como uma pessoa, em cada browser. Uso: python tests/browser.py [chromium firefox webkit]"""
import http.server
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import urllib.parse
import zipfile

from playwright.sync_api import expect, sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from easy_templates import tools  # noqa: E402
from easy_templates.builder import create_project  # noqa: E402
from easy_templates.server import make_server  # noqa: E402
from easy_templates.tree import clean_template  # noqa: E402

SIZES = [(320, 568), (390, 844), (768, 1024), (1024, 768), (1366, 768), (2560, 1440)]
PAGES = ["novo", "creator", "meus", "ferramentas", "detetar"]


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


TRY_TO_ESCAPE = """async () => {
  const out = {};
  const attempt = async (name, fn) => { try { out[name] = Boolean(await fn()); } catch { out[name] = false; } };
  await attempt("página", () => parent.document.body);
  await attempt("token", async () => (await (await fetch("/")).text()).length);
  await attempt("api", async () => (await fetch("/api/templates", { method: "POST", body: "{}" })).ok);
  await attempt("internet", () => fetch("https://api.github.com/", { mode: "no-cors" }));
  await attempt("armazenamento", () => localStorage);
  return out;
}"""


def use_tools(page, url, home):
    """Uma ferramenta nova, com a interface própria isolada, e outra sem interface."""
    made = tools.starter(home, "Exemplo")
    page.goto(url)
    page.locator("nav a", has_text="Ferramentas").click()
    expect(page.locator("#view")).to_contain_text("Ainda não tens ferramentas")
    page.get_by_label("Instalar do GitHub").fill(made["path"])
    page.get_by_role("button", name="Instalar").click()
    page.get_by_role("button", name="Abrir", exact=True).click()
    ui = page.frame_locator("iframe.tool")
    expect(ui.locator("#message")).to_have_value("Olá!")
    frame = next(f for f in page.frames if "/tools/" in f.url)
    assert not any(frame.evaluate(TRY_TO_ESCAPE).values()), "a interface de uma ferramenta saiu da caixa"
    ui.locator("#message").fill("Bom dia")
    image = os.path.join(home, "boneco.png")
    with open(image, "wb") as file:
        file.write(b"\x89PNG\0\1")
    page.evaluate("home => localStorage.setItem('files', home)", home)  # a última pasta usada
    ui.locator("#image").click()
    picker = page.locator("#picker")
    picker.get_by_role("button", name="boneco.png").click()
    picker.get_by_role("button", name="Usar", exact=True).click()
    expect(ui.locator("#image-name")).to_have_text("boneco.png")
    ui.get_by_role("button", name="Criar projeto").click()
    page.get_by_label("Nome do projeto").fill("Com interface")
    page.get_by_label("Criar em").fill(home)
    page.get_by_role("button", name="Criar projeto").click()
    expect(page.locator(".done")).to_contain_text("Projeto criado")
    project = os.path.join(home, "Com interface")
    with open(os.path.join(project, "images", "photo.png"), "rb") as file:
        assert file.read() == b"\x89PNG\0\1"
    with open(os.path.join(project, "message.txt"), encoding="utf-8") as file:
        assert "Bom dia" in file.read()
    # Sem ui/, a app faz um formulário com as opções. O comando abre logo a ferramenta.
    shutil.rmtree(os.path.join(made["path"], "ui"))
    page.goto(url + "#ferramenta-exemplo")
    page.get_by_label("Mensagem").fill("Outra")
    page.get_by_label("Juntar um ficheiro de notas").check()
    page.get_by_label("Nome do projeto").fill("Sem interface")
    page.get_by_role("button", name="Criar projeto").click()
    expect(page.locator(".done")).to_contain_text("Projeto criado")
    assert os.path.exists(os.path.join(home, "Sem interface", "NOTES.md"))
    page.get_by_role("button", name="Voltar às ferramentas").click()
    page.get_by_role("button", name="Remover").click()
    expect(page.locator("#view")).to_contain_text("Ainda não tens ferramentas")
    assert os.path.exists(os.path.join(made["path"], "tool.json"))


def check_sizes(page, url, picker=True):
    for width, height in SIZES:
        page.set_viewport_size({"width": width, "height": height})
        for name in PAGES:
            page.goto(url + "#" + name)
            expect(page.locator("nav a[aria-current]")).to_have_attribute("href", "#" + name)
            extra = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
            assert extra <= 0, f"{name} sai {extra}px do ecrã em {width}x{height}"
        if not picker:
            continue
        page.goto(url + "#novo")
        button(page, "Escolher pasta…").click()
        expect(page.locator(".folders button").first).to_be_visible()
        box = page.locator("dialog").bounding_box()
        assert box["x"] >= 0 and box["y"] >= 0 and box["x"] + box["width"] <= width and box["y"] + box["height"] <= height, \
            f"janela de pastas cortada em {width}x{height}: {box}"
        page.get_by_role("button", name="Cancelar").click()


class SiteHandler(http.server.SimpleHTTPRequestHandler):
    """Serve docs/ em /easy_templates/, como o GitHub Pages."""
    def translate_path(self, path):
        path = path.split("?")[0]
        if not path.startswith("/easy_templates/"):
            return os.path.join(ROOT, "nao-existe")
        return os.path.join(ROOT, "docs", *path[len("/easy_templates/"):].split("/"))

    def log_message(self, *args):
        pass


# A janela de escolher pastas não se controla num teste: devolve uma pasta verdadeira do armazenamento do browser.
FAKE_PICKER = """window.showDirectoryPicker = async () => {
  const root = await navigator.storage.getDirectory();
  return root.getDirectoryHandle("Os meus projetos", { create: true });
};
window.showOpenFilePicker = async () => { // uma ligação ao ficheiro, e não uma cópia
  const handle = await (await navigator.storage.getDirectory()).getFileHandle("boneco.png", { create: true }), stream = await handle.createWritable();
  await stream.write(new Uint8Array([0x89, 80, 78, 71, 0, 1])); await stream.close();
  return [handle];
};"""
MAKE_PROJECTS = """async () => {
  const top = await showDirectoryPicker();
  for (const name of ["Jogo A", "Jogo B"]) {
    const project = await top.getDirectoryHandle(name, { create: true });
    for (const folder of ["assets", "src", "proj-files"]) await project.getDirectoryHandle(folder, { create: true });
    await project.getFileHandle("project.godot", { create: true });
  }
}"""
READ_PROJECT = """async name => {
  const out = {};
  const walk = async (dir, path) => { for await (const [n, h] of dir.entries())
    h.kind === "directory" ? (out[path + n + "/"] = null, await walk(h, path + n + "/")) : out[path + n] = await (await h.getFile()).text(); };
  await walk(await (await showDirectoryPicker()).getDirectoryHandle(name), "");
  return out;
}"""


def python_result(home):
    with open(os.path.join(ROOT, "docs", "templates.json"), encoding="utf-8") as file:
        template = clean_template(next(t for t in json.load(file) if t["id"] == "jogo-godot"))
    path = create_project(template, home, "Ação já", 'Com "aspas"')["path"]
    out = {}
    for folder, dirs, files in os.walk(path):
        base = os.path.relpath(folder, path).replace(os.sep, "/") + "/"
        base = "" if base == "./" else base
        out.update({base + d + "/": None for d in dirs})
        for name in files:
            with open(os.path.join(folder, name), encoding="utf-8") as file:
                out[base + name] = file.read()
    return out


def fill_project(page):
    page.get_by_role("button", name="Jogo Godot").click()
    page.get_by_label("Nome do projeto").fill("Ação já")
    page.get_by_label("Descrição").fill('Com "aspas"')


def use_site_with_folders(page, url, expected):
    page.goto(url)
    page.evaluate(MAKE_PROJECTS)
    fill_project(page)
    create = page.get_by_role("button", name="Criar projeto")
    create.click()
    expect(page.locator(".error")).to_have_text("Escolhe primeiro uma pasta.")
    button(page, "Escolher pasta…").click()
    expect(page.locator(".chosen")).to_have_text("Os meus projetos")
    create.click()
    expect(page.locator(".done")).to_contain_text("Os meus projetos/Ação já")
    assert page.evaluate(READ_PROJECT, "Ação já") == expected
    fill_project(page)
    create.click()
    expect(page.locator(".error")).to_contain_text("Já existe")
    # A pasta fica lembrada e a comparação corre sozinha
    page.goto(url + "#detetar")
    page.reload()
    expect(page.locator(".names li")).to_have_count(3)


def use_site_without_folders(page, url, expected, home):
    page.goto(url)
    fill_project(page)
    with page.expect_download() as download:
        page.get_by_role("button", name="Descarregar .zip").click()
    path = os.path.join(home, "projeto.zip")
    download.value.save_as(path)
    with zipfile.ZipFile(path) as file:
        assert file.testzip() is None
        found = {n[len("Ação já/"):]: None if n.endswith("/") else file.read(n).decode() for n in file.namelist()}
    found.pop("")
    assert found == expected, found
    projects = os.path.join(home, "Projetos")
    for name in ("A", "B"):
        os.makedirs(os.path.join(projects, name, "src"))
        for file_name in ("project.godot", "src/x.gd"):
            open(os.path.join(projects, name, file_name), "w").close()
    page.goto(url + "#detetar")
    page.locator("input[type=file]").set_input_files(projects)
    expect(page.locator(".names li")).to_have_count(2)


COMMIT = "a" * 40


def use_update(page, url):
    page.route("**/api/update_check", lambda route: route.fulfill(json={"version": "1.0.0", "latest": "9.0.0", "newer": True, "page": "https://github.com/", "command": "git pull"}))
    page.goto(url)
    page.get_by_role("button", name="Procurar atualizações").click()
    expect(page.locator("#picker")).to_contain_text("9.0.0")
    expect(page.locator("#picker .command")).to_have_text("git pull")
    if os.environ.get("SHOT"):
        page.screenshot(path=os.environ["SHOT"])
    page.get_by_role("button", name="Agora não").click()
    page.unroute("**/api/update_check")
    page.route("**/api/update_check", lambda route: route.fulfill(json={"version": "9.0.0", "latest": "9.0.0", "newer": False, "page": "", "command": ""}))
    page.get_by_role("button", name="Procurar atualizações").click()
    expect(page.locator("#toast")).to_contain_text("9.0.0")


def fake_github(context, folder):
    """O GitHub e o jsDelivr, com uma ferramenta de uma pasta daqui."""
    files = {path: file for path, file in tools._walk(folder)}
    allow = {"Access-Control-Allow-Origin": "*"}

    def api(route):
        path = route.request.url.split("/repos/alguem/jogo/")[1]
        route.fulfill(headers=allow, json={"sha": COMMIT} if path == "commits/HEAD" else
                      {"truncated": False, "tree": [{"path": p, "type": "blob", "mode": "100644", "size": os.path.getsize(f)} for p, f in files.items()]})

    def cdn(route):
        path = urllib.parse.unquote(route.request.url.split("?")[0].split(f"/gh/alguem/jogo@{COMMIT}/")[1])
        if path not in files:
            return route.fulfill(status=404, headers=allow)
        kind = {".js": "text/javascript", ".css": "text/css", ".png": "image/png", ".json": "application/json"}.get(os.path.splitext(path)[1], "text/plain")
        with open(files[path], "rb") as file:
            route.fulfill(body=file.read(), headers={**allow, "Content-Type": kind})
    approved = {}
    context.route("https://raw.githubusercontent.com/**", lambda route: route.fulfill(json=approved, headers=allow))
    context.route("https://api.github.com/**", api)
    context.route("https://cdn.jsdelivr.net/**", cdn)
    return approved


def use_site_tools(page, url, home, folder, folders):
    """Instalar, usar um ficheiro da pessoa, fechar, voltar, e criar. Tem de dar o mesmo que em Python."""
    page.goto(url + "#ferramentas")
    page.get_by_label("Instalar do GitHub").fill("https://github.com/alguem/jogo")
    page.get_by_role("button", name="Instalar").click()
    page.get_by_role("button", name="Abrir", exact=True).click()
    ui = page.frame_locator("iframe.tool")
    expect(ui.locator("#message")).to_have_value("Olá!")
    frame = next(f for f in page.frames if "tool.html" in f.url)
    assert not any(frame.evaluate(TRY_TO_ESCAPE).values()), "no site, a interface de uma ferramenta saiu da caixa"
    ui.locator("#message").fill('Bom "dia"')
    ui.locator("#notes").check()
    image = os.path.join(home, "boneco.png")
    with open(image, "wb") as file:
        file.write(b"\x89PNG\0\1")
    ui.locator("#image").click()
    picker = page.locator("#picker")
    expect(picker.locator(".drop")).to_be_visible()
    # Arrastar um ficheiro que não serve, e depois escolher o certo
    page.evaluate("""() => { const data = new DataTransfer(); data.items.add(new File(["x"], "nota.txt"));
      document.querySelector("#picker .drop").dispatchEvent(new DragEvent("drop", { dataTransfer: data, bubbles: true, cancelable: true })); }""")
    expect(picker.locator(".error")).to_contain_text(".png")
    if folders:
        picker.get_by_role("button", name="Escolher ficheiro").click()
    else:
        with page.expect_file_chooser() as chooser:
            picker.get_by_role("button", name="Escolher ficheiro").click()
        chooser.value.set_files(image)
    expect(ui.locator("#image-name")).to_have_text("boneco.png")
    code = frame.evaluate("image.file")
    assert frame.evaluate("async () => (await (await fetch(easytp.url(image.file))).arrayBuffer()).byteLength") == 6
    # Fica guardado neste browser
    frame.evaluate("easytp.save(JSON.stringify(image))")
    page.wait_for_timeout(300)
    page.goto(url + "#ferramentas")
    page.reload()
    page.get_by_role("button", name="Abrir", exact=True).click()
    expect(ui.locator("#message")).to_have_value("Olá!")
    frame = next(f for f in page.frames if "tool.html" in f.url)
    assert frame.evaluate("async () => { const { file } = JSON.parse((await easytp.ready).draft); await easytp.refresh(); return [file, (await (await fetch(easytp.url(file))).arrayBuffer()).byteLength]; }") == [code, 6]
    # Criar
    ui.locator("#message").fill('Bom "dia"')
    ui.locator("#notes").check()
    frame.evaluate("async () => { image = JSON.parse((await easytp.ready).draft); }")
    ui.get_by_role("button", name="Criar projeto").click()
    page.get_by_label("Nome do projeto").fill("Ação já")
    info = tools.read(folder)
    made = tools.create(folder, info, os.path.join(home, "py"), "Ação já", options={"message": 'Bom "dia"', "notes": True}, files={"images/photo.png": {"file": "x"}}, find=lambda _: image)["path"]
    expected = {}
    for path, file_path in tools._walk(made):
        with open(file_path, "rb") as file:
            expected[path] = list(file.read())
    if folders:
        page.evaluate("async () => (await showDirectoryPicker()).removeEntry('Ação já', { recursive: true }).catch(() => {})")
        page.get_by_role("button", name="Criar projeto").click()
        expect(page.locator(".done")).to_contain_text("Os meus projetos/Ação já")
        found = page.evaluate("""async () => { const out = {}, walk = async (dir, path) => { for await (const [n, h] of dir.entries())
          h.kind === "directory" ? await walk(h, path + n + "/") : out[path + n] = [...new Uint8Array(await (await h.getFile()).arrayBuffer())]; };
          await walk(await (await showDirectoryPicker()).getDirectoryHandle("Ação já"), ""); return out; }""")
    else:
        with page.expect_download() as download:
            page.get_by_role("button", name="Descarregar .zip").click()
        path = os.path.join(home, "ferramenta.zip")
        download.value.save_as(path)
        with zipfile.ZipFile(path) as file:
            found = {n[len("Ação já/"):]: list(file.read(n)) for n in file.namelist() if not n.endswith("/")}
    assert found == expected, (found.keys(), expected.keys())
    page.get_by_role("button", name="Voltar às ferramentas").click()
    page.get_by_role("button", name="Remover").click()
    expect(page.locator("#view")).to_contain_text("Ainda não tens ferramentas")


def use_site_templates(page, url):
    page.goto(url + "#creator")
    page.get_by_label("Nome", exact=True).fill("Do site")
    button(page, "Guardar template").click()
    row = page.locator(".list > li", has=page.get_by_role("heading", name="Do site", exact=True))
    expect(row).to_have_count(1)
    page.reload()
    row.get_by_role("button", name="Editar").click()
    page.get_by_label("Nome", exact=True).fill("Do site 2")
    button(page, "Guardar template").click()
    row = page.locator(".list > li", has=page.get_by_role("heading", name="Do site 2", exact=True))
    row.get_by_role("button", name="Apagar").click()
    expect(row).to_have_count(0)


def check_counter(page, url):
    """Com o endereço do GitHub Pages, mas tudo respondido aqui: não conta visitas a sério."""
    asked = []

    def answer(route):
        asked.append(route.request.url)
        route.fulfill(json={"value": 1234}, headers={"Access-Control-Allow-Origin": "*"})

    def site(route):
        response = route.fetch(url=route.request.url.replace("https://goncalo-floro.github.io/easy_templates/", url))
        route.fulfill(response=response)

    page.route("https://abacus.jasoncameron.dev/**", answer)
    page.route("https://goncalo-floro.github.io/**", site)
    page.goto("https://goncalo-floro.github.io/easy_templates/")
    expect(page.locator("#visits")).to_contain_text("visitas")
    page.reload()
    expect(page.locator("#visits")).to_contain_text("visitas")
    assert [u.split("/")[3] for u in asked] == ["hit", "get"], asked


# Textos que ficaram em português por traduzir, sem os que são iguais noutra língua.
UNTRANSLATED = """() => {
  const same = new Set(Object.values(TEXTS).flat()), out = [], walker = document.createTreeWalker(document.body, 4);
  for (let n; (n = walker.nextNode());) { const k = n.data.trim(); if (Object.hasOwn(TEXTS, k) && I18N.tr(k) !== k && !same.has(k)) out.push(k); }
  return out;
}"""
FAKE_TRANSLATOR = """self.Translator = { availability: async () => "available", create: async () => ({ translate: async text => "IT " + text }) };"""


def check_languages(browser, url):
    for locale, title in (("en-US", "New project"), ("es-ES", "Nuevo proyecto"), ("fr-FR", "Nouveau projet"), ("de-DE", "Neues Projekt")):
        context = browser.new_context(locale=locale)
        context.route("https://raw.githubusercontent.com/**", lambda route: route.fulfill(json={}, headers={"Access-Control-Allow-Origin": "*"}))
        page = context.new_page()
        for width, height in ((320, 568), (390, 844), (1366, 768)):
            page.set_viewport_size({"width": width, "height": height})
            for name in PAGES:
                page.goto(url + "#" + name)
                page.reload()
                expect(page.locator("nav a").first).to_have_text(title)
                expect(page.locator("main > *").first).to_be_visible()
                assert page.evaluate(UNTRANSLATED) == [], (locale, name, page.evaluate(UNTRANSLATED))
                extra = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
                assert extra <= 0, f"{name} sai {extra}px do ecrã em {locale}, {width}x{height}"
        page.context.close()
    # Escolher a língua à mão, e uma que a app não tem
    page = browser.new_context(locale="pt-PT").new_page()
    page.goto(url)
    page.locator("select[data-lang]").select_option("en")
    expect(page.locator("nav a").first).to_have_text("New project")
    page.context.close()
    page = browser.new_context(locale="it-IT").new_page()
    page.goto(url)
    expect(page.locator("nav a").first).to_have_text("New project")
    page.add_init_script(FAKE_TRANSLATOR)
    page.reload()
    expect(page.locator("nav a").first).to_have_text("IT New project")
    page.locator("nav a", has_text="Create").or_(page.locator("nav a", has_text="Template Creator")).first.click()
    expect(page.locator("h1").first).to_have_text("IT Create a template")
    page.context.close()


def run_site(playwright, name):
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), SiteHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}/easy_templates/"
    browser = getattr(playwright, name).launch()
    try:
        # O acesso a pastas só existe no Chromium; os outros usam sempre o .zip.
        for folders in ([True, False] if name == "chromium" else [False]):
            with tempfile.TemporaryDirectory() as home:
                context = browser.new_context(viewport={"width": 1366, "height": 768}, locale="pt-PT")
                os.mkdir(os.path.join(home, "py"))
                folder = tools.starter(home, "Exemplo")["path"]
                approved = fake_github(context, folder)
                page = context.new_page()
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
                page.on("dialog", lambda dialog: dialog.accept())
                page.add_init_script(FAKE_PICKER if folders else "delete window.showOpenFilePicker; delete window.showDirectoryPicker;")
                expected = python_result(home)
                if folders:
                    use_site_with_folders(page, url, expected)
                else:
                    use_site_without_folders(page, url, expected, home)
                use_site_templates(page, url)
                use_site_tools(page, url, home, folder, folders)
                # Uma aprovada aparece logo no site, só para abrir
                approved["exemplo"] = {"repo": "alguem/jogo", "ref": COMMIT, "name": "Exemplo", "description": "Aprovada"}
                for _ in range(2):  # antes e depois de já ter sido aberta
                    page.reload()
                    expect(page.locator("[data-tool]")).to_have_count(1)
                    expect(page.locator("#no-tools")).to_have_count(0)
                    page.get_by_role("button", name="Abrir", exact=True).click()
                    expect(page.frame_locator("iframe.tool").locator("#message")).to_have_value("Olá!")
                errors[:] = [e for e in errors if not re.search("Content.Security.Policy|Refused to|CORS|cross-origin|access control|Failed to load resource|status of 501", e, re.I)]  # as tentativas de sair da caixa
                check_sizes(page, url, picker=False)
                expect(page.locator("#visits")).to_be_hidden()  # fora do site publicado não conta
                check_counter(page, url)
                if os.environ.get("SITE_SHOT"):
                    page.set_viewport_size({"width": 1366, "height": 768})
                    page.screenshot(path=os.environ["SHOT"])
                assert not errors, errors
        check_languages(browser, url)
        print(f"OK site em {name} {browser.version}, {sys.platform}", flush=True)
    finally:
        browser.close()
        server.shutdown()
        server.server_close()


def run(playwright, name):
    with tempfile.TemporaryDirectory() as home:
        home = os.path.realpath(home)
        mine = os.path.join(home, "myTemplates")
        shutil.copytree(os.path.join(ROOT, "myTemplates"), mine)
        server = make_server(0, mine, os.path.join(home, ".tools"))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        browser = getattr(playwright, name).launch()
        page = browser.new_page(viewport={"width": 1366, "height": 768}, locale="pt-PT")
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("dialog", lambda dialog: dialog.accept())
        url = f"http://127.0.0.1:{server.server_port}/"
        try:
            use_app(page, url, home)
            use_tools(page, url, home)
            use_update(page, url)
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
            run_site(p, browser_name)
