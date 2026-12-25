"use strict";
// Mostra a página na língua da pessoa. Os textos escrevem-se em português e as traduções estão em TEXTS.
// Se a língua não estiver em TEXTS, a página fica em inglês e o browser traduz o resto, quando sabe fazê-lo (Chrome e Edge).
const I18N = (() => {
  const LANGS = { pt: "Português", en: "English", es: "Español", fr: "Français", de: "Deutsch" };
  const ORDER = ["en", "es", "fr", "de"];
  const KEY = "lang", ATTRIBUTES = ["placeholder", "aria-label", "alt", "title"];
  const page = typeof document !== "undefined";
  const read = () => { try { return localStorage.getItem(KEY) || ""; } catch { return ""; } };
  const root = lang => String(lang || "").toLowerCase().split("-")[0];

  const chosen = page && LANGS[read()] ? read() : "";
  const wanted = !page ? ["pt"] : chosen ? [chosen] : (navigator.languages?.length ? navigator.languages : [navigator.language]).map(root);
  const lang = wanted.find(l => LANGS[l]) || "en";
  const other = !wanted.some(l => LANGS[l]) && wanted[0] || ""; // uma língua que não temos
  const plural = new Intl.PluralRules(lang === "pt" ? "pt-PT" : lang); // no Brasil diz-se "0 visita"

  /** tr("{n} erro|{n} erros", { n: 2 }): a parte depois da barra é o plural. */
  function tr(text, vars = {}) {
    const found = lang === "pt" ? text : TEXTS[text]?.[ORDER.indexOf(lang)] ?? text;
    const [one, many = one] = "n" in vars ? found.split("|") : [found];
    return ("n" in vars && plural.select(vars.n) !== "one" ? many : one).replace(/\{(\w+)\}/g, (all, name) => vars[name] ?? all);
  }

  /** Troca os textos que já estão escritos no HTML. */
  function translate(zone) {
    const known = text => { const key = text.trim().replace(/\s+/g, " "); return key && Object.hasOwn(TEXTS, key) ? tr(key) : null; };
    const walker = document.createTreeWalker(zone, NodeFilter.SHOW_TEXT);
    for (let node; (node = walker.nextNode());) {
      const text = known(node.data);
      if (text) node.data = node.data.match(/^\s*/)[0] + text + node.data.match(/\s*$/)[0];
    }
    for (const name of ATTRIBUTES) for (const el of zone.querySelectorAll(`[${name}]`)) {
      const text = known(el.getAttribute(name));
      if (text) el.setAttribute(name, text);
    }
  }

  function start() {
    if (lang !== "pt") {
      translate(document.body);
      const about = document.querySelector("meta[name=description]");
      if (about) about.content = tr(about.content);
      document.title = document.title.split(" - ").map(part => tr(part)).join(" - ");
    }
    for (const select of document.querySelectorAll("select[data-lang]")) {
      select.setAttribute("aria-label", tr("Língua"));
      select.replaceChildren(new Option(tr("Automática"), ""), ...Object.entries(LANGS).map(([code, name]) => new Option(name, code)));
      select.value = chosen;
      select.addEventListener("change", () => {
        try { select.value ? localStorage.setItem(KEY, select.value) : localStorage.removeItem(KEY); } catch { /* só não fica lembrada */ }
        location.reload();
      });
    }
    document.documentElement.classList.remove("translating");
    if (other) useBrowser().catch(() => {}); // sem tradutor, fica em inglês
  }

  // ---------- outras línguas, com o tradutor do próprio browser ----------
  async function useBrowser() {
    if (!("Translator" in self)) return;
    const pair = { sourceLanguage: lang, targetLanguage: other };
    const state = await Translator.availability(pair);
    if (state === "unavailable") return;
    // Se ainda for preciso descarregar a língua, o browser só deixa depois de a pessoa carregar em alguma coisa.
    if (state !== "available" && !navigator.userActivation?.isActive) await new Promise(resolve => {
      const go = () => { removeEventListener("pointerup", go); removeEventListener("keyup", go); resolve(); };
      addEventListener("pointerup", go); addEventListener("keyup", go);
    });
    const translator = await Translator.create(pair);
    const cache = new Map(), done = new WeakMap(); // nó -> o texto que lá pusemos, para não o traduzir outra vez
    const ask = text => { if (!cache.has(text)) cache.set(text, translator.translate(text)); return cache.get(text); };
    const skip = el => !el || el.closest("[translate=no], script, style, kbd, code, select, textarea");
    const words = text => /\p{L}{2}/u.test(text);
    async function node(n) {
      const text = n.data;
      if (!words(text) || done.get(n) === text || skip(n.parentElement)) return;
      const result = text.match(/^\s*/)[0] + (await ask(text.trim())).trim() + text.match(/\s*$/)[0];
      if (n.data === text) { done.set(n, result); n.data = result; }
    }
    async function attributes(el) {
      const mine = done.get(el) || {};
      done.set(el, mine);
      for (const name of ATTRIBUTES) {
        const text = el.getAttribute(name);
        if (!text || !words(text) || mine[name] === text || el.closest("[translate=no]")) continue;
        const result = await ask(text);
        if (el.getAttribute(name) === text) { mine[name] = result; el.setAttribute(name, result); }
      }
    }
    const quiet = promise => promise.catch(() => {});
    function zone(start) {
      if (start.nodeType === 3) return quiet(node(start));
      if (start.nodeType !== 1) return;
      const walker = document.createTreeWalker(start, NodeFilter.SHOW_TEXT);
      for (let n; (n = walker.nextNode());) quiet(node(n));
      for (const el of [start, ...start.querySelectorAll(ATTRIBUTES.map(a => `[${a}]`).join())]) quiet(attributes(el));
    }
    new MutationObserver(changes => {
      for (const c of changes) c.type === "childList" ? c.addedNodes.forEach(zone) : c.type === "attributes" ? quiet(attributes(c.target)) : quiet(node(c.target));
    }).observe(document.body, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ATTRIBUTES });
    zone(document.body);
    document.documentElement.lang = other;
  }

  if (page) {
    document.documentElement.lang = lang === "pt" ? "pt-PT" : lang;
    if (lang !== "pt") document.documentElement.classList.add("translating"); // escondida até estar traduzida
  }
  return { lang, tr, start };
})();
const { tr } = I18N;
if (typeof module !== "undefined") module.exports = I18N;
