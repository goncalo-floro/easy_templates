"use strict";
// Versão do site (GitHub Pages): faz no browser o que o servidor Python faz na versão local.
// Pastas, projetos e templates não saem do computador da pessoa. As regras são as mesmas de easy_templates/*.py.
const Local = (() => {
  const fail = (message, vars) => { throw new Error(tr(message, vars)); };

  // ---------- validação (tree.py) ----------
  const RESERVED = /^(con|prn|aux|nul|com[1-9]|lpt[1-9])$/i;
  function checkName(name) {
    if (typeof name !== "string" || !name.trim()) fail("Há uma pasta ou ficheiro sem nome.");
    if (name !== name.trim() || name.endsWith(".")) fail("“{name}” não pode começar ou acabar com espaço, nem acabar com ponto.", { name });
    if (/[<>:"/\\|?*\x00-\x1f]/.test(name)) fail('“{name}” tem caracteres não permitidos (< > : " / \\ | ? *).', { name });
    if (RESERVED.test(name.split(".")[0])) fail("“{name}” é um nome reservado no Windows.", { name });
    if (new TextEncoder().encode(name).length > 200) fail("Há um nome demasiado comprido.");
    return name;
  }
  function text(value, limit, what) {
    if (value == null) return "";
    if (typeof value !== "string" || value.length > limit) fail("{what}: texto inválido ou demasiado longo.", { what });
    return value;
  }
  function cleanTree(nodes) {
    let count = 0;
    const walk = (items, depth) => {
      if (!Array.isArray(items) || depth > 20) fail("A estrutura de pastas é inválida ou demasiado funda.");
      const seen = new Set();
      return items.map(item => {
        if (++count > 2000) fail("O template passa os {max} itens.", { max: 2000 });
        if (!item || !["dir", "file"].includes(item.type)) fail("A estrutura de pastas é inválida.");
        const name = checkName(item.name), key = name.toLowerCase();
        if (seen.has(key)) fail("“{name}” está repetido na mesma pasta.", { name });
        seen.add(key);
        const node = { type: item.type, name, note: text(item.note, 500, tr("Nota")) };
        if (item.type === "dir") node.children = walk(item.children ?? [], depth + 1);
        else node.content = text(item.content, 200000, name);
        return node;
      });
    };
    return walk(nodes, 1);
  }
  function cleanTemplate(data) {
    if (!data || typeof data !== "object" || Array.isArray(data)) fail("Isto não é um template válido.");
    const name = text(data.name, 80, tr("Nome")).trim();
    if (!name) fail("Dá um nome ao template.");
    const tags = data.tags ?? [];
    if (!Array.isArray(tags) || !tags.every(t => typeof t === "string")) fail("As etiquetas são inválidas.");
    return { name, description: text(data.description, 1000, tr("Descrição")).trim(),
      tags: tags.map(t => t.trim().slice(0, 30)).filter(Boolean).slice(0, 8), tree: cleanTree(data.tree ?? []) };
  }

  // ---------- myTemplates, guardados neste browser ----------
  const KEY = "easy-templates.mine";
  let general = null;
  function readMine() {
    try { return JSON.parse(localStorage.getItem(KEY)) || {}; } catch { return {}; }
  }
  function writeMine(mine) {
    try { localStorage.setItem(KEY, JSON.stringify(mine)); }
    catch { fail("O browser não deixou guardar. Pode estar sem espaço ou em modo privado."); }
  }
  async function templates() {
    if (!general) {
      const response = await fetch("templates.json");
      if (!response.ok) fail("Não consegui carregar os templates. Atualiza a página.");
      general = await response.json();
    }
    const found = general.map(t => ({ id: t.id, source: "general", ...cleanTemplate(t) })), warnings = [];
    for (const [id, data] of Object.entries(readMine()).sort(([a], [b]) => a < b ? -1 : 1)) {
      try { found.push({ id, source: "mine", ...cleanTemplate(data) }); } catch (error) { warnings.push(`${id}: ${error.message}`); }
    }
    return { templates: found, warnings };
  }
  function save({ template, id }) {
    const data = cleanTemplate(template), mine = readMine();
    if (id && !Object.hasOwn(mine, id)) fail("Este template já não existe.");
    if (!id) {
      const base = slugify(data.name);
      id = base;
      for (let n = 2; Object.hasOwn(mine, id); n++) id = `${base}-${n}`;
    }
    mine[id] = data;
    writeMine(mine);
    return { id, source: "mine", ...data };
  }
  function remove({ id }) {
    const mine = readMine();
    if (!Object.hasOwn(mine, id)) fail("Este template já não existe.");
    delete mine[id];
    writeMine(mine);
    return {};
  }

  // ---------- pasta escolhida ----------
  const canPick = "showDirectoryPicker" in window;
  let folder = null; // FileSystemDirectoryHandle, ou lista de ficheiros nos browsers sem acesso a pastas
  function database(mode, use) {
    return new Promise((resolve, reject) => {
      const open = indexedDB.open("easy-templates", 2);
      open.onupgradeneeded = () => { if (!open.result.objectStoreNames.contains("folders")) open.result.createObjectStore("folders"); };
      open.onerror = () => reject(open.error);
      open.onsuccess = () => {
        const request = use(open.result.transaction("folders", mode).objectStore("folders"));
        request.onsuccess = () => { resolve(request.result); open.result.close(); };
        request.onerror = () => { reject(request.error); open.result.close(); };
      };
    });
  }
  async function restore() {
    if (canPick) try { folder = await database("readonly", store => store.get("projects")) || null; } catch { /* sem armazenamento */ }
  }
  async function pick() {
    try { folder = await showDirectoryPicker({ id: "projetos", mode: "readwrite" }); }
    catch (error) {
      if (error.name === "AbortError") return false;
      fail("O browser não deixou abrir essa pasta. Escolhe outra.");
    }
    try { await database("readwrite", store => store.put(folder, "projects")); } catch { /* só não fica lembrada */ }
    return true;
  }
  const allowed = async () => canPick && Boolean(folder) && await folder.queryPermission({ mode: "readwrite" }) === "granted";
  async function needFolder() {
    if (!folder) fail("Escolhe primeiro uma pasta.");
    if (canPick && !await allowed() && await folder.requestPermission({ mode: "readwrite" }) !== "granted")
      fail("Sem a tua autorização não consigo usar a pasta. Tenta outra vez e escolhe permitir.");
    return folder;
  }
  function explain(error) {
    if (error.name === "NotFoundError") return new Error(tr("Essa pasta já não existe ou mudou de sítio. Escolhe-a outra vez."));
    if (error.name === "NotAllowedError") return new Error(tr("O browser não tem permissão para usar essa pasta. Escolhe-a outra vez."));
    return error instanceof DOMException ? new Error(tr("O browser não conseguiu usar a pasta: {what}", { what: error.message })) : error;
  }

  // ---------- criar projeto (builder.py) ----------
  function render(value, values, filename = "") {
    const escape = /\.(json|toml|godot)$/i.test(filename);
    return value.replace(VARIABLES, (_, key) => escape ? JSON.stringify(values[key]).slice(1, -1) : values[key]);
  }
  function renderTree(nodes, values) {
    const walk = items => items.map(n => {
      const name = render(n.name, values);
      return n.type === "dir" ? { ...n, name, children: walk(n.children) } : { ...n, name, content: render(n.content, values, name) };
    });
    return cleanTree(walk(nodes));
  }
  async function exists(parent, name) {
    try { await parent.getDirectoryHandle(name); return true; }
    catch (error) {
      if (error.name === "NotFoundError") return false;
      if (error.name === "TypeMismatchError") return true;
      throw error;
    }
  }
  async function write(nodes, target, gitkeep) {
    const file = async (name, content) => {
      const stream = await (await target.getFileHandle(name, { create: true })).createWritable();
      await stream.write(content);
      await stream.close();
    };
    if (!nodes.length && gitkeep) await file(".gitkeep", "");
    for (const n of nodes) {
      if (n.type === "dir") await write(n.children, await target.getDirectoryHandle(n.name, { create: true }), gitkeep);
      else await file(n.name, n.content);
    }
  }
  async function create({ source, id, name, description, gitkeep }) {
    const project = checkName((name || "").trim());
    const template = (await templates()).templates.find(t => t.source === source && t.id === id) || fail("Este template já não existe.");
    const tree = renderTree(template.tree, projectValues(project, (description || "").trim()));
    if (!canPick) {
      download(zip(project, tree, gitkeep), project + ".zip");
      return { path: project + ".zip", zip: true };
    }
    const parent = await needFolder();
    if (await exists(parent, project)) fail("Já existe “{name}” nessa pasta. Escolhe outro nome.", { name: project });
    const target = await parent.getDirectoryHandle(project, { create: true });
    try { await write(tree, target, gitkeep); }
    catch (error) {
      await parent.removeEntry(project, { recursive: true }).catch(() => {}); // foi criada agora: não deixa nada a meio
      throw error;
    }
    return { path: parent.name + "/" + project };
  }

  // ---------- .zip, para browsers sem acesso a pastas ----------
  const CRC = Uint32Array.from({ length: 256 }, (_, n) => { for (let k = 0; k < 8; k++) n = n & 1 ? 0xedb88320 ^ n >>> 1 : n >>> 1; return n; });
  const crc32 = bytes => { let c = ~0; for (const b of bytes) c = CRC[(c ^ b) & 255] ^ c >>> 8; return ~c >>> 0; };
  function zip(project, tree, gitkeep) {
    const entries = [], encode = value => new TextEncoder().encode(value);
    const walk = (nodes, path) => {
      entries.push([encode(path), new Uint8Array()]);
      if (!nodes.length && gitkeep) entries.push([encode(path + ".gitkeep"), new Uint8Array()]);
      for (const n of nodes) n.type === "dir" ? walk(n.children, path + n.name + "/") : entries.push([encode(path + n.name), encode(n.content)]);
    };
    walk(tree, project + "/");
    const now = new Date(), time = now.getHours() << 11 | now.getMinutes() << 5 | now.getSeconds() >> 1;
    const date = now.getFullYear() - 1980 << 9 | now.getMonth() + 1 << 5 | now.getDate();
    const record = (size, fields) => {
      const view = new DataView(new ArrayBuffer(size));
      for (const [at, bytes, value] of fields) bytes === 2 ? view.setUint16(at, value, true) : view.setUint32(at, value, true);
      return new Uint8Array(view.buffer);
    };
    const body = [], index = [];
    let offset = 0;
    for (const [name, data] of entries) {
      // versão 2.0, nomes em UTF-8 (0x800), sem compressão
      const common = at => [[at, 2, 20], [at + 2, 2, 0x800], [at + 6, 2, time], [at + 8, 2, date], [at + 10, 4, crc32(data)], [at + 14, 4, data.length], [at + 18, 4, data.length], [at + 22, 2, name.length]];
      const local = record(30, [[0, 4, 0x04034b50], ...common(4)]);
      index.push(record(46, [[0, 4, 0x02014b50], [4, 2, 20], ...common(6), [42, 4, offset]]), name);
      body.push(local, name, data);
      offset += local.length + name.length + data.length;
    }
    const size = index.reduce((sum, part) => sum + part.length, 0);
    const end = record(22, [[0, 4, 0x06054b50], [8, 2, entries.length], [10, 2, entries.length], [12, 4, size], [16, 4, offset]]);
    return new Blob([...body, ...index, end], { type: "application/zip" });
  }

  // ---------- detetar parecidos (scanner.py) ----------
  const IGNORE = new Set(["node_modules", "__pycache__", "venv", "env", "bin", "obj", "build", "dist", "target", "addons", "out", "coverage"]);
  const MARKERS = new Set(["project.godot", "export_presets.cfg", "dockerfile", "docker-compose.yml", "package.json", "requirements.txt", "pyproject.toml",
    "index.html", "pom.xml", "pubspec.yaml", "cargo.toml", "go.mod", "nginx.conf", "sonar-project.properties", "main.py", "makefile", "cmakelists.txt"]);
  const COMMON = new Set(["readme.md", ".gitignore", ".gitattributes", ".editorconfig", ".dockerignore", ".env.example", "license", "schemas.py", "app.py"]);
  const wanted = name => !IGNORE.has(name.toLowerCase()) && (!name.startsWith(".") || name === ".github");
  const normal = path => path.toLowerCase().replace(/[_ ]/g, "-");
  const byName = (a, b) => a.name.toLowerCase() < b.name.toLowerCase() ? -1 : 1;
  const compare = (a, b) => a < b ? -1 : a > b ? 1 : 0;

  // Uma pasta, venha ela do browser ou de uma lista de ficheiros: { name, list() }
  const fromHandle = handle => ({ name: handle.name, dir: handle.kind === "directory", async list() {
    const out = [];
    for await (const child of handle.values()) out.push(fromHandle(child));
    return out;
  } });
  function fromFiles(files) {
    const make = (name, dir) => ({ name, dir, items: new Map(), async list() { return [...this.items.values()]; } });
    let root = null;
    for (const file of files) {
      const parts = file.webkitRelativePath.split("/");
      root ??= make(parts[0], true);
      let at = root;
      parts.slice(1).forEach((part, i, all) => {
        if (!at.items.has(part)) at.items.set(part, make(part, i < all.length - 1));
        at = at.items.get(part);
      });
    }
    return root;
  }
  async function readProject(root) {
    const dirs = new Map(), files = new Map(), pending = [[root, "", 1]];
    while (pending.length && dirs.size < 1500) {
      const [at, prefix, depth] = pending.shift();
      let entries;
      try { entries = (await at.list()).sort(byName); } catch { if (at === root) fail("Não consigo ler “{name}”.", { name: root.name }); continue; }
      for (const entry of entries) {
        if (entry.dir && wanted(entry.name)) {
          try { checkName(entry.name); } catch { continue; }
          const path = prefix + entry.name;
          if (!dirs.has(normal(path))) dirs.set(normal(path), path);
          if (depth < 3) pending.push([entry, path + "/", depth + 1]);
        } else if (!entry.dir && depth === 1 && (MARKERS.has(entry.name.toLowerCase()) || COMMON.has(entry.name.toLowerCase()))) files.set(entry.name.toLowerCase(), entry.name);
      }
    }
    return { name: root.name, dirs, files };
  }
  const level = path => path.split("/").length - 1;
  function features(project) {
    const weights = new Map();
    for (const path of project.dirs.keys()) if (level(path) < 2 && !path.startsWith(".github")) weights.set("d:" + path, level(path) ? 0.1 : 3);
    for (const name of project.files.keys()) if (MARKERS.has(name)) weights.set("f:" + name, 3);
    return weights;
  }
  function similarity(a, b) {
    let shared = 0, total = 0;
    for (const [key, weight] of new Map([...a, ...b])) { total += weight; if (a.has(key) && b.has(key)) shared += weight; }
    return total ? shared / total : 0;
  }
  function group(projects) {
    const all = projects.map(features), score = all.map(a => all.map(b => similarity(a, b)));
    const groups = projects.map((_, i) => [i]);
    const mean = (a, b) => { let sum = 0; for (const i of a) for (const j of b) sum += score[i][j]; return sum / (a.length * b.length); };
    while (groups.length > 1) {
      let best = -1, x = 0, y = 0;
      for (let i = 0; i < groups.length; i++) for (let j = i + 1; j < groups.length; j++) {
        const value = mean(groups[i], groups[j]);
        if (value >= best) [best, x, y] = [value, i, j];
      }
      if (best < 0.4) break;
      groups[x].push(...groups.splice(y, 1)[0]);
    }
    return groups.map(members => {
      const pairs = members.flatMap(i => members.filter(j => i < j).map(j => score[i][j]));
      return { projects: members.map(i => projects[i]), similarity: pairs.length ? Math.round(100 * pairs.reduce((a, b) => a + b) / pairs.length) : null };
    }).sort((a, b) => b.projects.length - a.projects.length);
  }
  function suggest(projects) {
    const n = projects.length, need = n <= 2 ? n : Math.ceil(n / 2);
    const holders = (field, key) => projects.filter(p => p[field].has(key));
    const note = (field, key) => n > 1 ? tr("Em {k} de {n} projetos", { k: holders(field, key).length, n }) : "";
    const shared = field => [...new Set(projects.flatMap(p => [...p[field].keys()]))].filter(key => holders(field, key).length >= need).map(key => {
      const spellings = new Map();
      for (const p of holders(field, key)) spellings.set(p[field].get(key), (spellings.get(p[field].get(key)) || 0) + 1);
      return [key, [...spellings].reduce((a, b) => b[1] > a[1] ? b : a)[0]];
    });
    const root = [], index = new Map();
    for (const [key, original] of shared("dirs").sort(([a], [b]) => level(a) - level(b) || compare(a, b))) {
      const node = { type: "dir", name: original.split("/").pop(), note: note("dirs", key), children: [] };
      (level(key) ? index.get(key.slice(0, key.lastIndexOf("/"))).children : root).push(node);
      index.set(key, node);
    }
    for (const [key, original] of shared("files").sort(([a], [b]) => compare(a, b)))
      root.push({ type: "file", name: original, note: note("files", key), content: key === "readme.md" ? "# {{nome}}\n\n{{descricao}}\n" : "" });
    const names = projects.map(p => p.name);
    return { name: (n === 1 ? names[0] : tr(n > 2 ? "Template de {names} e outros" : "Template de {names}", { names: names.slice(0, 2).join(", ") })).slice(0, 80),
      description: tr("Baseado em {names}.", { names: names.join(", ") }).slice(0, 1000), tags: [], tree: root };
  }
  async function scan({ single }) {
    const chosen = await needFolder(), root = canPick ? fromHandle(chosen) : chosen;
    let groups;
    if (single) groups = [{ projects: [await readProject(root)], similarity: null }];
    else {
      const folders = (await root.list()).filter(e => e.dir && wanted(e.name) && !e.name.startsWith(".")).sort(byName);
      if (folders.length > 150) fail("Essa pasta tem mais de 150 subpastas. Escolhe a pasta onde guardas os projetos.");
      groups = group((await Promise.all(folders.map(readProject))).filter(p => p.dirs.size || p.files.size));
    }
    return { groups: groups.map(g => ({ projects: g.projects.map(p => p.name), similarity: g.similarity, template: suggest(g.projects) })) };
  }

  // ---------- ferramentas aprovadas: cada uma tem o seu site, ou pelo menos o repositório ----------
  async function approved() {
    const response = await fetch("https://raw.githubusercontent.com/goncalo-floro/easy-templates-tools/HEAD/tools.json", { credentials: "omit", referrerPolicy: "no-referrer" });
    if (!response.ok) fail("Não consegui ler a lista de ferramentas.");
    const words = value => String((value && typeof value === "object" ? value[I18N.lang] || value.en || Object.values(value)[0] : value) ?? "").slice(0, 300);
    const list = Object.entries(await response.json()).filter(([, t]) => /^[A-Za-z0-9][A-Za-z0-9-]*\/[A-Za-z0-9._-]+$/.test(t?.repo));
    return { tools: await Promise.all(list.map(async ([id, t]) => {
      const [owner, repo] = t.repo.split("/"), page = `https://${owner.toLowerCase()}.github.io/${repo}/`;
      const live = await fetch(page, { method: "HEAD", credentials: "omit", referrerPolicy: "no-referrer" }).then(r => r.ok, () => false);
      return { id, name: words(t.name) || id, description: words(t.description), live, page: live ? page : `https://github.com/${t.repo}` };
    })) };
  }

  const actions = { templates, save, delete: remove, create, scan, tools_approved: approved };
  return {
    canPick, restore, pick, allowed,
    get folderName() { return folder ? folder.name : ""; },
    useFiles(files) { folder = files.length ? fromFiles(files) : null; },
    async run(action, data) { try { return await actions[action](data); } catch (error) { throw explain(error); } },
  };
})();
