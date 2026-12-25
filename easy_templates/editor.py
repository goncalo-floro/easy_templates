"""Mudar a árvore de um template por caminhos, como "src/assets/" ou "docs/guia.md". Uma barra no fim é uma pasta."""
from .lang import tr
from .tree import TemplateError, check_name

README = "# {{nome}}\n\n{{descricao}}\n"


def starter():
    return [{"type": "dir", "name": "src", "note": "", "children": []},
            {"type": "file", "name": "README.md", "note": "", "content": README}]


def parts(path):
    found = [p for p in path.replace("\\", "/").split("/") if p]
    if not found:
        raise TemplateError(tr("Há uma pasta ou ficheiro sem nome."))
    return [check_name(p) for p in found]


def find(tree, path):
    """Devolve (irmãos, nó). O nó é None se não existir."""
    names, siblings = parts(path), tree
    for i, name in enumerate(names):
        node = next((n for n in siblings if n["name"].lower() == name.lower()), None)
        if i == len(names) - 1:
            return siblings, node
        if not node or node["type"] != "dir":
            return siblings, None
        siblings = node["children"]


def need(tree, path):
    siblings, node = find(tree, path)
    if not node:
        raise TemplateError(tr("Não encontrei “{name}” neste template.", name=path))
    return siblings, node


def add(tree, path):
    """Cria também as pastas que faltarem pelo caminho."""
    names, siblings = parts(path), tree
    is_dir = path.replace("\\", "/").endswith("/")
    for i, name in enumerate(names):
        node = next((n for n in siblings if n["name"].lower() == name.lower()), None)
        last = i == len(names) - 1
        kind = "dir" if is_dir or not last else "file"
        if node and (last or node["type"] != "dir"):
            raise TemplateError(tr("“{name}” está repetido na mesma pasta.", name=name))
        if not node:
            node = {"type": kind, "name": name, "note": "", **({"children": []} if kind == "dir" else {"content": ""})}
            siblings.append(node)
        siblings = node.get("children")


def remove(tree, path):
    siblings, node = need(tree, path)
    siblings.remove(node)


def rename(tree, path, name):
    siblings, node = need(tree, path)
    check_name(name)
    if any(n is not node and n["name"].lower() == name.lower() for n in siblings):
        raise TemplateError(tr("“{name}” está repetido na mesma pasta.", name=name))
    node["name"] = name


def note(tree, path, text):
    need(tree, path)[1]["note"] = text


def content(tree, path, text):
    node = need(tree, path)[1]
    if node["type"] != "file":
        raise TemplateError(tr("“{name}” é uma pasta, não tem conteúdo.", name=path))
    node["content"] = text


def lines(nodes, prefix=""):
    """Desenha a árvore, uma linha por pasta ou ficheiro."""
    for i, node in enumerate(nodes):
        last = i == len(nodes) - 1
        name = node["name"] + ("/" if node["type"] == "dir" else "")
        yield prefix + ("└── " if last else "├── ") + name + (f"   ({node['note']})" if node["note"] else "")
        if node["type"] == "dir":
            yield from lines(node["children"], prefix + ("    " if last else "│   "))


def count(nodes):
    dirs = files = 0
    for node in nodes:
        if node["type"] == "dir":
            d, f = count(node["children"])
            dirs, files = dirs + d + 1, files + f
        else:
            files += 1
    return dirs, files
