"""O comando easytp: tudo o que a app faz, no terminal. easytp help mostra a ajuda."""
import argparse
import copy
import difflib
import json
import os
import shlex
import sys
import unicodedata
import webbrowser

from . import __version__, editor, lang, update
from .builder import create_project, render, render_tree, variables
from .lang import tr
from .paths import GENERAL, MINE, TOOLS
from .scanner import scan
from .store import Store
from .tools import Tools, available, create, folders, newer, plan, starter
from .tree import TemplateError, check_name, clean_template

NAME = "easytp"


def L(pt, en):
    """Os textos só do terminal existem em português e em inglês."""
    return pt if lang.current.get() == "pt" else en


class Usage(Exception):
    """O comando foi mal escrito."""


# ---------- ajuda ----------
IN = ("--in PASTA", "--in FOLDER")
YES = (("--yes, -y", "--yes, -y"), ("Não pedir confirmação", "Don't ask for confirmation"))
TREE_OPTIONS = [
    (("--desc TEXTO", "--desc TEXT"), ("Descrição do template", "Template description")),
    (("--tags A,B", "--tags A,B"), ("Etiquetas, separadas por vírgulas", "Tags, separated by commas")),
    (("--add CAMINHO", "--add PATH"), ("Juntar um ficheiro, ou uma pasta se acabar em /", "Add a file, or a folder if it ends in /")),
    (("--remove CAMINHO", "--remove PATH"), ("Tirar um ficheiro ou uma pasta", "Remove a file or folder")),
    (("--rename CAMINHO NOVO", "--rename PATH NEW"), ("Mudar o nome a um ficheiro ou pasta", "Rename a file or folder")),
    (("--note CAMINHO TEXTO", "--note PATH TEXT"), ("Descrever um ficheiro ou pasta", "Describe a file or folder")),
    (("--content CAMINHO FICHEIRO", "--content PATH FILE"), ("Usar o texto desse ficheiro como conteúdo inicial", "Use that file's text as the initial content")),
]
# nome: (grupo, argumentos, resumo, explicação, opções, exemplos). Os textos são pares (português, inglês).
COMMANDS = {
    "new": (0, ("[TEMPLATE] [NOME]", "[TEMPLATE] [NAME]"), ("Criar um projeto", "Create a project"),
            ("Sem argumentos, pergunta tudo passo a passo. Nunca escreve por cima de uma pasta que já exista.",
             "Without arguments, it asks everything step by step. It never overwrites an existing folder."),
            [(IN, ("Pasta onde criar (se não disseres, é aquela onde estás)", "Where to create it (the current folder if not given)")),
             (("--desc TEXTO", "--desc TEXT"), ("Descrição do projeto", "Project description")),
             (("--git", "--git"), ("Iniciar o repositório Git", "Start a Git repository")),
             (("--no-gitkeep", "--no-gitkeep"), ("Não pôr .gitkeep nas pastas vazias", "Don't add .gitkeep to empty folders")),
             (("--open", "--open"), ("Abrir a pasta no fim", "Open the folder when done")),
             (("--dry-run", "--dry-run"), ("Mostrar o que ia criar, sem criar nada", "Show what would be created, without creating it"))],
            [("new", "new"), ('new website "O meu site"', 'new website "My site"'),
             ('new app-python "Notas" --in ~/projetos --git', 'new app-python "Notes" --in ~/projects --git')]),
    "list": (1, ("", ""), ("Ver todos os templates", "List all templates"), None,
             [(("--mine", "--mine"), ("Só os teus", "Only yours"))], [("list --mine", "list --mine")]),
    "show": (1, ("TEMPLATE", "TEMPLATE"), ("Ver as pastas e os ficheiros de um template", "Show a template's folders and files"), None,
             [(("--content", "--content"), ("Mostrar também o conteúdo dos ficheiros", "Also show the files' contents"))], [("show website", "show website")]),
    "search": (1, ("TEXTO", "TEXT"), ("Procurar por nome, descrição ou etiqueta", "Search by name, description or tag"), None, [], [("search jogo", "search game")]),
    "create": (2, ("[NOME]", "[NAME]"), ("Criar um template", "Create a template"),
               ("Sem opções, abre o Template Creator no terminal. Com opções, cria logo.",
                "Without options, it opens the Template Creator in the terminal. With options, it creates it straight away."),
               TREE_OPTIONS, [("create", "create"), ('create "Jogo 2D" --tags jogo --add src/ --add assets/sons/ --add README.md',
                                                       'create "2D game" --tags game --add src/ --add assets/sounds/ --add README.md')]),
    "edit": (2, ("TEMPLATE", "TEMPLATE"), ("Mudar um template teu", "Change one of your templates"),
             ("Sem opções, abre o editor no terminal. As opções são aplicadas pela ordem em que as escreves.",
              "Without options, it opens the editor in the terminal. Options are applied in the order you write them."),
             [(("--name NOME", "--name NAME"), ("Nome novo", "New name"))] + TREE_OPTIONS,
             [('edit jogo-2d --name "Jogo 3D" --add modelos/ --remove assets', 'edit 2d-game --name "3D game" --add models/ --remove assets')]),
    "copy": (2, ("TEMPLATE [NOME]", "TEMPLATE [NAME]"), ("Copiar um template para os teus", "Copy a template to yours"), None, [],
             [('copy website "Site da escola"', 'copy website "School site"')]),
    "delete": (2, ("TEMPLATE", "TEMPLATE"), ("Apagar um template teu", "Delete one of your templates"),
               ("Os projetos já criados não mudam.", "Projects you already created don't change."), [YES], [("delete jogo-2d", "delete 2d-game")]),
    "export": (2, ("[TEMPLATE]", "[TEMPLATE]"), ("Guardar um template num ficheiro .json", "Save a template to a .json file"), None,
               [(("--all", "--all"), ("Todos os teus", "All of yours")), (("--out CAMINHO", "--out PATH"), ("Ficheiro ou pasta onde guardar", "File or folder to save to")),
                (("--force", "--force"), ("Escrever por cima se já existir", "Overwrite if it already exists"))],
               [("export website", "export website"), ("export --all --out copia/", "export --all --out backup/")]),
    "import": (2, ("FICHEIRO...", "FILE..."), ("Juntar templates vindos de ficheiros .json", "Add templates from .json files"), None, [], [("import website.json", "import website.json")]),
    "scan": (3, ("[PASTA]", "[FOLDER]"), ("Encontrar projetos parecidos e propor templates", "Find similar projects and suggest templates"),
             ("Indica a pasta onde tens os projetos. Só lê nomes, nunca o conteúdo dos ficheiros.",
              "Give the folder where you keep your projects. It only reads names, never the files' contents."),
             [(("--save NÚMERO", "--save NUMBER"), ("Guardar logo a proposta com esse número", "Save the suggestion with that number")), (("--name NOME", "--name NAME"), ("Nome a dar ao template", "Name for the template"))],
             [("scan ~/projetos", "scan ~/projects")]),
    "from": (3, ("PASTA", "FOLDER"), ("Fazer um template a partir de um projeto", "Make a template from one project"),
             ("Só lê nomes, nunca o conteúdo dos ficheiros.", "It only reads names, never the files' contents."),
             [(("--name NOME", "--name NAME"), ("Nome a dar ao template", "Name for the template")), YES], [("from ~/projetos/site", "from ~/projects/site")]),
    "tools": (4, ("[FERRAMENTA]", "[TOOL]"), ("Ver as ferramentas verificadas, o que fazem e em que estado estão", "List the verified tools, what they do and their status"),
              ("Uma ferramenta cria um tipo de projeto já pronto, e tem comandos e interface próprios. Verificada quer dizer que o código dessa versão foi visto antes de entrar na lista. Com o nome de uma, mostra tudo sobre ela.",
               "A tool creates one kind of ready-made project, with its own commands and interface. Verified means that version's code was looked at before it joined the list. With a tool's name, it shows everything about it."),
              [(("--short", "--short"), ("Uma linha por ferramenta", "One line per tool"))], [("tools", "tools"), ("tools --short", "tools --short"), ("tools topdown", "tools topdown")]),
    "install": (4, ("FERRAMENTA", "TOOL"), ("Instalar ou atualizar uma ferramenta", "Install or update a tool"),
                ("FERRAMENTA é um nome da lista, utilizador/repositório do GitHub, ou uma pasta tua.", "TOOL is a name from the list, a GitHub user/repository, or a folder of yours."),
                [YES], [("install platformer", "install platformer"), ("install goncalo-floro/easytp-platformer", "install goncalo-floro/easytp-platformer"), ("install .", "install .")]),
    "uninstall": (4, ("FERRAMENTA", "TOOL"), ("Remover uma ferramenta", "Remove a tool"),
                  ("Os projetos já criados não mudam.", "Projects you already created don't change."), [YES], [("uninstall platformer", "uninstall platformer")]),
    "update": (4, ("[FERRAMENTA]", "[TOOL]"), ("Atualizar o Easy Templates e as ferramentas", "Update Easy Templates and the tools"),
               ("Sem argumentos, atualiza tudo. Com o nome de uma ferramenta, só essa. Os teus templates e projetos não mudam.",
                "Without arguments, it updates everything. With a tool's name, only that one. Your templates and projects don't change."),
               [(("--check", "--check"), ("Só ver o que há de novo, sem atualizar", "Only show what's new, without updating"))],
               [("update", "update"), ("update platformer", "update platformer"), ("update --check", "update --check")]),
    "new-tool": (4, ("NOME", "NAME"), ("Começar uma ferramenta tua", "Start a tool of your own"),
                 ("Cria uma pasta com um exemplo que já funciona e fica logo instalada.", "Creates a folder with a working example and installs it straight away."),
                 [(IN, ("Pasta onde criar (se não disseres, é aquela onde estás)", "Where to create it (the current folder if not given)"))], [("new-tool Platformer", "new-tool Platformer")]),
    "app": (5, ("", ""), ("Abrir a app no browser", "Open the app in the browser"), None,
            [(("--port NÚMERO", "--port NUMBER"), ("Porta a usar (8765)", "Port to use (8765)")), (("--no-browser", "--no-browser"), ("Não abrir o browser", "Don't open the browser"))], [("app", "app")]),
    "vars": (5, ("", ""), ("Ver as variáveis que podes usar nos templates", "List the variables you can use in templates"), None, [], []),
    "help": (5, ("[COMANDO]", "[COMMAND]"), ("Ver esta ajuda, ou a de um comando ou ferramenta", "Show this help, or a command's or tool's"), None, [],
             [("help new", "help new"), ("help topdown", "help topdown"), ("help topdown check", "help topdown check")]),
    "version": (5, ("", ""), ("Ver a versão e onde ficam os teus templates", "Show the version and where your templates are kept"), None, [], []),
}
GROUPS = [("Criar projetos", "Create projects"), ("Ver templates", "Browse templates"), ("Fazer e gerir os teus templates", "Make and manage your templates"),
          ("Aproveitar projetos que já tens", "Reuse projects you already have"), ("Ferramentas", "Tools"), ("App e ajuda", "App and help")]


def table(rows):
    width = max((len(a) for a, _ in rows), default=0)
    for a, b in rows:
        print(f"  {a.ljust(width)}  {b}")


def usage(name):
    return " ".join(x for x in (NAME, name, L(*COMMANDS[name][1])) if x)


def show_help(name=None, mine=()):
    if name is None:
        print(L("Easy Templates: cria a estrutura de pastas de um projeto a partir de um template.\n",
                "Easy Templates: create a project's folder structure from a template.\n"))
        print(L(f"Uso: {NAME} COMANDO [opções]", f"Usage: {NAME} COMMAND [options]"))
        for i, title in enumerate(GROUPS):
            print("\n" + L(*title))
            table([(" ".join(x for x in (key, L(*c[1])) if x).ljust(26), L(*c[2])) for key, c in COMMANDS.items() if c[0] == i])
        if mine:
            print("\n" + L("As tuas ferramentas", "Your tools"))
            table([((t["id"] + L(" [COMANDO]", " [COMMAND]")).ljust(26), t["name"] + (": " + ", ".join(t["commands"]) if t["commands"] else "")) for t in mine])
        print("\n" + L("Exemplos", "Examples"))
        for key in ("new", "show", "scan"):
            print(f"  {NAME} " + L(*COMMANDS[key][5][-2 if key == "new" else -1]))
        print("\n" + L(f"Em TEMPLATE podes pôr o código ou o nome que aparece em {NAME} list.\n{NAME} help COMANDO mostra as opções e exemplos de cada um.\n{NAME} tools mostra tudo o que as ferramentas fazem.",
                       f"For TEMPLATE, use the code or the name shown by {NAME} list.\n{NAME} help COMMAND shows each command's options and examples.\n{NAME} tools shows everything the tools can do."))
        return
    _, _, summary, more, options, examples = COMMANDS[name]
    print(L(*summary) + "\n\n" + L("Uso: ", "Usage: ") + usage(name) + (L(" [opções]", " [options]") if options else ""))
    if more:
        print("\n" + L(*more))
    if options:
        print("\n" + L("Opções", "Options"))
        table([(L(*flag), L(*about)) for flag, about in options])
    if examples:
        print("\n" + L("Exemplos", "Examples"))
        for example in examples:
            print(f"  {NAME} " + L(*example))


# ---------- base ----------
def interactive():
    return sys.stdin.isatty() and sys.stdout.isatty()


def ask(text, default=""):
    answer = input(f"{text}{f' [{default}]' if default else ''}: ").strip()
    return answer or default


def confirm(text, yes=False):
    if yes:
        return True
    if not interactive():
        raise TemplateError(L("Isto precisa de confirmação. Junta --yes.", "This needs confirmation. Add --yes."))
    return input(f"{text} {L('(s/n)', '(y/n)')} ").strip().lower()[:1] in ("s", "y")


def plain(text):
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower().strip()


def localized(template):
    """Os gerais aparecem na língua da pessoa, como na app."""
    if template["source"] != "general":
        return template

    def notes(nodes):
        return [{**n, "note": tr(n["note"]), **({"children": notes(n["children"])} if n["type"] == "dir" else {})} for n in nodes]
    return {**template, "name": tr(template["name"]), "description": tr(template["description"]),
            "tags": [tr(t) for t in template["tags"]], "tree": notes(template["tree"])}


class Cli:
    def __init__(self, store=None):
        self.store = store or Store(GENERAL, MINE)
        self.tools = Tools(TOOLS, COMMANDS)

    def templates(self):
        found, warnings = self.store.list()
        for warning in warnings:
            print(tr("Não consegui abrir: {what}", what=warning), file=sys.stderr)
        return sorted(map(localized, found), key=lambda t: t["source"] != "mine")  # os da pessoa primeiro

    def find(self, text, mine=False):
        found = [t for t in self.templates() if not mine or t["source"] == "mine"]
        for t in found:
            if text.lower() == t["id"] or plain(text) == plain(t["name"]):
                return t
        if mine and any(text.lower() == t["id"] or plain(text) == plain(t["name"]) for t in self.templates()):
            raise TemplateError(L(f"“{text}” é um template geral. Copia-o primeiro: {NAME} copy {shlex.quote(text)}",
                                  f"“{text}” is a general template. Copy it first: {NAME} copy {shlex.quote(text)}"))
        near = difflib.get_close_matches(plain(text), [t["id"] for t in found], 3, 0.5)
        raise TemplateError(L(f"Não há nenhum template “{text}”.", f"There is no template “{text}”.")
                            + (L(" Querias dizer ", " Did you mean ") + ", ".join(near) + "?" if near else L(f" Vê os que há com {NAME} list.", f" See them with {NAME} list.")))

    def rows(self, found):
        for source, title in (("mine", "myTemplates"), ("general", tr("Gerais"))):
            rows = [(t["id"], t["name"] + (f": {t['description']}" if t["description"] else "")) for t in found if t["source"] == source]
            if rows:
                print(title)
                table(rows)
                print()

    def summary(self, t):
        dirs, files = editor.count(t["tree"])
        print(f"{t['name']}" + (f"\n{t['description']}" if t["description"] else "") + (f"\n{', '.join(t['tags'])}" if t["tags"] else ""))
        print("\n".join(editor.lines(t["tree"])) or tr("Este template ainda não tem pastas."))
        print(L(f"{dirs} {'pasta' if dirs == 1 else 'pastas'} e {files} {'ficheiro' if files == 1 else 'ficheiros'}",
                f"{dirs} {'folder' if dirs == 1 else 'folders'} and {files} {'file' if files == 1 else 'files'}"))

    # ---------- comandos ----------
    def do_new(self, a):
        step = a.template is None
        if step and not interactive():
            raise Usage
        if step:
            found = self.templates()
            for i, t in enumerate(found, 1):
                print(f"{i:3}  {t['name']}" + (f": {t['description']}" if t["description"] else ""))
            answer = ask("\n" + L("Número ou nome do template", "Template number or name"))
            if not answer:
                raise TemplateError(tr("Escolhe um template."))
            t = found[int(answer) - 1] if answer.isdigit() and 0 < int(answer) <= len(found) else self.find(answer)
        else:
            t = self.find(a.template)
        name = a.name or (ask(tr("Nome do projeto")) if interactive() else "")
        if not name:
            raise Usage
        check_name(name.strip())
        description, folder, git = a.desc or "", a.folder or os.getcwd(), a.git
        if step:
            description = a.desc or ask(tr("Descrição"))
            folder = ask(tr("Criar em"), folder)
        folder = os.path.abspath(os.path.expanduser(folder))
        target = os.path.join(folder, name.strip())
        if step or a.dry_run:
            values = variables(name.strip(), description)
            print("\n" + target + os.sep)
            print("\n".join(editor.lines(render_tree(t["tree"], values))))
        if a.dry_run:
            if os.path.lexists(target):
                raise TemplateError(tr("Já existe “{name}” nessa pasta. Escolhe outro nome.", name=name))
            return print("\n" + L("Foi só uma simulação: não criei nada.", "This was only a preview: nothing was created."))
        if step:
            git = git or confirm("\n" + tr("Iniciar repositório Git") + "?")
            if not confirm(tr("Criar projeto") + "?"):
                return print(L("Não criei nada.", "Nothing was created."))
        result = create_project(self.store.get(t["source"], t["id"]), folder, name, description, not a.no_gitkeep, git)
        print(tr("Projeto criado") + ": " + result["path"])
        if result["warning"]:
            print(result["warning"], file=sys.stderr)
        if a.open:
            from .server import open_folder
            open_folder(result["path"])

    def do_list(self, a):
        found = [t for t in self.templates() if not a.mine or t["source"] == "mine"]
        if not found:
            return print(L(f"Ainda não tens templates. Cria um com {NAME} create.", f"You have no templates yet. Create one with {NAME} create."))
        self.rows(found)

    def do_search(self, a):
        words = plain(" ".join(a.text)).split()
        found = [t for t in self.templates() if all(w in plain(" ".join([t["id"], t["name"], t["description"], *t["tags"]])) for w in words)]
        if not found:
            raise TemplateError(L("Não encontrei nenhum template com isso.", "No template matches that."))
        self.rows(found)

    def do_show(self, a):
        t = self.find(a.template)
        self.summary(t)

        def walk(nodes, path=""):
            for n in nodes:
                if n["type"] == "dir":
                    walk(n["children"], path + n["name"] + "/")
                elif n["content"]:
                    print(f"\n--- {path}{n['name']}\n{n['content'].rstrip()}")
        if a.content:
            walk(t["tree"])

    def save(self, template, template_id=None):
        saved = self.store.save(template, template_id)
        print(tr("“{name}” guardado em myTemplates", name=saved["name"]) + f" ({saved['id']})")

    def apply(self, draft, a):
        if getattr(a, "name", None):
            draft["name"] = a.name
        if a.desc is not None:
            draft["description"] = a.desc
        if a.tags is not None:
            draft["tags"] = [t.strip() for t in a.tags.split(",") if t.strip()]
        for action, values in a.ops or []:
            if action == "content":
                with open(values[1], encoding="utf-8") as file:
                    values = [values[0], file.read()]
            getattr(editor, action)(draft["tree"], *values)

    def do_create(self, a):
        direct = a.ops or a.desc is not None or a.tags is not None
        if not interactive() and not (direct and a.name):
            raise Usage
        draft = {"name": a.name or ask(L("Nome do template", "Template name")), "description": "", "tags": [], "tree": [] if direct else editor.starter()}
        self.apply(draft, a)
        if direct:
            return self.save(draft)
        draft["description"] = ask(tr("Descrição"))
        self.edit(draft)

    def do_edit(self, a):
        t = self.find(a.template, mine=True)
        draft = {k: copy.deepcopy(t[k]) for k in ("name", "description", "tags", "tree")}
        if a.ops or a.name or a.desc is not None or a.tags is not None:
            self.apply(draft, a)
            return self.save(draft, t["id"])
        if not interactive():
            raise Usage
        self.edit(draft, t["id"])

    def edit(self, draft, template_id=None):
        """O Template Creator, linha a linha."""
        actions = [("add src/assets/", ("Juntar uma pasta (acaba em /) ou um ficheiro", "Add a folder (ends in /) or a file")),
                   ("remove src", ("Tirar", "Remove")), ("rename src app", ("Mudar o nome", "Rename")),
                   (L('note src "O código"', 'note src "The code"'), ("Descrever", "Describe")), ("content README.md", ("Escrever o conteúdo de um ficheiro", "Write a file's content")),
                   ("name | desc | tags", ("Mudar o nome, a descrição ou as etiquetas do template", "Change the template's name, description or tags")),
                   ("show", ("Ver como está", "See how it looks")), ("save", ("Guardar e sair", "Save and leave")), ("cancel", ("Sair sem guardar", "Leave without saving"))]

        def tips():
            print()
            table([(k, L(*v)) for k, v in actions])
            print()
        self.summary(draft)
        tips()
        while True:
            try:
                line = input("> ").strip()
                words = shlex.split(line.replace("\\", "/"))
            except ValueError:
                print(L("Faltam aspas nessa linha.", "There's a missing quote in that line."))
                continue
            if not words:
                continue
            action, rest = words[0].lower(), words[1:]
            try:
                if action == "save":
                    return self.save(draft, template_id)
                if action in ("cancel", "quit", "exit"):
                    if confirm(L("Sair sem guardar?", "Leave without saving?")):
                        return None
                elif action == "show":
                    self.summary(draft)
                elif action in ("name", "desc", "tags") and rest:
                    text = " ".join(rest)
                    draft[{"desc": "description"}.get(action, action)] = [t.strip() for t in text.split(",") if t.strip()] if action == "tags" else text
                elif action in ("add", "remove") and rest:
                    for path in rest:
                        getattr(editor, action)(draft["tree"], path)
                    print("\n".join(editor.lines(draft["tree"])))
                elif action == "rename" and len(rest) == 2:
                    editor.rename(draft["tree"], *rest)
                    print("\n".join(editor.lines(draft["tree"])))
                elif action == "note" and len(rest) > 1:
                    editor.note(draft["tree"], rest[0], " ".join(rest[1:]))
                elif action == "content" and len(rest) == 1:
                    editor.content(draft["tree"], rest[0], "")
                    print(L("Escreve o conteúdo. Para acabar, uma linha só com um ponto.", "Type the content. To finish, a line with just a full stop."))
                    text = []
                    while (row := input()) != ".":
                        text.append(row)
                    editor.content(draft["tree"], rest[0], "\n".join(text) + "\n")
                else:
                    tips()
            except TemplateError as error:
                print(error)

    def do_copy(self, a):
        t = self.find(a.template)
        name = a.name or (tr("{name} (cópia)", name=t["name"][:70]) if t["source"] == "mine" else t["name"])
        self.save({**t, "name": name})

    def do_delete(self, a):
        t = self.find(a.template, mine=True)
        if confirm(tr("Apagar “{name}”? Os projetos já criados não mudam.", name=t["name"]), a.yes):
            self.store.delete(t["id"])
            print(tr("“{name}” apagado", name=t["name"]))

    def do_export(self, a):
        if bool(a.template) == a.all:
            raise Usage
        found = [t for t in self.templates() if t["source"] == "mine"] if a.all else [self.find(a.template)]
        if not found:
            raise TemplateError(L("Ainda não tens templates.", "You have no templates yet."))
        out = os.path.expanduser(a.out or ".")
        as_folder = a.all or os.path.isdir(out) or out.endswith(("/", os.sep))
        if as_folder:
            os.makedirs(out, exist_ok=True)
        for t in found:
            path = os.path.join(out, t["id"] + ".json") if as_folder else out
            try:
                with open(path, "w" if a.force else "x", encoding="utf-8", newline="\n") as file:
                    json.dump({k: t[k] for k in ("name", "description", "tags", "tree")}, file, ensure_ascii=False, indent=2)
                    file.write("\n")
            except FileExistsError:
                raise TemplateError(L(f"“{path}” já existe. Junta --force para escrever por cima.", f"“{path}” already exists. Add --force to overwrite.")) from None
            print(path)

    def do_import(self, a):
        found = []
        for path in a.files:  # só guarda se estiverem todos bem
            try:
                with open(os.path.expanduser(path), encoding="utf-8") as file:
                    found.append(clean_template(json.load(file)))
            except TemplateError as error:
                raise TemplateError(f"{path}: {error}") from None
            except ValueError:
                raise TemplateError(f"{path}: " + tr("Esse ficheiro não é um template.")) from None
        for template in found:
            self.save(template)

    def do_scan(self, a):
        groups = scan(os.path.abspath(os.path.expanduser(a.folder or ".")))
        if not groups:
            raise TemplateError(tr("Não encontrei projetos nessa pasta. Escolhe a pasta que contém os teus projetos."))
        for i, g in enumerate(groups, 1):
            print(f"{i}. " + ", ".join(g["projects"]) + (f"  ({tr('{p}% de semelhança média', p=g['similarity'])})" if g["similarity"] is not None else ""))
            print("\n".join(editor.lines(g["template"]["tree"], "   ")) + "\n")
        pick = a.save
        if pick is None and interactive():
            answer = ask(L("Número do que queres guardar como template (Enter para nenhum)", "Number to save as a template (Enter for none)"))
            if not answer:
                return
            pick = int(answer) if answer.isdigit() else 0
            a.name = a.name or ask(L("Nome do template", "Template name"), groups[pick - 1]["template"]["name"] if 0 < pick <= len(groups) else "")
        if pick is not None:
            if not 0 < pick <= len(groups):
                raise TemplateError(L("Esse número não está na lista.", "That number isn't on the list."))
            template = groups[pick - 1]["template"]
            self.save({**template, "name": a.name or template["name"]})

    def do_from(self, a):
        template = scan(os.path.abspath(os.path.expanduser(a.folder)), True)[0]["template"]
        template["name"] = a.name or template["name"]
        self.summary(template)
        if confirm(tr("Guardar template") + "?", a.yes):
            self.save(template)

    # ---------- ferramentas ----------
    def known_tools(self):
        """(verificadas, outras instaladas, se se conseguiu ler a lista). Cada uma com o seu "state"."""
        found, warnings = self.tools.list()
        for warning in warnings:
            print(tr("Não consegui abrir: {what}", what=warning), file=sys.stderr)
        mine, online = {t["id"]: t for t in found}, True
        try:
            listed = available()
        except TemplateError:
            listed, online = [], False
        out = []
        for t in listed:
            here = mine.get(t["id"])
            if here and (here["linked"] or here["source"].lower() == t["repo"].lower()):
                mine.pop(t["id"])
                version = L(f"instalada, há a {t['version']}", f"installed, {t['version']} available") if not here["linked"] and t["version"] and newer(t["version"], here["version"]) else L("instalada", "installed")
                out.append({**t, **here, "repo": t["repo"], "installed": True, "state": L("instalada, é uma pasta tua", "installed, a folder of yours") if here["linked"] else version, "old": t["version"] if "," in version else ""})
            elif not here:
                out.append({**t, "installed": False, "state": L("por instalar", "not installed"), "old": ""})
        rest = [{**t, "installed": True, "old": "", "state": L("uma pasta tua", "a folder of yours") if t["linked"] else L("instalada", "installed") if self.tools.verified(t["id"]) else L("instalada, não verificada", "installed, not verified")} for t in mine.values()]
        return out, rest, online

    def find_tool(self, tool_id):
        """Uma ferramenta instalada, ou uma verificada que ainda não o está."""
        if self.tools.has(tool_id):
            return {**self.tools.get(tool_id), "installed": True}
        try:
            return next(({**t, "installed": False} for t in available() if t["id"] == tool_id), None)
        except TemplateError:
            return None  # sem internet

    def do_tools(self, a):
        if a.tool:
            tool = self.find_tool(a.tool.lower())
            if not tool:
                raise TemplateError(L(f"Não há nenhuma ferramenta “{a.tool}”. Vê as que há com {NAME} tools.", f"There is no “{a.tool}” tool. See them with {NAME} tools."))
            return self.tool_help(tool)
        listed, rest, online = self.known_tools()

        def show(title, tools):
            print(title)
            if a.short:
                wide, long = max(len(t["id"]) for t in tools), max(len(t["version"]) for t in tools)
                return table([(f"{t['id'].ljust(wide)}  {t['version'].ljust(long)}  {t['state']}", t["description"]) for t in tools])
            for t in tools:
                print(f"\n  {t['name']} {t['version']}".rstrip() + f"  [{t['state']}]")
                for line in t["can"] or [t["description"]]:
                    print(f"    - {line}" if t["can"] else f"    {line}")
                if t["commands"]:
                    print("    " + L("Comandos: ", "Commands: ") + ", ".join(t["commands"]))
                print("    " + (L("Mais: ", "More: ") + f"{NAME} help {t['id']}" if t["installed"] else L("Instalar: ", "Install: ") + f"{NAME} install {t['id']}"))
        if listed:
            n, old = sum(t["installed"] for t in listed), [t for t in listed if t["old"]]
            show(L(f"Ferramentas verificadas: {len(listed)}, {n} {'instalada' if n == 1 else 'instaladas'}", f"Verified tools: {len(listed)}, {n} installed")
                 + (L(f", {len(old)} com versão nova", f", {len(old)} with a new version") if old else ""), listed)
        if rest:
            show(("\n" if listed else "") + (L("Outras que tens", "Others you have") if listed else L("Instaladas", "Installed")), rest)
        if not online:
            print(("\n" if rest else "") + L("Sem internet não consigo ler a lista das ferramentas verificadas.", "Without internet I can't read the list of verified tools."))
        elif not listed and not rest:
            print(tr("Ainda não tens ferramentas instaladas.") + "\n" + L(f"Faz a tua com {NAME} new-tool NOME.", f"Make your own with {NAME} new-tool NAME."))
        if any(t["old"] for t in listed):
            print("\n" + L(f"Para receber as versões novas: {NAME} update", f"To get the new versions: {NAME} update"))
        if listed:
            print("\n" + L(f"{NAME} help FERRAMENTA mostra tudo sobre uma. {NAME} FERRAMENTA abre a interface dela.", f"{NAME} help TOOL shows everything about one. {NAME} TOOL opens its interface."))

    def do_install(self, a):
        source = self.tools.resolve(a.tool)
        if source["kind"] == "repo":
            question = tr("“{repo}” não está na lista de ferramentas aprovadas. Os projetos que ela cria têm código de quem a fez. Confias nessa pessoa?", repo=source["repo"])
            if not confirm(question, a.yes):
                return print(L("Não instalei nada.", "Nothing was installed."))
        tool = self.tools.install(source)
        print(tr("“{name}” instalada", name=tool["name"]) + f" ({tool['version']}). " + L(f"Abre-a com: {NAME} {tool['id']}. O que faz: {NAME} help {tool['id']}", f"Open it with: {NAME} {tool['id']}. What it does: {NAME} help {tool['id']}"))

    def do_update(self, a):
        if a.tool:
            tool = self.tools.get(a.tool.lower())
            if tool["linked"]:
                raise TemplateError(L("Essa ferramenta é uma pasta tua: já usa sempre o que lá está.", "That tool is a folder of yours: it always uses what's there."))
        found = [t for t in self.tools.updates() if not a.tool or t["id"] == a.tool.lower()]
        for t in found:
            if not a.check:
                self.tools.install(t["from"])
            print(f"{t['name']}: {t['version']} -> {t['latest']}")
        if a.tool:
            return None if found else print(L("Já tens a versão mais recente.", "You already have the latest version."))
        app = update.check()  # fica para o fim, porque troca os ficheiros deste programa
        if app["newer"]:
            if not a.check:
                print(L("A atualizar o Easy Templates...", "Updating Easy Templates..."), flush=True)
                update.install_here(app["tag"])
            print(f"Easy Templates: {app['version']} -> {app['latest']}")
        elif not found:
            print(L(f"Está tudo atualizado (Easy Templates {app['version']}).", f"Everything is up to date (Easy Templates {app['version']})."))

    def do_uninstall(self, a):
        tool_id = a.tool.lower()
        self.tools.folder(tool_id)
        if confirm(tr("Remover “{name}”? Os projetos já criados não mudam.", name=tool_id), a.yes):
            self.tools.remove(tool_id)
            print(tr("“{name}” removida", name=tool_id))

    def do_new_tool(self, a):
        result = starter(os.path.abspath(os.path.expanduser(a.folder or os.getcwd())), a.name)
        print(L("Ferramenta criada: ", "Tool created: ") + result["path"])
        if self.tools.has(result["id"]):
            return print(L(f"Já tens outra “{result['id']}” instalada. Para usar esta: ", f"You already have another “{result['id']}” installed. To use this one: ") + f"{NAME} install {shlex.quote(result['path'])}")
        self.tools.install({"kind": "folder", "path": result["path"]})
        print(L(f"Já está instalada. Abre-a com: {NAME} {result['id']}", f"It's already installed. Open it with: {NAME} {result['id']}"))

    def run_tool(self, tool_id, argv):
        """easytp FERRAMENTA [new NOME ... | help]"""
        tool = {**self.tools.get(tool_id), "installed": True}
        action = argv.pop(0) if argv else "open"
        called = f"{NAME} {tool_id}"
        if action in ("help", "--help", "-h"):
            what = argv[0].lower() if argv else None
            if what and what not in tool["commands"] and tool["commands"]:
                return self.tools.run(tool_id, ["help", *argv], called)  # o guia completo está na ferramenta
            return self.tool_help(tool, what)
        if {"--help", "-h"} & set(argv):
            return self.tool_help(tool, action if action in tool["commands"] else None)
        if action in ("--version", "-v", "version"):
            return print(f"{tool['name']} {tool['version']}")
        p = Parser()
        if action == "open" or action == "--no-browser":
            return self.do_app(argparse.Namespace(port=8765, no_browser=action == "--no-browser"), tool_id)
        own = tool["commands"].get(action)
        if own and (action != "new" or argv and (argv[0].lower().endswith((".json", ".png", ".jpg", ".jpeg")) or own["folder"] and os.path.isdir(argv[0]))):
            if not tool["linked"] and not self.tools.verified(tool_id):
                raise TemplateError(L(f"Só corro comandos de ferramentas verificadas, e não sei se esta cópia o é. Se está em {NAME} tools, corre {NAME} install {tool_id}.",
                                      f"I only run commands from verified tools, and I can't tell if this copy is one. If it's in {NAME} tools, run {NAME} install {tool_id}."))
            sys.stdout.flush()
            return self.tools.run(tool_id, [action, *argv], called)
        if action != "new":
            raise TemplateError(L(f"“{tool_id}” não tem o comando “{action}”. Vê os que há com {NAME} {tool_id} help.",
                                  f"“{tool_id}” has no “{action}” command. See them with {NAME} {tool_id} help."))
        p.add_argument("project", nargs="?")
        for flag in ("--in", "--desc", "--base"):
            p.add_argument(flag, dest="_" + flag[2:])
        for flag in ("--git", "--open", "--dry-run"):
            p.add_argument(flag, dest="_" + flag[2:].replace("-", "_"), action="store_true")
        for o in tool["options"]:
            if o["type"] == "bool":
                p.add_argument("--" + o["id"], dest=o["id"], action="store_true", default=None)
                p.add_argument("--no-" + o["id"], dest=o["id"], action="store_false", default=None)
            else:
                p.add_argument("--" + o["id"], dest=o["id"], type=float if o["type"] == "number" else str)
        a = vars(p.parse_intermixed_args(argv))
        name = a["project"] or (ask(tr("Nome do projeto")) if interactive() else "")
        if not name:
            raise Usage
        check_name(name.strip())
        options = {o["id"]: a[o["id"]] for o in tool["options"] if a[o["id"]] is not None}
        options = {k: int(v) if isinstance(v, float) and v.is_integer() else v for k, v in options.items()}
        parent, folder = os.path.abspath(os.path.expanduser(a["_in"] or os.getcwd())), self.tools.folder(tool_id)
        if a["_dry_run"]:
            print(os.path.join(parent, name.strip()) + os.sep)
            print("\n".join(editor.lines(folders(plan(folder, tool, name.strip(), a["_desc"] or "", a["_base"], options)))))
            return print("\n" + L("Foi só uma simulação: não criei nada.", "This was only a preview: nothing was created."))
        result = create(folder, tool, parent, name, a["_desc"] or "", a["_base"], options, git=a["_git"])
        print(tr("Projeto criado") + ": " + result["path"])
        if result["warning"]:
            print(result["warning"], file=sys.stderr)
        if a["_open"]:
            from .server import open_folder
            open_folder(result["path"])

    def tool_help(self, tool, command=None):
        me, commands = f"{NAME} {tool['id']}", tool["commands"]
        if command and command not in commands and command != "new":
            raise TemplateError(L(f"“{tool['id']}” não tem o comando “{command}”. Vê os que há com {NAME} help {tool['id']}.", f"“{tool['id']}” has no “{command}” command. See them with {NAME} help {tool['id']}."))
        if command in commands:
            c = commands[command]
            print(c["about"] + "\n\n" + L("Uso: ", "Usage: ") + " ".join(x for x in (me, command, c["use"]) if x) + (L(" [opções]", " [options]") if c["options"] else ""))
            if c["more"]:
                print("\n" + c["more"])
            if c["options"]:
                print("\n" + L("Opções", "Options"))
                table(c["options"])
            if c["examples"]:
                print("\n" + L("Exemplos", "Examples"))
                print("\n".join(f"  {me} {e}" for e in c["examples"]))
            if command == "new" and tool["installed"]:
                print("\n" + L(f"{me} new NOME cria um projeto com um exemplo. As opções estão em {NAME} help {tool['id']}.", f"{me} new NAME creates a project with an example. Its options are in {NAME} help {tool['id']}."))
            if not tool["installed"]:
                print("\n" + L("Para instalar: ", "To install: ") + f"{NAME} install {tool['id']}")
            return
        print(f"{tool['name']} {tool['version']}".rstrip() + ("" if tool["installed"] else L("  [por instalar]", "  [not installed]")) + (f"\n{tool['description']}" if tool["description"] else ""))
        if tool["can"]:
            print("\n" + L("O que dá para fazer", "What you can do"))
            print("\n".join(f"  - {c}" for c in tool["can"]))
        if commands:
            print("\n" + L("Comandos", "Commands"))
            table([(" ".join(x for x in (key, c["use"]) if x), c["about"]) for key, c in commands.items()])
        if not tool["installed"]:
            return print("\n" + L("Para instalar", "To install") + f"\n  {NAME} install {tool['id']}\n\n" + L("Código", "Code") + f": https://github.com/{tool['repo']}")
        print("\n" + L("Com o Easy Templates", "With Easy Templates"))
        table([(me, L("Abrir a interface", "Open the interface")), (f"{me} new {L('NOME', 'NAME')} [{L('opções', 'options')}]", L("Criar um projeto com um exemplo", "Create a project with an example"))])
        rows = [(L(*IN), L("Pasta onde criar", "Where to create it")), ("--desc " + L("TEXTO", "TEXT"), tr("Descrição do projeto")),
                ("--base", ", ".join(tool["bases"])), ("--git", tr("Iniciar repositório Git")), ("--open", L("Abrir a pasta no fim", "Open the folder when done")),
                ("--dry-run", L("Mostrar o que ia criar, sem criar nada", "Show what would be created, without creating it"))]
        for o in tool["options"]:
            on = o["default"] is True
            flag = "--" + ("no-" if on else "") + o["id"] + {"bool": "", "text": " " + L("TEXTO", "TEXT"), "number": " " + L("NÚMERO", "NUMBER"), "choice": " " + "|".join(o.get("choices", {}))}[o["type"]]
            rows.append((flag, (L("Desligar: ", "Turn off: ") if on else "") + o["name"] + ("" if o["type"] == "bool" or o["default"] == "" else f" ({o['default']})")))
        print("\n" + L("Opções de new NOME", "Options for new NAME"))
        table(rows)
        if commands:
            first = next(iter(commands))
            print("\n" + L("Mais ajuda", "More help"))
            table([(f"{me} help {first}", L("as opções e exemplos de um comando", "one command's options and examples")), (f"{me} help {L('guia', 'guide')}", L("o guia completo", "the full guide"))])

    def do_app(self, a, tool=None):
        from .server import make_server
        try:
            server = make_server(a.port)
        except OSError:
            server = make_server(0)  # porta ocupada: usa uma livre
        url = f"http://127.0.0.1:{server.server_port}/" + (f"#ferramenta-{tool}" if tool else "")
        print(L(f"Easy Templates em {url}  (Ctrl+C para sair)", f"Easy Templates at {url}  (Ctrl+C to quit)"), flush=True)
        if not a.no_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print()
        finally:
            server.server_close()

    def do_vars(self, a):
        example = variables(L("Olá Mundo", "Hello World"), L("Um exemplo", "An example"))
        about = {"nome": tr("Nome do projeto"), "slug": tr("Nome sem espaços nem acentos"), "descricao": tr("Descrição do projeto"), "data": tr("Data de hoje"), "ano": tr("Ano atual")}
        print(tr("Preenchido ao criar o projeto") + ". " + tr("Usa em nomes e no conteúdo dos ficheiros.") + "\n")
        table([("{{" + k + "}}", f"{about[k]}, {L('como', 'like')} “{render('{{' + k + '}}', example)}”") for k in example])

    def do_help(self, a):
        if a.command and a.command not in COMMANDS:
            tool = self.find_tool(a.command.lower())
            if not tool:
                raise TemplateError(unknown(a.command))
            return self.tool_help(tool, a.sub)
        show_help(a.command, [] if a.command else self.tools.list()[0])

    def do_version(self, a):
        print(f"Easy Templates {__version__}\n" + L("Os teus templates: ", "Your templates: ") + self.store.dirs["mine"])


# ---------- argumentos ----------
class Parser(argparse.ArgumentParser):
    def __init__(self):
        super().__init__(add_help=False, allow_abbrev=False)

    def error(self, message):
        raise Usage


class Op(argparse.Action):
    """Guarda as mudanças pela ordem em que foram escritas."""
    def __call__(self, parser, namespace, values, option_string=None):
        namespace.ops = (namespace.ops or []) + [(option_string.lstrip("-"), values)]


def parser_for(name):
    p = Parser()
    if name == "new":
        p.add_argument("template", nargs="?")
        p.add_argument("name", nargs="?")
        p.add_argument("--in", dest="folder")
        p.add_argument("--desc")
        for flag in ("--git", "--no-gitkeep", "--open", "--dry-run"):
            p.add_argument(flag, action="store_true")
    elif name in ("create", "edit"):
        p.add_argument(*(["name"] if name == "create" else ["template"]), nargs="?" if name == "create" else None)
        if name == "edit":
            p.add_argument("--name")
        p.add_argument("--desc")
        p.add_argument("--tags")
        for flag, n in (("--add", 1), ("--remove", 1), ("--rename", 2), ("--note", 2), ("--content", 2)):
            p.add_argument(flag, dest="ops", action=Op, nargs=n)
    elif name in ("show", "delete"):
        p.add_argument("template")
        p.add_argument(*(["--content"] if name == "show" else ["--yes", "-y"]), action="store_true")
    elif name == "copy":
        p.add_argument("template")
        p.add_argument("name", nargs="?")
    elif name == "export":
        p.add_argument("template", nargs="?")
        p.add_argument("--all", action="store_true")
        p.add_argument("--out")
        p.add_argument("--force", action="store_true")
    elif name == "import":
        p.add_argument("files", nargs="+")
    elif name == "list":
        p.add_argument("--mine", action="store_true")
    elif name == "search":
        p.add_argument("text", nargs="+")
    elif name == "scan":
        p.add_argument("folder", nargs="?")
        p.add_argument("--save", type=int)
        p.add_argument("--name")
    elif name == "from":
        p.add_argument("folder")
        p.add_argument("--name")
        p.add_argument("--yes", "-y", action="store_true")
    elif name in ("install", "uninstall"):
        p.add_argument("tool")
        p.add_argument("--yes", "-y", action="store_true")
    elif name == "update":
        p.add_argument("tool", nargs="?")
        p.add_argument("--check", action="store_true")
    elif name == "new-tool":
        p.add_argument("name")
        p.add_argument("--in", dest="folder")
    elif name == "app":
        p.add_argument("--port", type=int, default=8765)
        p.add_argument("--no-browser", action="store_true")
    elif name == "help":
        p.add_argument("command", nargs="?")
        p.add_argument("sub", nargs="?")
    elif name == "tools":
        p.add_argument("tool", nargs="?")
        p.add_argument("--short", action="store_true")
    return p


def unknown(name):
    near = difflib.get_close_matches(name.lower(), COMMANDS, 1, 0.5)
    return L(f"O comando “{name}” não existe.", f"There is no command “{name}”.") + (
        L(" Querias dizer ", " Did you mean ") + near[0] + "?" if near else L(f" Vê todos com {NAME} help.", f" See them all with {NAME} help."))


def main(argv=None, store=None):
    if sys.version_info < (3, 9):
        sys.exit("Easy Templates: Python 3.9+")
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")  # terminais antigos sem acentos
    lang.use("pt" if lang.system() == "pt" else "en")
    argv = list(sys.argv[1:] if argv is None else argv)
    name = argv.pop(0) if argv else "help"
    name = {"-h": "help", "--help": "help", "--version": "version", "-v": "version"}.get(name, name)
    try:
        if name not in COMMANDS:
            cli = Cli(store)
            if not cli.tools.has(name):
                ready = cli.find_tool(name.lower())
                if ready:
                    text = L(f"A ferramenta “{ready['name']}” ainda não está instalada.", f"The “{ready['name']}” tool isn't installed yet.")
                    if not interactive() or not confirm(text + L(" Instalar agora?", " Install it now?")):
                        raise TemplateError(L(f"Para a instalar: {NAME} install {ready['id']}", f"To install it: {NAME} install {ready['id']}") if interactive() else text + L(f" Instala-a com {NAME} install {ready['id']}.", f" Install it with {NAME} install {ready['id']}."))
                    name = ready["id"]
                    cli.do_install(argparse.Namespace(tool=name, yes=True))
            if not cli.tools.has(name):
                near = difflib.get_close_matches(name.lower(), [t["id"] for t in cli.tools.list()[0]], 1, 0.6)
                raise TemplateError(L(f"O comando “{name}” não existe. Querias dizer {near[0]}?", f"There is no command “{name}”. Did you mean {near[0]}?") if near else unknown(name))
            try:
                return cli.run_tool(name, argv) or 0
            except Usage:
                print(L(f"Não percebi esse comando. Vê as opções com {NAME} {name} help.", f"I didn't understand that command. See the options with {NAME} {name} help."), file=sys.stderr)
                return 2
        if "--help" in argv or "-h" in argv:
            name, argv = "help", [name]
        try:
            getattr(Cli(store), "do_" + name.replace("-", "_"))(parser_for(name).parse_intermixed_args(argv))
        except Usage:
            print(L("Não percebi esse comando. Uso: ", "I didn't understand that command. Usage: ") + usage(name) + "\n"
                  + L(f"Vê as opções com {NAME} help {name}.", f"See the options with {NAME} help {name}."), file=sys.stderr)
            return 2
    except TemplateError as error:
        print(error, file=sys.stderr)
        return 1
    except UnicodeDecodeError:
        print(L("Esse ficheiro não é de texto.", "That isn't a text file."), file=sys.stderr)
        return 1
    except OSError as error:
        print(f"{error.filename or ''}: {error.strerror or error}".lstrip(": "), file=sys.stderr)
        return 1
    except (KeyboardInterrupt, EOFError):
        print()
        return 130
    return 0
