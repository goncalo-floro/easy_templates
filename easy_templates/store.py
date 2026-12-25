"""Guarda os templates em ficheiros JSON.

templates/    gerais, iguais para toda a gente (só leitura na app); também podem vir todos num só ficheiro
myTemplates/  os da pessoa
"""
import json
import os
import re

from .lang import tr
from .tree import TemplateError, clean_template, slugify

_ID = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")


class Store:
    def __init__(self, general_dir, mine_dir):
        self.dirs = {"general": general_dir, "mine": mine_dir}

    def _path(self, source, template_id):
        if source not in self.dirs or not isinstance(template_id, str) or not _ID.fullmatch(template_id):
            raise TemplateError(tr("Template desconhecido."))
        return os.path.join(self.dirs[source], template_id + ".json")

    def list(self):
        """Devolve (templates, avisos). Um ficheiro estragado não esconde os outros."""
        found, warnings = [], []
        for source, folder in self.dirs.items():
            if folder.endswith(".json"):
                found += [{"id": t["id"], "source": source, **clean_template(t)} for t in self._bundle(folder)]
                continue
            names = sorted(os.listdir(folder)) if os.path.isdir(folder) else []
            for name in names:
                if name.endswith(".json") and _ID.fullmatch(name[:-5]):
                    try:
                        found.append(self.get(source, name[:-5]))
                    except TemplateError as error:
                        warnings.append(f"{name}: {error}")
        return found, warnings

    @staticmethod
    def _bundle(path):
        with open(path, encoding="utf-8") as file:
            return json.load(file)

    def get(self, source, template_id):
        if self.dirs.get(source, "").endswith(".json"):
            for t in self._bundle(self.dirs[source]):
                if t["id"] == template_id:
                    return {"id": template_id, "source": source, **clean_template(t)}
            raise TemplateError(tr("Este template já não existe."))
        try:
            with open(self._path(source, template_id), encoding="utf-8") as file:
                data = clean_template(json.load(file))
        except FileNotFoundError:
            raise TemplateError(tr("Este template já não existe.")) from None
        except (OSError, ValueError) as error:
            if isinstance(error, TemplateError):
                raise
            raise TemplateError(tr("O ficheiro do template está estragado.")) from None
        return {"id": template_id, "source": source, **data}

    def save(self, data, template_id=None):
        """Cria em myTemplates, ou atualiza se vier um id que já lá existe."""
        template = clean_template(data)
        folder = self.dirs["mine"]
        os.makedirs(folder, exist_ok=True)
        if template_id:
            path = self._path("mine", template_id)
            if not os.path.exists(path):
                raise TemplateError(tr("Este template já não existe."))
        else:
            base = slugify(template["name"])
            template_id, n = base, 2
            while os.path.exists(self._path("mine", template_id)):
                template_id, n = f"{base}-{n}", n + 1
            path = self._path("mine", template_id)
        temp = path + ".tmp"
        with open(temp, "w", encoding="utf-8", newline="\n") as file:
            json.dump(template, file, ensure_ascii=False, indent=2)
            file.write("\n")
        os.replace(temp, path)
        return self.get("mine", template_id)

    def delete(self, template_id):
        try:
            os.remove(self._path("mine", template_id))
        except FileNotFoundError:
            raise TemplateError(tr("Este template já não existe.")) from None
