"use strict";
// Ferramentas no site: o mesmo que easy_templates/tools.py, mas no browser.
// O código de cada uma vem do GitHub, preso a um commit. Os ficheiros da pessoa não saem do computador.
const SiteTools = (() => {
  const fail = (message, vars) => { throw new Error(tr(message, vars)); };
  const APPROVED = "https://raw.githubusercontent.com/goncalo-floro/easy-templates-tools/HEAD/tools.json";
  const ID = /^[a-z][a-z0-9]*(-[a-z0-9]+)*$/, REPO = /^[A-Za-z0-9][A-Za-z0-9-]*\/[A-Za-z0-9._-]+$/, COMMIT = /^[0-9a-f]{40}$/;
  const RESERVED = new Set(["in", "desc", "base", "git", "open", "help", "nome", "slug", "descricao", "data", "ano"]);
  const ESCAPED = /\.(json|toml|godot|tscn|tres|gd|cs|js|py)$/i, MAX_FILES = 5000, MAX_BYTES = 200 * 1024 * 1024;
  const where = tool => `https://cdn.jsdelivr.net/gh/${tool.repo}@${tool.ref}/`;
  const address = path => path.split("/").map(encodeURIComponent).join("/");

  async function ask(url) {
    let response;
    try { response = await fetch(url, { credentials: "omit", referrerPolicy: "no-referrer" }); } catch (e) { fail("Não consegui descarregar: {what}", { what: e.message }); }
    if (response.status === 404) throw Object.assign(new Error(tr("Não encontrei isso no GitHub. O repositório existe e é público?")), { missing: true });
    if (response.status === 403 || response.status === 429) fail("O GitHub só responde a alguns pedidos por hora. Tenta daqui a um bocado.");
    if (!response.ok) fail("Não consegui descarregar: {what}", { what: response.status });
    return response;
  }

  // ---------- tool.json ----------
  const bad = what => fail("O tool.json não está certo: {what}", { what });
  const isObject = v => v !== null && typeof v === "object" && !Array.isArray(v);
  function text(value, spot, limit = 200, needed = true) {
    if (isObject(value)) value = value[I18N.lang] || value.en || Object.values(value)[0];
    if (value == null && !needed) return "";
    if (typeof value !== "string" || (needed && !value.trim()) || value.length > limit) bad(spot);
    return value.trim();
  }
  function checkValue(option, value) {
    const good = { bool: typeof value === "boolean", text: typeof value === "string" && value.length <= 1000, number: Number.isFinite(value) && value >= (option.min ?? value) && value <= (option.max ?? value),
      choice: typeof value === "string" && Object.hasOwn(option.choices ?? {}, value) }[option.type];
    if (!good) fail("“{value}” não serve para {name}.", { value, name: option.name });
    return value;
  }
  function readOption(key, data) {
    const spot = `options.${key}`;
    if (!ID.test(key) || RESERVED.has(key) || key.startsWith("no-") || !isObject(data)) bad(spot);
    const type = data.type ?? "bool", option = { id: key, type, name: text(data.name, `${spot}.name`) };
    if (!["bool", "text", "number", "choice"].includes(type)) bad(`${spot}.type`);
    if (type === "choice") {
      if (!isObject(data.choices) || !Object.keys(data.choices).length || !Object.keys(data.choices).every(k => ID.test(k))) bad(`${spot}.choices`);
      option.choices = Object.fromEntries(Object.entries(data.choices).map(([k, v]) => [k, text(v, `${spot}.choices.${k}`)]));
    }
    if (type === "number") for (const limit of ["min", "max"]) if (limit in data) { if (!Number.isFinite(data[limit])) bad(`${spot}.${limit}`); option[limit] = data[limit]; }
    option.default = data.default ?? { bool: false, text: "", number: option.min ?? 0, choice: Object.keys(option.choices ?? {})[0] }[type];
    try { checkValue(option, option.default); } catch { bad(`${spot}.default`); }
    return option;
  }
  /** Confirma uma ferramenta: { repo, ref, data, files }. */
  function read({ repo, ref, data, files }) {
    if (!isObject(data)) bad("JSON");
    if (data.easytp !== 1) fail("Esta ferramenta precisa de outra versão do Easy Templates.");
    if (typeof data.id !== "string" || !ID.test(data.id) || data.id.length > 40) bad("id");
    if (!isObject(data.bases) || !Object.keys(data.bases).length) bad("bases");
    for (const key of Object.keys(data.bases)) if (!ID.test(key) || !files.some(f => f.startsWith(`bases/${key}/`))) bad(`bases.${key}`);
    if (!isObject(data.options ?? {})) bad("options");
    return { id: data.id, name: text(data.name, "name", 60), version: text(data.version, "version", 20), description: text(data.description, "description", 300, false),
      bases: Object.fromEntries(Object.entries(data.bases).map(([k, v]) => [k, text(v, `bases.${k}`)])), options: Object.entries(data.options ?? {}).map(([k, v]) => readOption(k, v)),
      ui: files.includes("ui/index.html"), source: repo, page: `tool.html#${repo}@${ref}` };
  }

  // ---------- as que estão instaladas neste browser ----------
  const KEY = "easy-templates.tools";
  const installed = () => { try { return JSON.parse(localStorage.getItem(KEY)) || {}; } catch { return {}; } };
  function keep(all) {
    try { localStorage.setItem(KEY, JSON.stringify(all)); } catch { fail("O browser não deixou guardar. Pode estar sem espaço ou em modo privado."); }
  }
  const get = id => { const all = installed(); return Object.hasOwn(all, id) ? all[id] : fail("Essa ferramenta não está instalada."); };
  function tools() {
    const found = [], warnings = [];
    for (const [id, tool] of Object.entries(installed()).sort(([a], [b]) => a < b ? -1 : 1)) try { found.push(read(tool)); } catch (e) { warnings.push(`${id}: ${e.message}`); }
    return { tools: found, warnings };
  }
  async function approved() {
    let data;
    try { data = await (await ask(APPROVED)).json(); } catch (e) { if (e.missing) return { tools: [] }; throw e; }
    return { tools: Object.entries(data).filter(([id, t]) => ID.test(id) && REPO.test(t?.repo) && COMMIT.test(t.ref)).map(([id, t]) => ({ id, repo: t.repo, ref: t.ref, name: text(t.name ?? id, id), description: text(t.description, id, 300, false) })) };
  }
  async function install({ what, trust }) {
    what = String(what ?? "").trim().replace(/^https?:\/\/(www\.)?github\.com\//, "").replace(/\/+$/, "").replace(/\.git$/, "");
    let repo = what, ref, wanted;
    if (ID.test(what)) {
      wanted = (await approved()).tools.find(t => t.id === what) ?? fail("Não há nenhuma ferramenta aprovada chamada “{name}”.", { name: what });
      ({ repo, ref } = wanted);
      const old = installed()[what];
      if (old?.repo === repo && old.ref === ref) return read(old);
    } else if (!REPO.test(what)) fail("Escreve o nome de uma ferramenta, ou utilizador/repositório.");
    else if (trust !== true) return { ask: what };
    const api = `https://api.github.com/repos/${repo}/`;
    ref ??= (await (await ask(`${api}commits/HEAD`)).json()).sha;
    if (!COMMIT.test(ref)) fail("O ficheiro descarregado está estragado.");
    const { tree, truncated } = await (await ask(`${api}git/trees/${ref}?recursive=1`)).json();
    const items = tree.filter(i => i.type === "blob" && i.mode !== "120000"); // sem ligações
    if (truncated || items.length > MAX_FILES || items.reduce((sum, i) => sum + i.size, 0) > MAX_BYTES) fail("A ferramenta é demasiado grande.");
    const files = items.map(i => i.path);
    if (!files.includes("tool.json")) fail("Isto não é uma ferramenta: falta o tool.json.");
    const tool = { repo, ref, files: files.filter(f => /^(ui\/index\.html$|bases\/|common\/|extras\/)/.test(f)) };
    try { tool.data = JSON.parse((await (await ask(`${where(tool)}tool.json`)).text()).replace(/^\ufeff/, "")); } catch (e) { if (e instanceof SyntaxError) bad("JSON"); throw e; }
    const ready = read(tool);
    if (wanted && wanted.id !== ready.id) bad("id");
    keep({ ...installed(), [ready.id]: tool });
    return ready;
  }
  function remove({ id }) { get(id); const all = installed(); delete all[id]; keep(all); return {}; }

  // ---------- rascunhos e ficheiros da pessoa ----------
  // De cada ficheiro guarda-se a ligação a ele (Chrome e Edge no computador). Nos outros browsers não dá, e guarda-se uma cópia, só neste browser.
  const store = (name, mode, use) => Local.database(mode, use, name);
  const known = id => store("files", "readonly", s => s.get(id)).then(r => r ?? {}, () => ({}));
  const draft = ({ id }) => store("drafts", "readonly", s => s.get(id)).then(r => ({ draft: r ?? "" }), () => ({ draft: "" }));
  const saveDraft = ({ id, draft: value }) => store("drafts", "readwrite", s => s.put(String(value).slice(0, 50_000_000), id)).then(() => ({}));
  const same = async (a, b) => a.handle && b.handle ? a.handle.isSameEntry(b.handle) : Boolean(a.file && b.bytes) && a.file.name === b.name && a.file.size === b.bytes.byteLength && a.file.lastModified === b.time;
  const copy = async file => ({ name: file.name, type: file.type, time: file.lastModified, bytes: await file.arrayBuffer() }); // o Safari nem sempre deixa guardar um File
  /** items: [{ handle } ou { file }]. A ferramenta recebe um código e o conteúdo. */
  async function allow(id, items) {
    const all = await known(id), out = [];
    for (const item of items) {
      let code = null;
      for (const [k, other] of Object.entries(all)) if (await same(item, other)) code = k;
      code ??= [...crypto.getRandomValues(new Uint8Array(12))].map(b => b.toString(16).padStart(2, "0")).join("");
      const blob = item.file ?? await item.handle.getFile();
      all[code] = item.handle ? { handle: item.handle } : await copy(blob);
      out.push({ file: code, name: blob.name, blob });
    }
    try { await store("files", "readwrite", s => s.put(all, id)); }
    catch { // o browser não guarda ligações: fica a cópia
      for (const item of out) all[item.file] = await copy(item.blob);
      await store("files", "readwrite", s => s.put(all, id)).catch(() => fail("O browser não deixou guardar. Pode estar sem espaço ou em modo privado."));
    }
    if (Object.values(all).some(f => f.bytes)) navigator.storage?.persist?.().catch(() => {}); // para o browser não apagar as cópias
    return out;
  }
  async function open(entry) {
    if (!entry) return null;
    if (entry.bytes) return new File([entry.bytes], entry.name, { type: entry.type, lastModified: entry.time });
    try { return await entry.handle.queryPermission({ mode: "read" }) === "granted" ? await entry.handle.getFile() : null; } catch { return null; }
  }
  /** { código: ficheiro } dos que ainda se conseguem abrir. */
  async function files(id, codes) {
    const all = await known(id), out = {};
    for (const code of codes) if (Object.hasOwn(all, code)) { const file = await open(all[code]); if (file) out[code] = file; }
    return out;
  }
  const mentioned = async (id, content) => Object.keys(await known(id)).filter(code => content.includes(code));
  /** As ligações para as quais o browser quer que a pessoa volte a autorizar. */
  async function locked(id, codes) {
    const all = await known(id), out = [];
    for (const code of codes) { const h = all[code]?.handle; if (h && await h.queryPermission({ mode: "read" }) === "prompt") out.push(h); }
    return out;
  }

  // ---------- criar um projeto ----------
  async function plan(tool, info, { name, base, options = {}, files: mine = {} }) {
    base ??= Object.keys(info.bases)[0];
    if (!Object.hasOwn(info.bases, base)) fail("Esta ferramenta não tem a base “{name}”.", { name: base });
    if (!isObject(options) || !isObject(mine) || Object.keys(options).some(k => !info.options.some(o => o.id === k))) fail("Pedido inválido.");
    const chosen = Object.fromEntries(info.options.map(o => [o.id, checkValue(o, options[o.id] ?? o.default)]));
    const values = { ...projectValues(name, ""), ...Object.fromEntries(Object.entries(chosen).map(([k, v]) => [k, String(v)])) };
    const render = (value, path = "") => value.replace(/\{\{\s*([a-z][a-z0-9-]*)\s*\}\}/g, (all, key) => !Object.hasOwn(values, key) ? all : ESCAPED.test(path) ? JSON.stringify(values[key]).slice(1, -1) : values[key]);
    const roots = [`bases/${base}/`, "common/", ...info.options.flatMap(o => o.type === "choice" ? [`extras/${o.id}/${chosen[o.id]}/`] : chosen[o.id] === true ? [`extras/${o.id}/`] : [])];
    const out = new Map(), seen = new Map();
    let size = 0;
    const put = (path, data, replace) => {
      const pieces = path.split("/").map(Local.checkName), key = path.toLowerCase();
      if (pieces.some(p => p.toLowerCase() === ".git")) fail("{what}: conteúdo inválido.", { what: path });
      if (seen.has(key) && !replace) fail("Há dois ficheiros para o mesmo sítio: {what}", { what: path });
      path = seen.get(key) ?? path;
      size += data.length;
      if (size > MAX_BYTES || out.size >= MAX_FILES) fail("O projeto é demasiado grande.");
      out.set(path, data); seen.set(key, path);
    };
    const parts = roots.flatMap(root => tool.files.filter(f => f.startsWith(root) && !f.endsWith("/.DS_Store")).map(f => [f.slice(root.length), f])), contents = new Array(parts.length);
    let next = 0;
    await Promise.all(Array.from({ length: 12 }, async () => { while (next < parts.length) { const i = next++; contents[i] = new Uint8Array(await (await ask(where(tool) + address(parts[i][1]))).arrayBuffer()); } }));
    parts.forEach(([path], i) => {
      let data = contents[i];
      if (data.length <= 1024 * 1024 && !data.includes(0)) try { data = new TextEncoder().encode(render(new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(data), path)); } catch { /* não é texto: fica como está */ }
      put(render(path), data);
    });
    const own = await files(info.id, Object.values(mine).map(v => v?.file).filter(Boolean));
    for (const [path, value] of Object.entries(mine)) {
      let data;
      if (typeof value === "string") data = new TextEncoder().encode(value);
      else if (typeof value?.file === "string") {
        try { data = new Uint8Array(await own[value.file].arrayBuffer()); } catch { fail("Não encontro o ficheiro {what}.", { what: path }); }
      } else try { data = Uint8Array.from(atob(value.base64), c => c.charCodeAt(0)); } catch { fail("{what}: conteúdo inválido.", { what: path }); }
      put(path, data, true);
    }
    for (const path of seen.keys()) { const pieces = path.split("/"); for (let i = 1; i < pieces.length; i++) if (seen.has(pieces.slice(0, i).join("/"))) fail("Há dois ficheiros para o mesmo sítio: {what}", { what: path }); }
    put(".easytp.json", new TextEncoder().encode(JSON.stringify({ tool: info.id, version: info.version, base, options: chosen }, null, 2) + "\n"), true);
    return out;
  }
  async function create(request) {
    const tool = get(request.id), name = Local.checkName((request.name || "").trim());
    await Local.needPlace(name); // primeiro a pasta: o browser só deixa pedi-la logo a seguir ao clique
    const root = [];
    for (const [path, content] of await plan(tool, read(tool), { ...request, name })) {
      const pieces = path.split("/");
      let nodes = root;
      for (const piece of pieces.slice(0, -1)) {
        let node = nodes.find(n => n.type === "dir" && n.name === piece);
        if (!node) nodes.push(node = { type: "dir", name: piece, children: [] });
        nodes = node.children;
      }
      nodes.push({ type: "file", name: pieces.at(-1), content });
    }
    return Local.deliver(name, root, false);
  }

  return { allow, files, mentioned, locked, actions: { tools, tools_approved: approved, tool_install: install, tool_remove: remove, tool_draft: draft, tool_save: saveDraft, tool_create: create } };
})();
if (document.querySelector("meta[name=token]").content.startsWith("%")) Local.add(SiteTools.actions);
