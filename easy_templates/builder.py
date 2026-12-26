"""Cria um projeto no disco a partir de um template."""
import datetime
import json
import os
import re
import secrets
import shutil
import subprocess

from .lang import tr
from .tree import TemplateError, check_name, clean_tree, slugify

_VAR = re.compile(r"\{\{\s*([a-z][a-z0-9-]*)\s*\}\}")
_ESCAPED = (".json", ".toml", ".godot")


def variables(name, description):
    today = datetime.date.today()
    return {"nome": name, "slug": slugify(name), "descricao": description.strip(),
            "data": today.isoformat(), "ano": str(today.year)}


def render(text, values, filename="", escaped=_ESCAPED):
    """Troca {{nome}}, {{slug}}, ... Em JSON/TOML/Godot escapa aspas e quebras de linha."""
    escape = filename.lower().endswith(escaped)

    def swap(match):
        if match.group(1) not in values:
            return match.group(0)
        value = values[match.group(1)]
        return json.dumps(value, ensure_ascii=False)[1:-1] if escape else value

    return _VAR.sub(swap, text)


def render_tree(nodes, values):
    def walk(items):
        out = []
        for node in items:
            name = render(node["name"], values)
            node = {**node, "name": name}
            if node["type"] == "dir":
                node["children"] = walk(node["children"])
            else:
                node["content"] = render(node["content"], values, name)
            out.append(node)
        return out
    return clean_tree(walk(nodes))  # os nomes finais também têm de ser válidos


def _write(nodes, folder, gitkeep):
    if not nodes and gitkeep:
        open(os.path.join(folder, ".gitkeep"), "w").close()
    for node in nodes:
        path = os.path.join(folder, node["name"])
        if node["type"] == "dir":
            os.mkdir(path)
            _write(node["children"], path, gitkeep)
        else:
            with open(path, "x", encoding="utf-8", newline="\n") as file:
                file.write(node["content"])


def create_project(template, parent, name, description="", gitkeep=True, git=False):
    name = check_name((name or "").strip())
    tree = render_tree(template["tree"], variables(name, description or ""))
    return build(parent, name, lambda work: _write(tree, work, gitkeep), git)


def build(parent, name, write, git=False):
    """Cria parent/name, com o que write(pasta) lá puser. Nunca escreve por cima do que já existe."""
    parent = os.path.expanduser((parent or "").strip())
    if not os.path.isabs(parent) or not os.path.isdir(parent):
        raise TemplateError(tr("Escolhe uma pasta de destino que exista."))
    target = os.path.join(parent, name)
    if os.path.lexists(target):
        raise TemplateError(tr("Já existe “{name}” nessa pasta. Escolhe outro nome.", name=name))

    # Monta tudo ao lado e só no fim muda o nome: se falhar, não fica nada a meio.
    temp = None
    try:
        # Sem tempfile.mkdtemp: no Windows daria ao projeto permissões diferentes das da pasta.
        folder = os.path.join(parent, ".easy-templates-" + secrets.token_hex(6))
        os.mkdir(folder)
        temp = folder
        work = os.path.join(temp, "p")
        os.mkdir(work)
        write(work)
        os.rename(work, target)
    except PermissionError:
        raise TemplateError(tr("Não tenho permissão para escrever nessa pasta.")) from None
    except OSError as error:
        raise TemplateError(tr("Não consegui criar o projeto: {what}", what=error.strerror or error)) from None
    finally:
        if temp:
            shutil.rmtree(temp, ignore_errors=True)

    warning = ""
    if git:
        try:
            subprocess.run(["git", "init", "-q"], cwd=target, check=True, capture_output=True, timeout=20,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))  # sem janela preta no Windows
        except (OSError, subprocess.SubprocessError):
            warning = tr("O projeto foi criado, mas o git init falhou. O Git está instalado?")
    return {"path": target, "warning": warning}
