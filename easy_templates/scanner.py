"""Lê pastas de projetos, junta as que têm estrutura parecida e sugere templates.

Só olha para nomes de pastas e ficheiros. Nunca lê o conteúdo dos ficheiros.
"""
import math
import os
from collections import Counter

from .lang import tr
from .tree import TemplateError, check_name

IGNORE = {"node_modules", "__pycache__", "venv", "env", "bin", "obj", "build", "dist", "target",
          "addons", "out", "coverage"}
KEEP_HIDDEN = {".github"}
# Ficheiros de raiz que dizem que tipo de projeto é, e contam para a semelhança.
MARKERS = {"project.godot", "export_presets.cfg", "dockerfile", "docker-compose.yml", "package.json",
           "requirements.txt", "pyproject.toml", "index.html", "pom.xml", "pubspec.yaml", "cargo.toml",
           "go.mod", "nginx.conf", "sonar-project.properties", "main.py", "makefile", "cmakelists.txt"}
# Também entram na sugestão, mas quase todos os projetos os têm.
COMMON = {"readme.md", ".gitignore", ".gitattributes", ".editorconfig", ".dockerignore", ".env.example",
          "license", "schemas.py", "app.py"}
DEPTH = 3
MAX_DIRS = 1500
THRESHOLD = 0.4
README = "# {{nome}}\n\n{{descricao}}\n"


def _norm(path):
    return path.lower().replace("_", "-").replace(" ", "-")


def _wanted(name):
    return name.lower() not in IGNORE and (not name.startswith(".") or name in KEEP_HIDDEN)


def read_project(path):
    """{"name", "dirs": {normalizado: original}, "files": {...}} até DEPTH níveis."""
    dirs, files = {}, {}
    pending = [(path, "", 1)]
    while pending and len(dirs) < MAX_DIRS:
        folder, prefix, depth = pending.pop(0)
        try:
            entries = sorted(os.scandir(folder), key=lambda e: e.name.lower())
        except OSError:
            continue
        for entry in entries:
            try:
                is_dir = entry.is_dir(follow_symlinks=False)
            except OSError:
                continue
            if is_dir and _wanted(entry.name):
                try:
                    check_name(entry.name)
                except TemplateError:
                    continue
                rel = prefix + entry.name
                dirs.setdefault(_norm(rel), rel)
                if depth < DEPTH:
                    pending.append((entry.path, rel + "/", depth + 1))
            elif not is_dir and depth == 1 and entry.name.lower() in MARKERS | COMMON:
                files[entry.name.lower()] = entry.name
    return {"name": os.path.basename(os.path.normpath(path)) or path, "dirs": dirs, "files": files}


def _features(project):
    weights = {}
    for path in project["dirs"]:
        level = path.count("/")
        if level < 2 and not path.startswith(".github"):
            weights["d:" + path] = 3 if level == 0 else 0.1
    for name in project["files"]:
        if name in MARKERS:
            weights["f:" + name] = 3
    return weights


def similarity(a, b):
    """0 a 1: peso do que têm em comum sobre o peso de tudo."""
    a, b = _features(a), _features(b)
    union = sum({**a, **b}.values())
    return sum(w for key, w in a.items() if key in b) / union if union else 0


def group(projects):
    """Junta sempre o par de grupos mais parecido, enquanto passar o limiar."""
    score = [[similarity(a, b) for b in projects] for a in projects]
    groups = [[i] for i in range(len(projects))]

    def mean(a, b):
        return sum(score[i][j] for i in a for j in b) / (len(a) * len(b))

    while len(groups) > 1:
        best, x, y = max((mean(a, b), i, j) for i, a in enumerate(groups)
                         for j, b in enumerate(groups) if i < j)
        if best < THRESHOLD:
            break
        groups[x] += groups.pop(y)
    out = []
    for members in groups:
        pairs = [score[i][j] for i in members for j in members if i < j]
        out.append({"projects": [projects[i] for i in members],
                    "similarity": round(100 * sum(pairs) / len(pairs)) if pairs else None})
    return sorted(out, key=lambda g: -len(g["projects"]))


def suggest(projects):
    """Template com o que aparece em pelo menos metade dos projetos (nos dois, se forem dois)."""
    n = len(projects)
    need = n if n <= 2 else math.ceil(n / 2)

    def shared(field):
        counts = Counter(key for p in projects for key in p[field])
        return {key: Counter(p[field][key] for p in projects if key in p[field]).most_common(1)[0][0]
                for key, count in counts.items() if count >= need}

    def note(field, key):
        return tr("Em {k} de {n} projetos", k=sum(key in p[field] for p in projects), n=n) if n > 1 else ""

    root, index = [], {}
    for key, original in sorted(shared("dirs").items(), key=lambda kv: (kv[0].count("/"), kv[0])):
        above = key.rpartition("/")[0]
        siblings = index[above]["children"] if above else root
        node = {"type": "dir", "name": original.rpartition("/")[2], "note": note("dirs", key), "children": []}
        siblings.append(node)
        index[key] = node
    for key, original in sorted(shared("files").items()):
        root.append({"type": "file", "name": original, "note": note("files", key),
                     "content": README if key == "readme.md" else ""})
    names = [p["name"] for p in projects]
    return {"name": names[0] if n == 1 else tr("Template de {names} e outros" if n > 2 else "Template de {names}", names=", ".join(names[:2])),
            "description": tr("Baseado em {names}.", names=", ".join(names)), "tags": [], "tree": root}


def scan(path, single=False):
    path = os.path.expanduser((path or "").strip())
    if not os.path.isabs(path) or not os.path.isdir(path):
        raise TemplateError(tr("Escolhe uma pasta que exista."))
    if single:
        groups = [{"projects": [read_project(path)], "similarity": None}]
    else:
        try:
            folders = sorted((e.path for e in os.scandir(path)
                              if e.is_dir(follow_symlinks=False) and _wanted(e.name)
                              and not e.name.startswith(".")), key=str.lower)
        except OSError:
            raise TemplateError(tr("Não consigo ler essa pasta.")) from None
        if len(folders) > 150:
            raise TemplateError(tr("Essa pasta tem mais de 150 subpastas. Escolhe a pasta onde guardas os projetos."))
        projects = [p for p in map(read_project, folders) if p["dirs"] or p["files"]]
        groups = group(projects)
    return [{"projects": [p["name"] for p in g["projects"]], "similarity": g["similarity"],
             "template": suggest(g["projects"])} for g in groups]
