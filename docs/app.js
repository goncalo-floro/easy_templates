"use strict";
I18N.start();
const $ = (selector, root = document) => root.querySelector(selector);
const view = $("#view"), picker = $("#picker");
const token = $("meta[name=token]").content;
const web = token.startsWith("%"); // site no GitHub Pages, sem servidor Python
const state = { templates: [], draft: null, draftId: null, dirty: false, chosen: null, form: {}, scanPath: "", groups: null, tool: null, approved: null };

// ---------- base ----------
function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else if (key in node && key !== "list") node[key] = value;
    else node.setAttribute(key, value);
  }
  node.append(...children.flat().filter(c => c != null && c !== false));
  return node;
}
const button = (text, onclick, className = "") => el("button", { type: "button", className, onclick }, text);

async function api(action, data = {}) {
  if (web) return Local.run(action, data);
  let response;
  try {
    response = await fetch("/api/" + action, { method: "POST", headers: { "X-Token": token, "X-Lang": I18N.lang, "Content-Type": "application/json" }, body: JSON.stringify(data) });
  } catch { throw new Error(tr("A app já não está a correr. Volta a executar python main.py.")); }
  const result = await response.json();
  if (!response.ok) throw new Error(result.error);
  return result;
}
let toastTimer;
function toast(text) {
  $("#toast").textContent = text;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { $("#toast").textContent = ""; }, 5000);
}
const attempt = fn => async (...args) => { try { await fn(...args); } catch (error) { toast(error.message); } };
const remember = { get(k) { try { return localStorage.getItem(k) || ""; } catch { return ""; } }, set(k, v) { try { localStorage.setItem(k, v); } catch { /* sem armazenamento */ } } };
const clone = value => JSON.parse(JSON.stringify(value));
const keyOf = t => t.source + "/" + t.id;

// Os templates gerais aparecem na língua da pessoa. Os nomes das pastas e dos ficheiros ficam como são criados.
function localize(t) {
  if (t.source !== "general") return t;
  const notes = nodes => nodes.map(n => ({ ...n, note: tr(n.note), ...(n.children && { children: notes(n.children) }) }));
  return { ...t, name: tr(t.name), description: tr(t.description), tags: t.tags.map(tag => tr(tag)), tree: notes(t.tree) };
}
async function loadTemplates() {
  const { templates, warnings, native } = await api("templates");
  state.templates = templates.map(localize);
  state.native = native;
  if (warnings.length) toast(tr("Não consegui abrir: {what}", { what: warnings.join("; ") }));
}
function count(tree) {
  let dirs = 0, files = 0;
  (function walk(nodes) { for (const n of nodes) n.type === "dir" ? (dirs++, walk(n.children)) : files++; })(tree);
  return tr("{a} e {b}", { a: tr("{n} pasta|{n} pastas", { n: dirs }), b: tr("{n} ficheiro|{n} ficheiros", { n: files }) });
}

// ---------- árvore só de leitura ----------
const slugify = s => s.normalize("NFKD").replace(/[^\x00-\x7f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "") || "projeto";
const VARIABLES = /\{\{\s*(nome|slug|descricao|data|ano)\s*\}\}/g;
function projectValues(project, description) {
  const today = new Date(), pad = n => String(n).padStart(2, "0");
  return { nome: project, slug: slugify(project), descricao: description, ano: String(today.getFullYear()),
    data: `${today.getFullYear()}-${pad(today.getMonth() + 1)}-${pad(today.getDate())}` };
}
const fillName = (text, project, description) => { const values = projectValues(project, description); return text.replace(VARIABLES, (_, key) => values[key]); };
// Pastas fechadas. Só muda o que se vê, nunca o template.
const closed = new WeakSet();
const inside = n => tr("{n} item|{n} itens", { n: n.children.length });
const chevron = n => el("span", { className: "chev" + (n.type === "dir" && n.children.length ? "" : " none"), "aria-hidden": "true" });
function treeView(nodes, name = x => x) {
  return el("ul", { className: "tree" }, nodes.map(n => {
    const label = [chevron(n), el("span", { className: "ico " + n.type }), el("span", { className: n.type === "dir" ? "dir" : "", translate: false }, name(n.name))];
    const note = n.note && el("span", { className: "note" }, n.note);
    if (n.type === "file" || !n.children.length) return el("li", {}, label, note);
    const children = Object.assign(treeView(n.children, name), { className: "" });
    const hidden = el("span", { className: "note" }, inside(n));
    const row = el("button", { type: "button", className: "fold", onclick: () => { closed.has(n) ? closed.delete(n) : closed.add(n); show(); } }, label);
    const show = () => { const shut = closed.has(n); children.hidden = shut; hidden.hidden = !shut; row.setAttribute("aria-expanded", String(!shut)); };
    show();
    return el("li", {}, row, hidden, note, children);
  }));
}
function openFolder(title, tree, name, color = "") {
  return el("section", { className: "open " + color, "aria-label": tr("Estrutura") }, el("div", { className: "tab" }, title),
    el("div", { className: "body" }, tree.length ? treeView(tree, name) : el("p", { className: "soft" }, tr("Este template ainda não tem pastas.")), tree.length > 0 && el("p", { className: "sum" }, count(tree))));
}

// Cada template tem sempre a mesma cor de pasta, tirada do nome dele.
const tint = t => "tint" + [...(t?.id || t?.name || "")].reduce((sum, c) => (sum * 8 + c.charCodeAt(0)) % 1009, 29) % 5;
/** As primeiras linhas de um template, para o reconhecer de relance. */
function glimpse(tree, limit = 5) {
  const nodes = [...tree].sort((a, b) => (a.type === "file") - (b.type === "file")), rest = nodes.length - limit;
  return el("div", { className: "glimpse", "aria-hidden": "true" }, nodes.slice(0, rest === 1 ? limit + 1 : limit).map(n => el("span", { translate: false }, el("span", { className: "ico " + n.type }), n.name)), rest > 1 && el("span", { className: "soft" }, tr("e mais {n}", { n: rest })));
}

// ---------- escolher uma pasta ----------
/** Escolhe ficheiros com certas extensões. Devolve os caminhos, ou uma lista vazia. */
function pickFiles(accept, multiple) {
  return new Promise(resolve => {
    let result = [], here = null;
    const chosen = new Set(), error = el("p", { className: "error", role: "alert" }), path = el("p", { className: "path", translate: false }), list = el("div", { className: "folders" }), places = el("div", { className: "row" });
    const use = button(tr("Usar"), () => { result = [...chosen].map(f => join(f)); picker.close(); }, "main"), join = f => here.path.endsWith(here.sep) ? here.path + f : here.path + here.sep + f;
    const go = async where => {
      try {
        const r = here = await api("browse", { path: where, accept });
        remember.set("files", r.path);
        chosen.clear(); use.disabled = true; error.textContent = ""; path.textContent = r.path;
        places.replaceChildren(button(tr("Pasta pessoal"), () => go(r.home)), ...r.drives.map(d => button(d, () => go(d))));
        list.replaceChildren(...[r.parent && button(tr("Subir um nível"), () => go(r.parent)), ...r.folders.map(f => el("button", { type: "button", onclick: () => go(join(f)) }, el("span", { className: "ico dir" }), el("span", { translate: false }, f))),
          ...r.files.map(f => { const b = el("button", { type: "button", onclick: () => { if (!multiple) for (const x of list.children) x.setAttribute("aria-pressed", "false"); if (!multiple) chosen.clear(); chosen.has(f) ? chosen.delete(f) : chosen.add(f); b.setAttribute("aria-pressed", String(chosen.has(f))); use.disabled = !chosen.size; }, ondblclick: () => { result = [join(f)]; picker.close(); } }, el("span", { className: "ico" }), el("span", { translate: false }, f)); b.setAttribute("aria-pressed", "false"); return b; }),
          !r.files.length && el("p", { className: "soft" }, tr("Não há aqui ficheiros destes: {what}", { what: accept.join(" ") }))].filter(Boolean));
        list.scrollTop = 0;
      } catch (e) { if (!here && where) return go(""); error.textContent = e.message; }
    };
    picker.replaceChildren(el("h2", {}, multiple ? tr("Escolher ficheiros") : tr("Escolher ficheiro")), path, places, list, error, el("div", { className: "row" }, use, button(tr("Cancelar"), () => picker.close())));
    picker.addEventListener("close", () => resolve(result), { once: true });
    picker.showModal();
    go(remember.get("files") || "");
  });
}
async function pickFolder(start) {
  if (state.native) return (await api("pick", { path: start })).path; // janela do Windows
  return new Promise(resolve => {
    let current = "";
    const error = el("p", { className: "error", role: "alert" }), path = el("p", { className: "path", translate: false }), folders = el("div", { className: "folders" }), places = el("div", { className: "row" });
    const go = async where => {
      try {
        const r = await api("browse", { path: where });
        error.textContent = ""; current = r.path; path.textContent = r.path;
        places.replaceChildren(button(tr("Pasta pessoal"), () => go(r.home)), ...r.drives.map(d => button(d, () => go(d))));
        folders.replaceChildren(...[r.parent && button(tr("Subir um nível"), () => go(r.parent)),
          ...r.folders.map(f => el("button", { type: "button", onclick: () => go(r.path.endsWith(r.sep) ? r.path + f : r.path + r.sep + f) }, el("span", { className: "ico dir" }), el("span", { translate: false }, f))),
          !r.folders.length && el("p", { className: "soft" }, tr("Não há subpastas aqui."))].filter(Boolean));
        folders.scrollTop = 0;
      } catch (e) {
        if (!current && where) return go("");
        error.textContent = e.message;
      }
    };
    let result = null;
    picker.replaceChildren(el("h2", {}, tr("Escolher pasta")), path, places, folders, error,
      el("div", { className: "row" }, button(tr("Usar esta pasta"), () => { result = current; picker.close(); }, "main"), button(tr("Cancelar"), () => picker.close())));
    picker.addEventListener("close", () => resolve(result), { once: true });
    picker.showModal();
    go(start);
  });
}
function folderField(label, input, onpick) {
  return el("div", { className: "field" }, el("label", { className: "field" }, label, input),
    el("div", { className: "row" }, button(tr("Escolher pasta…"), attempt(async () => {
      const chosen = await pickFolder(input.value.trim());
      if (chosen) { input.value = chosen; onpick(chosen); }
    }))));
}

// No site, a pasta é escolhida na janela do próprio browser.
function webFolder(label, onpick) {
  const name = el("span", { className: "chosen" }), hint = el("p", { className: "soft small" });
  const show = () => {
    name.replaceChildren(...Local.folderName ? [el("span", { className: "ico dir" }), Local.folderName] : [tr("Nenhuma pasta escolhida")]);
    choose.textContent = Local.folderName ? tr("Mudar pasta…") : tr("Escolher pasta…");
  };
  const choose = button("", attempt(async () => { if (await Local.pick()) { show(); onpick(); } }));
  hint.textContent = tr("O browser pede-te autorização. Se recusar a pasta Documentos ou Transferências, escolhe uma lá dentro.");
  show();
  return el("div", { className: "field" }, el("strong", {}, label), el("div", { className: "row" }, name, choose), hint);
}
function filesFolder(onpick) {
  const input = el("input", { type: "file", webkitdirectory: true, onchange: () => { Local.useFiles(input.files); onpick(); } });
  return el("label", { className: "field" }, tr("Pasta"), input, el("span", { className: "soft small" }, tr("O browser pode chamar a isto “carregar”, mas os ficheiros não saem do teu computador.")));
}

// ---------- novo projeto ----------
function newView() {
  const form = state.form;
  form.parent ??= remember.get("parent");
  if (!state.templates.some(t => keyOf(t) === state.chosen)) state.chosen = state.templates[0] && keyOf(state.templates[0]);
  const name = el("input", { type: "text", value: form.name || "", placeholder: tr("O meu projeto"), maxLength: 120, autocomplete: "off" });
  const description = el("textarea", { value: form.description || "", placeholder: tr("Entra no README do projeto") });
  const parent = el("input", { type: "text", value: form.parent, placeholder: tr("Pasta onde guardas os projetos"), autocomplete: "off", spellcheck: false });
  const gitkeep = el("input", { type: "checkbox", checked: form.gitkeep ?? true }), git = el("input", { type: "checkbox", checked: form.git ?? false });
  const error = el("p", { className: "error", role: "alert" }), done = el("div"), info = el("div"), preview = el("div"), list = el("div", { className: "pick" });
  const asZip = web && !Local.canPick;
  const submit = el("button", { className: "main" }, asZip ? tr("Descarregar .zip") : tr("Criar projeto"));
  const chosen = () => state.templates.find(t => keyOf(t) === state.chosen);

  const update = () => {
    Object.assign(form, { name: name.value, description: description.value, parent: parent.value, gitkeep: gitkeep.checked, git: git.checked });
    const t = chosen(), title = name.value.trim() || tr("O meu projeto");
    if (!t) return;
    info.replaceChildren(el("h1", {}, t.name), el("p", { className: "soft" }, t.description));
    const fresh = update.last !== keyOf(t); update.last = keyOf(t); // só se abre outra vez quando se muda de template
    preview.replaceChildren(openFolder(title, t.tree, text => fillName(text, title, description.value), tint(t) + (fresh ? " fresh" : "")));
  };
  const plain = text => text.normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  const search = el("input", { type: "search", placeholder: tr("Procurar template"), "aria-label": tr("Procurar template"), oninput: () => drawList(), onkeydown: e => { if (e.key === "Enter") e.preventDefault(); } });
  const drawList = () => {
    const words = plain(search.value).split(/\s+/).filter(Boolean);
    const section = (title, source) => {
      const items = state.templates.filter(t => t.source === source && words.every(w => plain([t.name, t.description, ...t.tags].join(" ")).includes(w)));
      return items.length ? [el("h2", {}, title), ...items.map(t => el("button", { type: "button", "aria-pressed": String(keyOf(t) === state.chosen),
        onclick: () => { state.chosen = keyOf(t); drawList(); update(); $("[aria-pressed=true]", list).focus(); } }, el("span", { className: "ico dir " + tint(t) }), t.name))] : [];
    };
    const found = [...section("myTemplates", "mine"), ...section(tr("Gerais"), "general")];
    list.replaceChildren(...found.length ? found : [el("p", { className: "soft" }, tr("Nenhum template com isso."))]);
  };
  for (const field of [name, description, parent, gitkeep, git]) field.addEventListener("input", () => { error.textContent = ""; update(); });

  const create = async event => {
    event.preventDefault();
    error.textContent = ""; done.replaceChildren(); submit.disabled = true;
    try {
      const t = chosen();
      if (!t) throw new Error(tr("Escolhe um template."));
      const r = await api("create", { source: t.source, id: t.id, name: name.value, description: description.value, parent: parent.value, gitkeep: gitkeep.checked, git: git.checked });
      remember.set("parent", parent.value.trim());
      done.replaceChildren(el("div", { className: "done", role: "status" }, el("strong", {}, r.zip ? tr("Projeto descarregado") : tr("Projeto criado")), el("span", {}, r.path),
        r.warning && el("span", {}, r.warning), !web && el("div", {}, button(tr("Abrir pasta"), attempt(() => api("open", { path: r.path }))))));
      name.value = ""; description.value = ""; update();
      done.scrollIntoView({ block: "nearest" });
      Scenes.party(submit);
    } catch (e) { error.textContent = e.message; }
    submit.disabled = false;
  };
  drawList(); update();
  view.replaceChildren(el("div", { className: "new" }, el("div", { className: "side" }, state.templates.length > 6 && search, list),
    el("form", { className: "sheet", onsubmit: create }, info,
      el("label", { className: "field" }, tr("Nome do projeto"), name), el("label", { className: "field" }, tr("Descrição"), description),
      asZip ? el("p", { className: "soft" }, tr("Este browser não deixa um site criar pastas, por isso o projeto vem num .zip. No Chrome ou no Edge do computador é criado diretamente na tua pasta."))
        : web ? webFolder(tr("Criar em"), () => { error.textContent = ""; }) : folderField(tr("Criar em"), parent, update),
      el("label", { className: "check" }, gitkeep, el("span", {}, tr("Guardar pastas vazias no Git"), " ", el("span", { className: "soft" }, tr("(põe um .gitkeep em cada uma)")))),
      !web && el("label", { className: "check" }, git, tr("Iniciar repositório Git")), error, el("div", {}, submit), done), preview),
    el("a", { className: "stage", href: "#ferramentas" }, el("div", {}, el("h2", {}, tr("Ferramentas")), el("p", {}, tr("Cada uma tem o seu próprio site e cria um tipo de projeto já pronto a usar.")), el("span", { className: "button" }, tr("Abrir"))), el("div", { className: "screens" }, Scenes.scene("platformer"), Scenes.scene("sites"))));
}

// ---------- template creator ----------
function edit(template, id = null) {
  if (state.dirty && !confirm(tr("Tens alterações por guardar no Template Creator. Queres descartá-las?"))) return;
  state.draft = { name: template.name, description: template.description, tags: [...template.tags], tree: clone(template.tree) };
  state.draftId = id; state.dirty = !id;
  location.hash === "#creator" ? render() : location.hash = "creator";
}
const blank = () => ({ name: "", description: "", tags: [], tree: [
  { type: "dir", name: "src", note: "", children: [] }, { type: "file", name: "README.md", note: "", content: "# {{nome}}\n\n{{descricao}}\n" }] });
const strip = nodes => nodes.map(n => n.type === "dir" ? { type: n.type, name: n.name.trim(), note: n.note, children: strip(n.children) } : { type: n.type, name: n.name.trim(), note: n.note, content: n.content });

function creatorView() {
  state.draft ??= blank();
  const draft = state.draft, touch = () => { state.dirty = true; };
  const name = el("input", { type: "text", value: draft.name, maxLength: 80, placeholder: tr("Ex.: Jogo 2D"), oninput: e => { draft.name = e.target.value; tab.textContent = draft.name || tr("Sem nome"); touch(); } });
  const description = el("textarea", { value: draft.description, maxLength: 1000, placeholder: tr("Para que serve e quando usar"), oninput: e => { draft.description = e.target.value; touch(); } });
  const tags = el("input", { type: "text", value: draft.tags.join(", "), placeholder: tr("jogo, python"), oninput: e => { draft.tags = e.target.value.split(",").map(t => t.trim()).filter(Boolean); touch(); } });
  const error = el("p", { className: "error", role: "alert" }), tab = el("div", { className: "tab" }, draft.name || tr("Sem nome")), editor = el("div", { className: "editor" });
  let focusNode = null, foldNode = null;

  const add = (siblings, type, parent) => {
    const node = type === "dir" ? { type, name: "", note: "", children: [] } : { type, name: "", note: "", content: "" };
    siblings.push(node); if (parent) closed.delete(parent); focusNode = node; touch(); draw();
  };
  const branch = siblings => el("ul", {}, siblings.map(n => {
    const label = n.type === "dir" ? tr("pasta") : tr("ficheiro");
    const input = el("input", { type: "text", className: "name", value: n.name, placeholder: n.type === "dir" ? tr("nome da pasta") : tr("nome do ficheiro"), "aria-label": n.type === "dir" ? tr("Nome da pasta") : tr("Nome do ficheiro"), spellcheck: false,
      oninput: e => { n.name = e.target.value; touch(); }, onkeydown: e => { if (e.key === "Enter" && !e.isComposing) { e.preventDefault(); add(siblings, n.type); } } });
    // Numa pasta mostra ou esconde o que tem dentro; num ficheiro, o conteúdo.
    const open = n.type === "dir" ? n.children.length > 0 && !closed.has(n) : Boolean(n.open);
    const fold = el("button", { type: "button", className: "fold", disabled: n.type === "dir" && !n.children.length, "aria-expanded": String(open),
      "aria-label": open ? tr("Fechar {name}", { name: n.name || label }) : tr("Abrir {name}", { name: n.name || label }), onclick: () => {
        if (n.type === "file") n.open = !n.open; else closed.has(n) ? closed.delete(n) : closed.add(n);
        foldNode = n; draw();
      } }, chevron(n), el("span", { className: "ico " + n.type }));
    if (n === foldNode) queueMicrotask(() => fold.focus());
    if (n === focusNode) queueMicrotask(() => input.focus());
    return el("li", {}, el("div", { className: "item" }, fold, input,
      el("input", { type: "text", className: "note", value: n.note, maxLength: 500, placeholder: tr("descrição"), "aria-label": tr("Descrição"), oninput: e => { n.note = e.target.value; touch(); } }),
      el("div", { className: "acts" },
        n.type === "dir" ? [button(tr("+ pasta"), () => add(n.children, "dir", n), "plain"), button(tr("+ ficheiro"), () => add(n.children, "file", n), "plain")]
          : button(n.open ? tr("Fechar") : tr("Conteúdo"), () => { n.open = !n.open; draw(); }, "plain"),
        button(tr("Remover"), () => {
          if (n.type === "dir" && n.children.length && !confirm(tr("Remover “{name}” e tudo o que tem dentro?", { name: n.name }))) return;
          siblings.splice(siblings.indexOf(n), 1); touch(); draw();
        }, "plain danger"))),
      n.type === "file" && n.open && el("div", { className: "content" }, el("textarea", { value: n.content, "aria-label": tr("Conteúdo de {name}", { name: n.name }), spellcheck: false, oninput: e => { n.content = e.target.value; touch(); } })),
      n.type === "dir" && open && branch(n.children),
      n.type === "dir" && n.children.length > 0 && !open && el("p", { className: "shut soft small" }, inside(n)));
  }));
  const draw = () => {
    editor.replaceChildren(branch(draft.tree), el("div", { className: "row" }, button(tr("Adicionar pasta"), () => add(draft.tree, "dir")), button(tr("Adicionar ficheiro"), () => add(draft.tree, "file"))));
    focusNode = foldNode = null;
  };
  const save = async () => {
    error.textContent = "";
    try {
      const saved = await api("save", { id: state.draftId, template: { ...draft, tree: strip(draft.tree) } });
      state.dirty = false; state.draft = null; state.draftId = null;
      await loadTemplates();
      state.chosen = keyOf(saved); toast(tr("“{name}” guardado em myTemplates", { name: saved.name })); location.hash = "meus";
    } catch (e) { error.textContent = e.message; }
  };
  draw();
  view.replaceChildren(el("div", { className: "intro" }, el("h1", {}, state.draftId ? tr("Editar template") : tr("Criar um template")),
    el("p", { className: "soft" }, tr("Monta as pastas uma vez e reutiliza-as em todos os projetos. Enter num nome cria outro ao lado. Carrega no ícone de uma pasta para a fechar ou abrir."))),
  el("div", { className: "creator" }, el("form", { className: "sheet", onsubmit: e => { e.preventDefault(); save(); } },
    el("label", { className: "field" }, tr("Nome"), name), el("label", { className: "field" }, tr("Descrição"), description), el("label", { className: "field" }, tr("Etiquetas, separadas por vírgulas"), tags), error,
    el("div", { className: "row" }, el("button", { className: "main" }, tr("Guardar template")), button(tr("Começar de novo"), () => {
      if (state.dirty && !confirm(tr("Descartar o que tens aqui?"))) return;
      state.draft = null; state.draftId = null; state.dirty = false; render();
    })),
    el("div", { className: "vars" }, el("h3", {}, tr("Preenchido ao criar o projeto")), el("p", { className: "soft small" }, tr("Usa em nomes e no conteúdo dos ficheiros.")),
      el("dl", {}, [["{{nome}}", tr("Nome do projeto")], ["{{slug}}", tr("Nome sem espaços nem acentos")], ["{{descricao}}", tr("Descrição do projeto")], ["{{data}}", tr("Data de hoje")], ["{{ano}}", tr("Ano atual")]].flatMap(([k, v]) => [el("dt", { translate: false }, k), el("dd", {}, v)])))),
  el("section", { className: "open " + (state.draftId ? tint({ id: state.draftId }) : ""), "aria-label": tr("Estrutura do template") }, tab, el("div", { className: "body" }, editor))));
}

// ---------- myTemplates ----------
function download(blob, filename) {
  const url = URL.createObjectURL(blob);
  el("a", { href: url, download: filename }).click();
  setTimeout(() => URL.revokeObjectURL(url), 10000);
}
function exportTemplate(t) {
  const data = { name: t.name, description: t.description, tags: t.tags, tree: t.tree };
  download(new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }), t.id + ".json");
}
function mineView() {
  const reload = async text => { await loadTemplates(); mineView(); toast(text); };
  const copy = t => attempt(async () => { const s = await api("save", { template: { ...t, name: t.source === "mine" ? tr("{name} (cópia)", { name: t.name.slice(0, 70) }) : t.name } }); await reload(tr("“{name}” está em myTemplates", { name: s.name })); });
  const file = el("input", { type: "file", accept: ".json,application/json", hidden: true, onchange: attempt(async () => {
    let data;
    try { data = JSON.parse(await file.files[0].text()); } catch { throw new Error(tr("Esse ficheiro não é um template.")); }
    const saved = await api("save", { template: data });
    await reload(tr("“{name}” importado", { name: saved.name }));
  }) });
  const item = t => el("li", { className: tint(t) }, el("div", { className: "card" }, el("h2", {}, t.name), el("p", {}, t.description), glimpse(t.tree), el("p", { className: "small soft" }, count(t.tree)),
    t.tags.length > 0 && el("div", { className: "tags" }, t.tags.map(x => el("span", {}, x)))),
  el("div", { className: "row" }, button(tr("Usar"), () => { state.chosen = keyOf(t); location.hash = "novo"; }, "main"),
    t.source === "mine" ? [button(tr("Editar"), () => edit(t, t.id)), button(tr("Duplicar"), copy(t), "plain"), button(tr("Exportar"), () => exportTemplate(t), "plain"),
      button(tr("Apagar"), attempt(async () => {
        if (!confirm(tr("Apagar “{name}”? Os projetos já criados não mudam.", { name: t.name }))) return;
        await api("delete", { id: t.id });
        if (state.draftId === t.id) { state.draftId = null; state.dirty = true; }
        await reload(tr("“{name}” apagado", { name: t.name }));
      }), "plain danger")] : button(tr("Copiar para myTemplates"), copy(t))));
  const mine = state.templates.filter(t => t.source === "mine"), general = state.templates.filter(t => t.source === "general");
  view.replaceChildren(...[el("div", { className: "head" }, el("h1", {}, "myTemplates"), el("div", { className: "row" }, button(tr("Importar"), () => file.click()), file, button(tr("Criar template"), () => edit(blank())))),
    web && el("p", { className: "intro soft" }, tr("Ficam guardados neste browser. Exporta os que quiseres ter noutro computador ou partilhar.")),
    mine.length ? el("ul", { className: "list folders-grid" }, mine.map(item)) : el("p", { className: "intro soft" }, tr("Ainda não tens templates. Cria um, ou copia um dos gerais aqui em baixo.")),
    el("div", { className: "head" }, el("h1", {}, tr("Gerais"))), el("ul", { className: "list folders-grid" }, general.map(item))].filter(Boolean));
}

// ---------- detetar ----------
function scanView() {
  state.scanPath ||= remember.get("parent");
  const path = el("input", { type: "text", value: state.scanPath, autocomplete: "off", spellcheck: false, oninput: e => { state.scanPath = e.target.value; } });
  const error = el("p", { className: "error", role: "alert" }), results = el("div");
  const draw = () => {
    if (!state.groups) return results.replaceChildren(el("section", { className: "sample", "aria-label": tr("Um exemplo") }, el("p", { className: "soft" }, tr("Por exemplo, destes três projetos sai este template:")),
      el("div", {}, el("div", { className: "stack" }, [["jogo-da-cobra", 1], ["labirinto", 3], ["naves", 4]].map(([name, color]) => el("div", { className: "mini tint" + color, translate: false }, name))),
        openFolder(tr("O que têm em comum"), [{ type: "dir", name: "assets", note: "", children: [] }, { type: "dir", name: "src", note: "", children: [] }, { type: "file", name: "README.md", note: "", content: "" }]))));
    const similar = state.groups.filter(g => g.projects.length > 1), alone = state.groups.filter(g => g.projects.length === 1);
    results.replaceChildren(...[
      !state.groups.length && el("p", {}, tr("Não encontrei projetos nessa pasta. Escolhe a pasta que contém os teus projetos.")),
      state.groups.length > 0 && !similar.length && !state.single && el("p", { className: "intro" }, tr("Nenhum destes projetos tem uma estrutura parecida com a de outro.")),
      ...similar.map(g => el("section", { className: "group" }, el("div", {}, el("h2", {}, tr("{n} projeto parecido|{n} projetos parecidos", { n: g.projects.length })), el("p", { className: "soft" }, tr("{p}% de semelhança média", { p: g.similarity })),
        el("ul", { className: "names" }, g.projects.map(p => el("li", { translate: false }, p))), button(tr("Fazer template deste grupo"), () => edit(g.template), "main")), openFolder(tr("O que têm em comum"), g.template.tree))),
      alone.length > 0 && el("ul", { className: "list" }, alone.map(g => el("li", {}, el("div", {}, el("h2", { translate: false }, g.projects[0]), el("p", { className: "small soft" }, count(g.template.tree))), button(tr("Fazer template deste projeto"), () => edit(g.template)))))
    ].filter(Boolean));
  };
  const run = async single => {
    error.textContent = "";
    if (web && !Local.folderName) { error.textContent = tr("Escolhe primeiro uma pasta."); return; }
    try { state.groups = (await api("scan", { path: path.value, single })).groups; state.single = single; } catch (e) { state.groups = null; error.textContent = e.message; }
    draw();
  };
  view.replaceChildren(el("div", { className: "intro" }, el("h1", {}, tr("Detetar projetos parecidos")), el("p", { className: "soft" }, tr("Indica a pasta onde guardas os projetos. A app junta os que têm a mesma organização e propõe um template. Só lê nomes de pastas e ficheiros, nunca o conteúdo.") + (web ? " " + tr("Os nomes não saem do teu computador.") : ""))),
    el("form", { className: "scan sheet", onsubmit: e => { e.preventDefault(); run(false); } }, web ? (Local.canPick ? webFolder(tr("Pasta"), () => run(false)) : filesFolder(() => run(false))) : folderField(tr("Pasta"), path, p => { state.scanPath = p; }), error,
      el("div", { className: "row" }, el("button", { className: "main" }, tr("Comparar projetos")), button(tr("Usar esta pasta como modelo"), () => run(true)))), results);
  draw();
  // Se a pasta já está autorizada, compara logo, sem pedir nada.
  if (web && !state.groups) Local.allowed().then(yes => { if (yes && results.isConnected) run(false); }, () => {});
}

// ---------- ferramentas ----------
let stopTool = null; // deixa de ouvir a interface anterior
async function toolLinks() {
  const mine = view.dataset.turn = String(Math.random()), repo = where => "https://github.com/goncalo-floro/" + where, link = (text, href, className = "") => el("a", { href, className, target: "_blank", rel: "noopener" }, text);
  state.approved ??= (await api("tools_approved")).tools;
  if (view.dataset.turn !== mine || location.hash !== "#ferramentas") return;
  view.replaceChildren(el("div", { className: "intro" }, el("h1", {}, tr("Ferramentas")), el("p", { className: "soft" }, tr("Cada uma tem o seu próprio site e cria um tipo de projeto já pronto a usar."))),
    state.approved.length ? el("ul", { className: "list drawers" }, state.approved.map(t => Scenes.tilt(el("li", {}, Scenes.scene(t.id), el("div", {}, el("h2", {}, t.name), el("p", { className: "soft" }, t.description)), el("div", { className: "row" }, link(t.live ? tr("Abrir") : tr("Ver no GitHub"), t.page, "button"))))))
      : el("p", { className: "intro soft" }, tr("Ainda não há ferramentas na lista.")),
    el("p", { className: "soft" }, tr("Queres fazer uma ferramenta?"), " ", link(tr("Começa pelo modelo"), repo("easytp-tool-template")), " ", tr("e depois"), " ", link(tr("pede para entrar na lista"), repo("easy-templates-tools/issues/new?template=ferramenta.yml")), "."));
}
async function toolsView() {
  if (web) return toolLinks();
  const mine = view.dataset.turn = String(Math.random());
  const { tools, warnings } = await api("tools");
  if (view.dataset.turn !== mine || location.hash !== "#ferramentas") return;
  if (warnings.length) toast(tr("Não consegui abrir: {what}", { what: warnings.join("; ") }));
  const error = el("p", { className: "error", role: "alert" }), others = el("div");
  const what = el("input", { type: "text", placeholder: "goncalo-floro/easytp-platformer", autocomplete: "off", spellcheck: false });
  const link = (text, where) => el("a", { href: "https://github.com/goncalo-floro/" + where, target: "_blank", rel: "noopener" }, text);
  const again = async text => { await toolsView(); toast(text); };
  const install = async (id, trust) => {
    error.textContent = "";
    try {
      const r = await api("tool_install", { what: id, trust });
      if (!r.ask) return await again(tr("“{name}” instalada", { name: r.name }));
      if (confirm(tr("“{repo}” não está na lista de ferramentas aprovadas. Os projetos que ela cria têm código de quem a fez. Confias nessa pessoa?", { repo: r.ask }))) await install(id, true);
    } catch (e) { error.textContent = e.message; }
  };
  const row = (t, ...buttons) => Scenes.tilt(el("li", { id: "tool-" + t.id }, Scenes.scene(t.id), el("div", {}, el("h2", {}, t.name), el("p", { className: "soft" }, t.description), t.version && el("p", { className: "small soft", translate: false }, `${t.version}, ${t.source}`)), el("div", { className: "row" }, buttons)));
  const drawOthers = () => {
    const left = (state.approved || []).filter(t => !tools.some(x => x.id === t.id));
    others.replaceChildren(...left.length ? [el("div", { className: "head" }, el("h1", {}, tr("Para instalar"))), el("ul", { className: "list drawers" }, left.map(t => row(t, button(tr("Instalar"), () => install(t.id)))))] : []);
  };
  view.replaceChildren(el("div", { className: "intro" }, el("h1", {}, tr("Ferramentas")), el("p", { className: "soft" }, tr("Cada ferramenta tem a sua interface e cria um tipo de projeto já pronto a usar."))),
    tools.length ? el("ul", { className: "list drawers" }, tools.map(t => row(t, button(tr("Abrir"), () => openTool(t), "main"), button(tr("Remover"), attempt(async () => {
      if (!confirm(tr("Remover “{name}”? Os projetos já criados não mudam.", { name: t.name }))) return;
      await api("tool_remove", { id: t.id });
      await again(tr("“{name}” removida", { name: t.name }));
    }), "plain danger")))) : el("p", { className: "intro soft" }, tr("Ainda não tens ferramentas instaladas.")),
    others, el("form", { className: "scan sheet", onsubmit: e => { e.preventDefault(); install(what.value); } }, el("label", { className: "field" }, tr("Instalar do GitHub"), what), error, el("div", { className: "row" }, el("button", {}, tr("Instalar")))),
    el("p", { className: "soft" }, tr("Queres fazer uma ferramenta?"), " ", link(tr("Começa pelo modelo"), "easytp-tool-template"), " ", tr("e depois"), " ", link(tr("pede para entrar na lista"), "easy-templates-tools/issues/new?template=ferramenta.yml"), "."));
  drawOthers();
  // Se houver uma versão nova de alguma, a linha dela ganha o botão de atualizar.
  if (tools.length) api("tool_updates").then(r => {
    for (const t of r.tools) {
      const update = button(tr("Atualizar para a {v}", { v: t.latest }), async () => {
        error.textContent = ""; update.disabled = true; update.textContent = tr("A atualizar…");
        try { await api("tool_update", { id: t.id }); await again(tr("“{name}” atualizada", { name: t.name })); }
        catch (e) { error.textContent = e.message; update.disabled = false; update.textContent = tr("Atualizar para a {v}", { v: t.latest }); }
      });
      view.querySelector(`#tool-${t.id} .row`)?.prepend(update);
    }
  }, () => {});
  if (!state.approved) api("tools_approved").then(r => { state.approved = r.tools; drawOthers(); }, () => {}); // sem internet, ou sem lista: não aparece
}

function openTool(tool) {
  stopTool?.();
  scrollTo(0, 0);
  const error = el("p", { className: "error", role: "alert" }), done = el("div");
  const name = el("input", { type: "text", placeholder: tr("O meu projeto"), maxLength: 120, autocomplete: "off", required: true });
  const parent = el("input", { type: "text", value: remember.get("parent"), placeholder: tr("Pasta onde guardas os projetos"), autocomplete: "off", spellcheck: false });
  const git = el("input", { type: "checkbox" }), submit = el("button", { className: "main" }, tr("Criar projeto"));
  const back = button(tr("Voltar às ferramentas"), () => { stopTool?.(); toolsView(); }, "plain");
  const head = el("div", { className: "head" }, el("h1", {}, tool.name), back);
  let request = { options: {} };

  const base = el("select", {}, Object.entries(tool.bases).map(([id, label]) => new Option(label, id)));
  const fields = tool.ui ? [] : tool.options.map(o => {
    const input = o.type === "choice" ? el("select", {}, Object.entries(o.choices).map(([id, label]) => new Option(label, id)))
      : el("input", o.type === "bool" ? { type: "checkbox", checked: o.default } : o.type === "number" ? { type: "number", step: "any", ...("min" in o && { min: o.min }), ...("max" in o && { max: o.max }) } : { type: "text", maxLength: 1000 });
    if (o.type !== "bool") input.value = o.default;
    const read = () => { request.options[o.id] = o.type === "bool" ? input.checked : o.type === "number" ? input.valueAsNumber : input.value; };
    read();
    input.addEventListener("input", read);
    return el("label", { className: o.type === "bool" ? "check" : "field" }, ...(o.type === "bool" ? [input, el("span", {}, o.name)] : [o.name, input]));
  });
  const form = el("form", { className: "scan", hidden: tool.ui, onsubmit: async event => {
    event.preventDefault();
    error.textContent = ""; done.replaceChildren(); submit.disabled = true;
    try {
      const r = await api("tool_create", { ...request, ...(!tool.ui && { base: base.value }), id: tool.id, name: name.value, parent: parent.value, git: git.checked });
      remember.set("parent", parent.value.trim());
      done.replaceChildren(el("div", { className: "done", role: "status" }, el("strong", {}, tr("Projeto criado")), el("span", {}, r.path), r.warning && el("span", {}, r.warning),
        el("div", {}, button(tr("Abrir pasta"), attempt(() => api("open", { path: r.path }))))));
      done.scrollIntoView({ block: "nearest" });
    } catch (e) { error.textContent = e.message; }
    submit.disabled = false;
  } }, !tool.ui && Object.keys(tool.bases).length > 1 && el("label", { className: "field" }, tr("Base"), base), fields,
  el("label", { className: "field" }, tr("Nome do projeto"), name), folderField(tr("Criar em"), parent, () => {}),
  el("label", { className: "check" }, git, tr("Iniciar repositório Git")), error,
  el("div", { className: "row" }, submit, tool.ui && button(tr("Voltar atrás"), () => { form.hidden = true; frame.hidden = false; }, "plain")), done);

  // Isolada: sem allow-same-origin, a interface não vê esta página nem consegue fazer pedidos à app.
  const frame = tool.ui && el("iframe", { className: "tool", title: tool.name, sandbox: "allow-scripts allow-forms allow-pointer-lock", allow: "fullscreen", src: `/tools/${tool.id}/ui/index.html` });
  if (frame) {
    const listen = event => {
      const m = event.data;
      if (event.source !== frame.contentWindow || m?.easytp !== 1) return;
      if (m.type === "ready") return void api("tool_draft", { id: tool.id }).then(r => r.draft, () => "").then(draft => frame.contentWindow?.postMessage({ easytp: 1, type: "init", tool, lang: I18N.lang, draft }, "*"));
      const reply = message => frame.contentWindow?.postMessage({ easytp: 1, type: "reply", id: m.id, ...message }, "*");
      if (m.type === "pick") return void (async () => {
        const accept = (Array.isArray(m.accept) ? m.accept : []).filter(x => /^\.[a-z0-9]{1,8}$/.test(x)), paths = accept.length ? await pickFiles(accept, Boolean(m.multiple)) : [];
        reply({ files: paths.length ? (await api("tool_allow", { id: tool.id, paths })).files : [] });
      })().catch(e => reply({ files: [], error: e.message }));
      if (m.type === "near") return void api("tool_near", { id: tool.id, file: m.file, paths: m.paths }).then(r => reply(r), e => reply({ files: {}, error: e.message }));
      if (m.type === "save") return void api("tool_save", { id: tool.id, draft: m.draft }).catch(e => toast(tr("Não consegui guardar o rascunho: {what}", { what: e.message })));
      if (m.type !== "create") return;
      request = { base: m.base, options: m.options, files: m.files };
      if (typeof m.name === "string" && m.name) name.value = m.name.slice(0, 120);
      error.textContent = ""; done.replaceChildren();
      frame.hidden = true; form.hidden = false;
      name.focus();
    };
    addEventListener("message", listen);
    stopTool = () => { removeEventListener("message", listen); stopTool = null; };
  }
  view.replaceChildren(...[head, frame, form].filter(Boolean));
}

// ---------- contador de visitas (só no site) ----------
// Conta uma visita por sessão do browser. Se o serviço falhar, o contador não aparece.
async function countVisit() {
  const session = { get() { try { return sessionStorage.getItem("counted"); } catch { return null; } }, set() { try { sessionStorage.setItem("counted", "1"); } catch { /* conta outra vez */ } } };
  try {
    const response = await fetch(`https://abacus.jasoncameron.dev/${session.get() ? "get" : "hit"}/goncalo-floro.github.io/easy_templates`, { credentials: "omit", referrerPolicy: "no-referrer" });
    const { value } = await response.json();
    if (!response.ok || !Number.isInteger(value)) return;
    session.set();
    $("#visits").textContent = tr("{v} visita|{v} visitas", { n: value, v: value.toLocaleString(document.documentElement.lang) });
    $("#visits").hidden = false;
  } catch { /* sem contador */ }
}
if (web && location.hostname.endsWith(".github.io")) countVisit();

// ---------- atualizações (só na versão instalada) ----------
/** Uma janela com tudo: a app, as ferramentas que tens e as que podes instalar. Cada parte aparece mesmo que outra falhe. */
async function checkUpdate() {
  const error = el("p", { className: "error", role: "alert" }), close = button(tr("Fechar"), () => picker.close()), body = el("div", {}, el("p", { className: "soft", role: "status" }, tr("A procurar…")));
  picker.replaceChildren(el("h2", {}, tr("Atualizações")), body, error, el("div", { className: "row" }, close));
  picker.showModal();
  let closed = false;
  picker.addEventListener("close", () => { closed = true; }, { once: true });
  const [app, updates, approved, mine] = await Promise.allSettled([api("update_check"), api("tool_updates"), api("tools_approved"), api("tools")]);
  if (approved.value) state.approved = approved.value.tools;
  if (closed) return;
  const refresh = () => { if (location.hash === "#ferramentas" && !stopTool) toolsView(); };
  const line = (name, detail, text, done, work) => {
    const b = text && button(text, async () => {
      const all = [...picker.querySelectorAll("button")];
      error.textContent = ""; b.textContent = tr("A atualizar…");
      for (const x of all) x.disabled = true;
      try {
        const result = await work();
        if (result !== false) b.replaceWith(el("span", { className: "soft", role: "status" }, result?.text || done));
        if (result?.closes) return;
      } catch (e) { error.textContent = e.message; }
      b.textContent = text;
      for (const x of all) x.disabled = false;
    }, "main");
    return el("li", {}, el("div", {}, el("strong", {}, name), el("div", { className: "soft" }, detail)), b || "");
  };
  const list = (title, rows) => rows.length ? [el("h3", {}, title), el("ul", { className: "news" }, rows)] : [];
  const step = t => `${t.version} → ${t.latest}`, r = app.value, have = mine.value?.tools ?? [], fresh = updates.value?.tools ?? [];
  const top = !r ? el("li", { className: "error" }, app.reason.message) : !r.newer ? line("Easy Templates", tr("Já tens a versão mais recente ({v}).", { v: r.version }))
    : line("Easy Templates", [step(r), " ", el("a", { href: r.page, target: "_blank", rel: "noopener" }, tr("Ver o que mudou"))], tr("Atualizar"), "", async () => {
      if (state.dirty && !confirm(tr("Tens alterações por guardar no Template Creator. Queres descartá-las?"))) return false;
      const { closes } = await api("update_install");
      state.dirty = false;
      return { closes, text: closes ? tr("A reiniciar…") : tr("Atualizado. Fecha a app e volta a abri-la.") };
    });
  body.replaceChildren(el("ul", { className: "news" }, top),
    ...list(tr("As tuas ferramentas"), have.map(t => { const n = fresh.find(x => x.id === t.id); return n ? line(t.name, step(n), tr("Atualizar"), tr("Atualizada"), async () => { await api("tool_update", { id: t.id }); refresh(); }) : line(t.name, updates.value ? tr("Em dia ({v})", { v: t.version }) : t.version); })),
    ...list(tr("Para instalar"), (state.approved || []).filter(t => mine.value && !have.some(x => x.id === t.id)).map(t => line(t.name, t.description, tr("Instalar"), tr("Instalada"), async () => { await api("tool_install", { what: t.id }); refresh(); }))));
}
if (!web) { $("#update").hidden = false; $("#update").replaceChildren(button(tr("Procurar atualizações"), attempt(checkUpdate), "plain")); }

// ---------- navegação ----------
const views = { novo: newView, creator: creatorView, meus: mineView, ferramentas: toolsView, detetar: scanView };
const markPage = page => { for (const a of document.querySelectorAll("nav a")) a.hash === "#" + page ? (a.setAttribute("aria-current", "page"), a.parentElement.scrollLeft = a.offsetLeft - a.parentElement.offsetLeft - 40) : a.removeAttribute("aria-current"); };
async function render() {
  const wanted = /^#ferramenta-([a-z0-9-]+)$/.exec(location.hash)?.[1];
  if (wanted && !web) {
    history.replaceState(null, "", "#ferramentas");
    const tool = (await api("tools")).tools.find(t => t.id === wanted);
    if (tool) { markPage("ferramentas"); document.body.dataset.page = "ferramentas"; return openTool(tool); }
  }
  const page = location.hash.slice(1) in views ? location.hash.slice(1) : "novo";
  markPage(page);
  document.body.dataset.page = page;
  stopTool?.();
  delete view.dataset.turn;
  attempt(async () => views[page]())();
}
addEventListener("hashchange", () => Scenes.swap(() => { render(); scrollTo(0, 0); view.focus({ preventScroll: true }); }));
addEventListener("beforeunload", event => { if (state.dirty) event.preventDefault(); });
(web ? Local.restore() : Promise.resolve()).then(loadTemplates).then(render, error => { view.replaceChildren(el("p", { className: "error" }, error.message)); });
