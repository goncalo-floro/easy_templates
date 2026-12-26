"""Atualizar a app a partir das releases do GitHub.

A aplicação de Windows descarrega a versão nova para a pasta update/ e arranca-a de lá.
Essa espera que a antiga feche, troca os ficheiros e abre-se no sítio do costume (ver windows/iniciar.py).
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time

from . import __version__, tools
from .lang import tr
from .paths import INSTALLED, ROOT
from .tree import TemplateError

REPO = "https://github.com/goncalo-floro/easy_templates"
LATEST = "https://api.github.com/repos/goncalo-floro/easy_templates/releases/latest"
PARTS = ("app", "python", "Easy Templates.exe", "LEIA-ME.txt")
MINE = ("myTemplates", "tools")  # o que é da pessoa, dentro de app/


def check(windows=False, latest=LATEST):
    """A versão mais recente, e como se chega a ela."""
    try:
        data = json.loads(tools.download(latest, 5_000_000))
        version = re.fullmatch(r"v?(\d+(?:\.\d+){1,3})", data["tag_name"]).group(1)
        file = next((a for a in data["assets"] if a["name"].endswith("-windows.zip")), None)
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        if isinstance(error, TemplateError):
            raise
        raise TemplateError(tr("Não consegui ver se há uma versão nova.")) from None
    newer = tools.newer(version, __version__)
    out = {"version": __version__, "latest": version, "newer": newer, "tag": data["tag_name"], "page": f"{REPO}/releases/tag/{data['tag_name']}"}
    if windows:
        out["file"] = file
    return out


def install_here(tag):
    """Atualiza a que foi instalada com o pip, ou a pasta do Git."""
    if not re.fullmatch(r"v?\d+(\.\d+){1,3}", tag):
        raise TemplateError(tr("Não consegui ver se há uma versão nova."))
    if INSTALLED:
        command = [sys.executable, "-m", "pip", "install", "--upgrade", "--disable-pip-version-check", f"{REPO}/archive/refs/tags/{tag}.zip"]
    else:
        command = ["git", "-C", ROOT, "pull", "--ff-only"]
    try:
        result = subprocess.run(command, capture_output=True, text=True, errors="replace", timeout=600, stdin=subprocess.DEVNULL)
        problem = result.returncode and (result.stderr.strip() or result.stdout.strip())[-600:]
    except (OSError, subprocess.TimeoutExpired) as error:
        problem = str(error)
    if problem:
        raise TemplateError(tr("Não consegui atualizar: {what}", what=problem))


def prepare(target, latest=LATEST):
    """Descarrega e confirma a versão nova. Devolve a pasta dela, dentro de update/."""
    found = check(True, latest)
    file = found["file"]
    if not found["newer"]:
        raise TemplateError(tr("Já tens a versão mais recente."))
    if not file or not str(file.get("digest") or "").startswith("sha256:"):
        raise TemplateError(tr("Essa versão ainda não tem a aplicação de Windows."))
    data = tools.download(file["browser_download_url"])
    if hashlib.sha256(data).hexdigest() != file["digest"][7:]:
        raise TemplateError(tr("O ficheiro descarregado está estragado."))
    work = os.path.join(target, "update")
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work, exist_ok=True)
    new = os.path.join(work, "new")
    tools.unpack(data, new)
    if not all(os.path.exists(os.path.join(new, part)) for part in PARTS):
        raise TemplateError(tr("O ficheiro descarregado está estragado."))
    return new


def _move(source, target, seconds):
    """No Windows um ficheiro pode ficar preso uns segundos, por exemplo pelo antivírus."""
    end = time.monotonic() + seconds
    while True:
        try:
            return os.rename(source, target)
        except PermissionError:
            if time.monotonic() >= end:
                raise
            time.sleep(0.3)


def swap(new, target, seconds=30):
    """Troca os ficheiros da app pelos novos. Se alguma coisa falhar, fica tudo como estava."""
    work = os.path.join(target, "update")
    ready, old = os.path.join(work, "ready"), os.path.join(work, "old")
    for folder in (ready, old):
        shutil.rmtree(folder, ignore_errors=True)
        os.makedirs(folder)
    for part in PARTS:
        source = os.path.join(new, part)
        (shutil.copytree if os.path.isdir(source) else shutil.copy2)(source, os.path.join(ready, part))
    for part in MINE:
        source = os.path.join(target, "app", part)
        if os.path.isdir(source):
            shutil.rmtree(os.path.join(ready, "app", part), ignore_errors=True)  # os que a pessoa apagou não voltam
            shutil.copytree(source, os.path.join(ready, "app", part))
    done = []
    try:
        for part in PARTS:
            here = os.path.join(target, part)
            if os.path.exists(here):
                _move(here, os.path.join(old, part), seconds)
                done.append((os.path.join(old, part), here))
            _move(os.path.join(ready, part), here, seconds)
            done.append((here, os.path.join(ready, part)))
    except OSError:
        for source, back in reversed(done):
            _move(source, back, seconds)
        raise


def clean(target, tries=20):
    """Apaga o que sobrou da última atualização, já com a versão nova a funcionar."""
    work = os.path.join(target, "update")
    for _ in range(tries):
        if not os.path.isdir(work):
            return
        shutil.rmtree(work, ignore_errors=True)
        time.sleep(0.5)
