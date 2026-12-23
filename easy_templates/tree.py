"""Modelo de um template: validação de nomes e da árvore de pastas.

Nó: {"type": "dir", "name", "note", "children": [...]}
    {"type": "file", "name", "note", "content": "..."}
"""
import re
import unicodedata

MAX_NODES = 2000
MAX_DEPTH = 20
_BAD_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_RESERVED = {"con", "prn", "aux", "nul",
             *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}


class TemplateError(ValueError):
    """Erro com uma mensagem que pode ser mostrada à pessoa."""


def check_name(name):
    """Garante que o nome serve em Windows, macOS e Linux e não sai da pasta."""
    if not isinstance(name, str) or not name.strip():
        raise TemplateError("Há uma pasta ou ficheiro sem nome.")
    if name != name.strip() or name.endswith("."):
        raise TemplateError(f"“{name}” não pode começar ou acabar com espaço, nem acabar com ponto.")
    if _BAD_CHARS.search(name):
        raise TemplateError(f'“{name}” tem caracteres não permitidos (< > : " / \\ | ? *).')
    if name.split(".")[0].lower() in _RESERVED:
        raise TemplateError(f"“{name}” é um nome reservado no Windows.")
    if len(name.encode("utf-8")) > 200:
        raise TemplateError("Há um nome demasiado comprido.")
    return name


def slugify(text):
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "projeto"


def _text(value, limit, what):
    if value is None:
        return ""
    if not isinstance(value, str) or len(value) > limit:
        raise TemplateError(f"{what}: texto inválido ou demasiado longo.")
    return value


def clean_tree(nodes):
    """Devolve uma cópia validada da árvore, só com os campos conhecidos."""
    count = 0

    def walk(items, depth):
        nonlocal count
        if not isinstance(items, list) or depth > MAX_DEPTH:
            raise TemplateError("A estrutura de pastas é inválida ou demasiado funda.")
        seen, out = set(), []
        for item in items:
            count += 1
            if count > MAX_NODES:
                raise TemplateError(f"O template passa os {MAX_NODES} itens.")
            if not isinstance(item, dict) or item.get("type") not in ("dir", "file"):
                raise TemplateError("A estrutura de pastas é inválida.")
            name = check_name(item.get("name"))
            if name.lower() in seen:
                raise TemplateError(f"“{name}” está repetido na mesma pasta.")
            seen.add(name.lower())
            node = {"type": item["type"], "name": name,
                    "note": _text(item.get("note"), 500, "Nota")}
            if item["type"] == "dir":
                node["children"] = walk(item.get("children", []), depth + 1)
            else:
                node["content"] = _text(item.get("content"), 200_000, name)
            out.append(node)
        return out

    return walk(nodes, 1)


def clean_template(data):
    if not isinstance(data, dict):
        raise TemplateError("Isto não é um template válido.")
    name = _text(data.get("name"), 80, "Nome").strip()
    if not name:
        raise TemplateError("Dá um nome ao template.")
    tags = data.get("tags") or []
    if not isinstance(tags, list) or not all(isinstance(t, str) for t in tags):
        raise TemplateError("As etiquetas são inválidas.")
    return {
        "name": name,
        "description": _text(data.get("description"), 1000, "Descrição").strip(),
        "tags": [t.strip()[:30] for t in tags if t.strip()][:8],
        "tree": clean_tree(data.get("tree", [])),
    }
