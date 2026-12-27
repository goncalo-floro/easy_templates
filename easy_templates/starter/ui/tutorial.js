"use strict";
// Um mini tutorial, com uma luz em cada coisa. Não precisas de mudar nada aqui: os passos escreves tu (vê app.js).
// Aparece na primeira vez que se abre cada parte da interface. Clicar em qualquer sítio passa à frente.
// Manter o botão de baixo carregado 2 segundos salta tudo. Um interruptor liga-o e desliga-o.
const Tutorial = (() => {
  const HOLD = 2000;
  const TEXTS = {
    pt: ["Mantém carregado para saltar tudo", "Clica para continuar", "{n} de {m}"],
    en: ["Hold to skip everything", "Click to continue", "{n} of {m}"],
    es: ["Mantén pulsado para saltar todo", "Pulsa para continuar", "{n} de {m}"],
    fr: ["Maintiens pour tout passer", "Clique pour continuer", "{n} sur {m}"],
    de: ["Gedrückt halten, um alles zu überspringen", "Klicke, um weiterzugehen", "{n} von {m}"]
  };
  const make = (tag, props = {}, ...children) => {
    const node = document.createElement(tag);
    for (const [key, value] of Object.entries(props)) key in node ? node[key] = value : node.setAttribute(key, value);
    node.append(...children);
    return node;
  };
  let set = null, store = null, now = null; // now: { steps, index, dialog, ... } enquanto está aberto
  const seen = new Set(), calm = matchMedia("(prefers-reduced-motion: reduce)");
  const say = n => (TEXTS[set.lang] ?? TEXTS.en)[n], pages = () => Object.keys(set.steps());
  const find = ([target]) => typeof target === "string" ? document.querySelector(target) : target();
  /** Está ligado enquanto houver alguma parte por ver. */
  const on = () => pages().some(page => !seen.has(page));
  const paint = () => set.button?.setAttribute("aria-checked", String(on()));
  function remember() {
    paint();
    try { store?.setItem(set.key, JSON.stringify([...seen])); } catch { /* só não fica lembrado */ }
    if (!store) set.save([...seen]); // no Easy Templates não há onde o guardar: vai com o rascunho
  }

  /**
   * steps: () => ({ parte: [["#onde", "Título", "Texto", antes?], ...] }). Em vez de "#onde" pode ser uma função que devolve o elemento, e antes() corre primeiro.
   * page: () => a parte que está aberta. button: o interruptor. lang: a língua. seen e save: as partes já vistas, para guardares com easytp.save.
   * blocked: () => true enquanto não deve aparecer. face: (g, passo) => {...} desenha um boneco em 24 por 24. changed: ligado => {...}.
   */
  function setup(options) {
    set = { page: () => pages()[0], lang: "en", key: "tutorial", save() {}, blocked: () => false, ...options };
    try { store = localStorage; store.getItem(set.key); } catch { store = null; }
    let list = set.seen;
    try { if (store) list = JSON.parse(store.getItem(set.key)); } catch { /* estragado: começa de novo */ }
    seen.clear();
    for (const page of Array.isArray(list) ? list : []) seen.add(page);
    if (set.button) { set.button.setAttribute("role", "switch"); set.button.addEventListener("click", toggle); }
    paint();
    visit();
  }

  function place() {
    if (!now) return;
    const { hole, card, steps, index } = now, target = find(steps[index]), W = innerWidth, H = innerHeight;
    if (!target || now.leaving) return;
    const r = target.getBoundingClientRect(), gap = 7;
    const left = Math.max(4, r.left - gap), up = Math.max(4, r.top - gap), right = Math.min(W - 4, r.right + gap), down = Math.min(H - 4, r.bottom + gap);
    Object.assign(hole.style, { left: `${left}px`, top: `${up}px`, width: `${Math.max(0, right - left)}px`, height: `${Math.max(0, down - up)}px` });
    // O balão vai para o lado com mais espaço, sem tapar o que se está a mostrar nem o botão de baixo.
    const w = card.offsetWidth, h = card.offsetHeight, low = H - 84, room = { right: W - right - w, left: left - w, below: low - down - h, above: up - h };
    const side = ["right", "left", "below", "above"].filter(s => room[s] >= 24).sort((a, b) => (b === "below") - (a === "below") || room[b] - room[a])[0];
    const x = side === "right" ? right + 20 : side === "left" ? left - w - 20 : (left + right - w) / 2, y = side === "below" ? down + 20 : side === "above" ? up - h - 20 : side ? (up + down - h) / 2 : up + 16; // o que enche o ecrã fica com o balão lá dentro, em cima
    const cx = Math.min(W - w - 12, Math.max(12, x)), cy = Math.min(low - h, Math.max(12, y));
    Object.assign(card.style, { left: `${cx}px`, top: `${cy}px` });
    card.dataset.side = side ?? "";
    card.style.setProperty("--tip", side === "below" || side === "above" ? `${Math.min(w - 26, Math.max(26, (left + right) / 2 - cx))}px` : `${Math.min(h - 26, Math.max(26, (up + down) / 2 - cy))}px`);
  }

  function show(index) {
    const { steps, title, text, dots, card } = now;
    now.index = index;
    steps[index][3]?.();
    const target = find(steps[index]);
    target?.scrollIntoView({ block: "nearest" });
    title.textContent = steps[index][1]; text.textContent = steps[index][2];
    dots.replaceChildren(...steps.map((_, i) => make("i", { className: i < index ? "done" : i === index ? "on" : "" })));
    dots.setAttribute("aria-label", say(2).replace("{n}", index + 1).replace("{m}", steps.length));
    place();
    if (!calm.matches) card.animate([{ transform: "translateY(8px) scale(.97)", opacity: .2 }, { transform: "none", opacity: 1 }], { duration: 260, easing: "cubic-bezier(.2,1.4,.4,1)" });
  }
  const next = () => { if (!now || now.leaving) return; now.index + 1 < now.steps.length ? show(now.index + 1) : leave(); };
  const back = () => { if (now && !now.leaving && now.index) show(now.index - 1); };

  /** A luz abre até apanhar o ecrã todo. */
  function leave() {
    if (!now || now.leaving) return;
    now.leaving = true;
    const { dialog, hole, page } = now;
    seen.add(page); remember();
    dialog.classList.add("leaving");
    Object.assign(hole.style, { left: "-20px", top: "-20px", width: `${innerWidth + 40}px`, height: `${innerHeight + 40}px` });
    setTimeout(() => { now = null; dialog.close(); dialog.remove(); }, calm.matches ? 0 : 420);
  }

  function holdButton() {
    const label = make("span", {}, say(0)), node = make("button", { type: "button", className: "hold" }, make("i"), label);
    let since = 0, amount = 0, before = 0, running = false;
    const tick = time => {
      const passed = Math.min(600, time - before); before = time;
      amount = Math.min(1, Math.max(0, amount + (since ? passed / HOLD : -passed / 300))); // larga-se, e volta para trás
      node.style.setProperty("--full", amount);
      if (amount >= 1) { running = false; node.classList.add("full"); return setTimeout(leave, calm.matches ? 0 : 160); }
      running = Boolean(since || amount);
      if (running) requestAnimationFrame(tick);
    };
    const press = () => { if (since || amount >= 1) return; since = 1; node.classList.add("held"); if (!running) { running = true; before = performance.now(); requestAnimationFrame(tick); } };
    const release = () => {
      if (!since) return;
      since = 0; node.classList.remove("held");
      if (amount < 1 && !calm.matches) label.animate([0, -4, 4, -3, 0].map(x => ({ transform: `translateX(${x}px)` })), { duration: 260 });
    };
    node.addEventListener("pointerdown", event => { if (event.button) return; node.setPointerCapture(event.pointerId); press(); });
    for (const type of ["pointerup", "pointercancel", "lostpointercapture", "blur"]) node.addEventListener(type, release);
    node.addEventListener("keydown", event => { if ([" ", "Enter"].includes(event.key)) { event.preventDefault(); event.stopPropagation(); press(); } });
    node.addEventListener("keyup", release);
    node.addEventListener("click", event => event.stopPropagation());
    node.addEventListener("contextmenu", event => event.preventDefault()); // no telemóvel, manter o dedo abre um menu
    return node;
  }

  function start() {
    const page = set.page(), all = set.steps()[page];
    if (now || !all) return;
    const steps = all.filter(step => { step[3]?.(); return find(step); });
    if (!steps.length) return;
    const face = set.face && make("canvas", { width: 24, height: 24, ariaHidden: "true" }), title = make("h2", { id: "tutorial-title" }), text = make("p"), dots = make("div", { className: "dots", role: "img" }), hole = make("div", { className: "hole" });
    const card = make("div", { className: face ? "card" : "card plain", role: "status" }, ...(face ? [face] : []), make("div", {}, title, text), make("div", { className: "foot" }, dots, make("small", {}, say(1))));
    const dialog = make("dialog", { className: "tutorial", "aria-labelledby": "tutorial-title", tabIndex: -1 }, hole, card, holdButton());
    now = { steps, index: 0, dialog, hole, card, title, text, dots, page };
    dialog.addEventListener("click", next);
    dialog.addEventListener("cancel", event => { event.preventDefault(); leave(); });
    dialog.addEventListener("keydown", event => { if (["Enter", " ", "ArrowRight"].includes(event.key)) { event.preventDefault(); next(); } if (event.key === "ArrowLeft") { event.preventDefault(); back(); } });
    document.body.append(dialog); dialog.showModal(); dialog.focus();
    show(0);
    (function frame() {
      if (now?.dialog !== dialog) return;
      place();
      if (face) { const g = face.getContext("2d"); g.imageSmoothingEnabled = false; g.clearRect(0, 0, 24, 24); set.face(g, now.index); }
      requestAnimationFrame(frame);
    })();
  }

  /** Chama-se ao abrir uma parte da interface: mostra-o se for a primeira vez, e se não houver outra janela aberta. */
  function visit() {
    const page = set.page();
    if (seen.has(page) || now) return;
    setTimeout(function wait() {
      if (set.page() !== page || now || seen.has(page)) return;
      if (document.querySelector("dialog[open]") || set.blocked()) return setTimeout(wait, 400);
      start();
    }, 250);
  }
  /** Ligar mostra-o outra vez em todas as partes, a começar já nesta. Desligar dá-as todas como vistas. */
  function toggle() {
    if (on()) for (const page of pages()) seen.add(page); else seen.clear();
    remember();
    set.changed?.(on());
    if (on()) start();
  }
  return { setup, visit, toggle, get seen() { return store ? undefined : [...seen]; } };
})();
