"use strict";
// O que se mexe: a cena de cada ferramenta, os papéis a flutuar e a festa quando se cria um projeto. Tudo desenhado por código.
const Scenes = (() => {
  const calm = matchMedia("(prefers-reduced-motion: reduce)");
  const PAPER = ["#ffc933", "#ff7a59", "#3ddc97", "#4aa8ff", "#a57bff", "#ff8fc7"];
  const mix = (a, b, t) => { const n = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16)), x = n(a), y = n(b); return `rgb(${x.map((v, i) => Math.round(v + (y[i] - v) * t)).join()})`; };
  const ease = t => t < 0 ? 0 : t > 1 ? 1 : 1 - (1 - t) ** 3, bounce = t => t <= 0 ? 0 : t >= 1 ? 1 : 1 + 2.7 * (t - 1) ** 3 + 1.7 * (t - 1) ** 2;
  const box = (g, x, y, w, h, r = 0) => { g.beginPath(); g.roundRect(x, y, w, h, r); g.fill(); };

  // ---------- platformer: um nível que se joga sozinho ----------
  const HERO = ["..kkkk..", ".kssssk.", ".kswswk.", ".kssssk.", "..rrrr..", ".krrrrk.", "..bbbb..", "..b..b.."], INK = { k: "#2a1a5e", s: "#ffd9a8", w: "#2a1a5e", r: "#ff5c49", b: "#3b6bff" };
  const GROUND = "##########..#######...########..######..###########...######", COINS = [4, 5, 10.5, 16, 19.7, 26, 27, 30.5, 36.5, 41, 42, 51.7, 56], BUGS = [14, 24, 45];
  function platformer(g, t) {
    const speed = 62, S = 16, length = GROUND.length * S, go = t * speed, floor = 132;
    const sky = g.createLinearGradient(0, 0, 0, 180); sky.addColorStop(0, "#5b3df5"); sky.addColorStop(0.6, "#ff7fb0"); sky.addColorStop(1, "#ffd08a"); g.fillStyle = sky; g.fillRect(0, 0, 320, 180);
    g.fillStyle = "#fff3c4"; g.beginPath(); g.arc(246, 62, 24, 0, 7); g.fill();
    for (const [part, color, high, wide, base] of [[0.15, "#8a4fe0", 34, 90, 112], [0.4, "#5a2fb8", 26, 60, 132]]) { g.fillStyle = color; g.beginPath(); g.moveTo(0, 180); for (let x = 0; x <= 320; x += 8) g.lineTo(x, base - Math.abs(Math.sin((x + go * part) / wide)) * high); g.lineTo(320, 180); g.fill(); }
    const at = x => GROUND[((Math.floor(x / S) % GROUND.length) + GROUND.length) % GROUND.length] === "#", hx = 96;
    // salta sozinho antes de cada buraco e de cada bicho
    let lift = 0; const here = go + hx;
    const jumps = []; for (let i = 0; i < GROUND.length; i++) if (GROUND[i] === "#" && GROUND[(i + 1) % GROUND.length] === ".") { let gap = 1; while (GROUND[(i + 1 + gap) % GROUND.length] === ".") gap++; jumps.push([(i + 0.55) * S, (gap + 0.9) * S]); } for (const b of BUGS) jumps.push([(b - 1) * S, 2.4 * S]);
    for (const [from, wide] of jumps) { const p = (((here - from) % length) + length) % length / wide; if (p < 1) lift = Math.max(lift, 4 * p * (1 - p) * (26 + wide * 0.25)); }
    for (let x = -(go % S) - S; x < 336; x += S) { const w = go + x; if (!at(w + 1)) continue; g.fillStyle = "#3a1d8f"; g.fillRect(x, floor, S + 1, 48); g.fillStyle = "#3ddc97"; g.fillRect(x, floor, S + 1, 6); g.fillStyle = "#1fa86f"; g.fillRect(x, floor + 6, S + 1, 2); g.fillStyle = "#4b2bb0"; if (Math.floor(w / S) % 3 === 0) g.fillRect(x + 4, floor + 18, 6, 4); if (Math.floor(w / S) % 4 === 1) g.fillRect(x + 8, floor + 32, 6, 4); }
    const place = u => (((u * S - go) % length) + length) % length;
    for (const c of COINS) { const x = place(c), high = GROUND[Math.floor(c)] === "#" ? 22 : 46; if (x > 330 || x < hx + 4) continue; const w = Math.abs(Math.cos(t * 5 + c)) * 5 + 1; g.fillStyle = "#b8620a"; box(g, x - w - 1, floor - high - 1, w * 2 + 2, 14, 6); g.fillStyle = "#ffd23f"; box(g, x - w, floor - high, w * 2, 12, 6); }
    for (const c of COINS) { const x = place(c), gone = (hx + 4 - x) / speed; if (gone > 0 && gone < 0.4) { g.fillStyle = `rgb(255 240 170 / ${1 - gone / 0.4})`; for (let i = 0; i < 6; i++) g.fillRect(hx + 4 + Math.cos(i) * gone * 50, floor - 26 - Math.sin(i * 1.1) * gone * 50, 2, 2); } }
    for (const b of BUGS) { const x = place(b); if (x > 330) continue; g.fillStyle = "#ff5c49"; box(g, x - 7, floor - 11, 14, 9, 5); g.fillStyle = "#fff"; g.fillRect(x - 5, floor - 8, 3, 3); g.fillRect(x + 1, floor - 8, 3, 3); g.fillStyle = "#2a1a5e"; const s = Math.floor(t * 8) % 2; g.fillRect(x - 5 + s, floor - 2, 4, 2); g.fillRect(x + 2 - s, floor - 2, 4, 2); }
    const step = lift ? 1 : Math.floor(t * 10) % 2; HERO.forEach((row, y) => [...row].forEach((c, x) => { if (c === ".") return; if (y === 7 && step) x += x < 4 ? -1 : 1; g.fillStyle = INK[c]; g.fillRect(hx - 8 + x * 2.5, floor - 20 - lift + y * 2.5, 2.6, 2.6); }));
  }

  // ---------- sites: a página monta-se e muda de cores ----------
  const LOOKS = [["#ffffff", "#ff5c7a", "#2a1a5e", "#ffe3ea"], ["#1b1040", "#ffc933", "#ffffff", "#33206e"], ["#e9fff4", "#0c9f6a", "#0d3b2b", "#bff3da"], ["#fff4d6", "#e4572e", "#3d1c0b", "#ffdf94"], ["#e6f0ff", "#2f6bff", "#0f2250", "#c4d9ff"]];
  function sites(g, t) {
    const loop = 13, now = t % loop, sky = g.createLinearGradient(0, 0, 320, 180); sky.addColorStop(0, "#ff8fc7"); sky.addColorStop(1, "#ffb347"); g.fillStyle = sky; g.fillRect(0, 0, 320, 180);
    const turn = Math.max(0, now - 3.4) / 1.9, i = Math.floor(turn) % LOOKS.length, k = ease((turn % 1) * 3.2), c = LOOKS[i].map((_, n) => now < 3.4 ? LOOKS[0][n] : mix(LOOKS[(i + LOOKS.length - (turn >= 1 ? 1 : 0)) % LOOKS.length][n], LOOKS[i][n], turn < 1 ? 1 : k)), out = now > loop - 0.7 ? ease((now - loop + 0.7) / 0.7) : 0;
    const part = (n, draw) => { const p = bounce((now - 0.25 - n * 0.28) / 0.6) * (1 - out); if (p <= 0) return; g.save(); g.globalAlpha = Math.min(1, p); g.translate(0, (1 - p) * 40); draw(); g.restore(); };
    g.save(); g.translate(0, Math.sin(t * 1.2) * 2);
    g.fillStyle = "rgb(60 10 70 / .22)"; box(g, 50, 32, 228, 134, 10); g.fillStyle = c[0]; box(g, 44, 22, 228, 134, 10); g.fillStyle = c[3]; box(g, 44, 22, 228, 16, [10, 10, 0, 0]);
    ["#ff5c49", "#ffc933", "#3ddc97"].forEach((x, n) => { g.fillStyle = x; g.beginPath(); g.arc(54 + n * 9, 30, 2.6, 0, 7); g.fill(); });
    part(0, () => { g.fillStyle = c[2]; box(g, 56, 46, 32, 5, 2); [0, 1, 2].forEach(n => box(g, 196 + n * 22, 46, 16, 4, 2)); });
    part(1, () => { g.fillStyle = c[2]; box(g, 56, 62, 88, 10, 3); box(g, 56, 76, 64, 10, 3); });
    part(2, () => { g.globalAlpha *= 0.55; g.fillStyle = c[2]; box(g, 56, 92, 80, 4, 2); });
    part(3, () => { g.fillStyle = c[1]; box(g, 56, 102, 40, 12, 6); });
    part(4, () => { g.fillStyle = c[1]; g.beginPath(); g.arc(214, 86, 26, 0, 7); g.fill(); g.fillStyle = c[3]; box(g, 166, 82, 44, 32, 6); g.fillStyle = c[2]; g.beginPath(); g.moveTo(178, 114); g.lineTo(204, 74); g.lineTo(232, 114); g.fill(); });
    [0, 1, 2].forEach(n => part(5 + n, () => { g.fillStyle = c[3]; box(g, 56 + n * 69, 122, 62, 26, 5); g.fillStyle = c[1]; g.beginPath(); g.arc(66 + n * 69, 131, 4, 0, 7); g.fill(); g.fillStyle = c[2]; box(g, 74 + n * 69, 129, 34, 4, 2); g.globalAlpha *= 0.5; box(g, 62 + n * 69, 139, 46, 3, 1.5); }));
    if (now > 3 && !out) { const press = turn % 1 < 0.15 ? 2 : 0, x = 84 + Math.sin(t * 0.9) * 5, y = 110 + press; g.fillStyle = "#fff"; g.strokeStyle = "#2a1a5e"; g.lineWidth = 1.5; g.beginPath(); g.moveTo(x, y); g.lineTo(x, y + 15); g.lineTo(x + 4, y + 11.5); g.lineTo(x + 7, y + 17); g.lineTo(x + 10, y + 15.5); g.lineTo(x + 7, y + 10); g.lineTo(x + 12, y + 9.5); g.closePath(); g.fill(); g.stroke(); }
    g.restore();
  }

  // ---------- qualquer outra: uma pasta de onde sai um projeto ----------
  function other(g, t, id) {
    const seed = [...id].reduce((s, c) => (s * 31 + c.charCodeAt(0)) % 9973, 7), at = n => PAPER[(seed + n) % PAPER.length], sky = g.createLinearGradient(0, 0, 320, 180); sky.addColorStop(0, mix(at(0), "#1f1147", 0.35)); sky.addColorStop(1, at(1)); g.fillStyle = sky; g.fillRect(0, 0, 320, 180);
    const now = t % 6;
    g.fillStyle = mix(at(2), "#1f1147", 0.3); box(g, 104, 84, 112, 72, 8); box(g, 104, 76, 44, 20, 6);
    for (let i = 0; i < 6; i++) { const p = bounce((now - 0.3 - i * 0.22) / 0.9) * (1 - ease((now - 4.9) / 0.8)); if (p <= 0) continue; const x = 160 + (i - 2.5) * 44 * p, y = 118 - p * (58 + (i % 2) * 20) + Math.sin(t * 2 + i) * 3; g.save(); g.translate(x, y); g.rotate((i - 2.5) * 0.12 * p + Math.sin(t + i) * 0.05); g.fillStyle = i % 3 === 1 ? at(i) : "#fff"; if (i % 3 === 2) { g.beginPath(); g.arc(0, 0, 14 * p, 0, 7); g.fill(); } else box(g, -13 * p, -16 * p, 26 * p, 32 * p, 4); g.fillStyle = "#1f1147"; g.globalAlpha = 0.6; if (i % 3 === 0) [-8, -2, 4].forEach((d, n) => box(g, -8 * p, d * p, (n === 2 ? 9 : 16) * p, 3 * p, 1)); g.restore(); }
    g.fillStyle = at(2); g.beginPath(); g.moveTo(96, 104); g.lineTo(224, 104); g.lineTo(216, 156); g.lineTo(104, 156); g.closePath(); g.fill(); g.fillStyle = "rgb(255 255 255 / .35)"; box(g, 140, 122, 40, 6, 3);
  }
  const KNOWN = { platformer, sites };

  /** Uma cena num canvas. Só anda enquanto se vê, e fica parada para quem não quer movimento. */
  function scene(id) {
    const canvas = Object.assign(document.createElement("canvas"), { className: "scene" }), g = canvas.getContext("2d"), draw = Object.hasOwn(KNOWN, id) ? KNOWN[id] : other;
    canvas.setAttribute("aria-hidden", "true");
    let on = false, start = 0, last = 0, sharp = 1280; // com desenho lento, a cena perde nitidez em vez de prender a página
    const paint = t => { const w = Math.min(sharp, Math.round(canvas.clientWidth * Math.min(devicePixelRatio, 2))); if (!w) return; const h = Math.round(w * 9 / 16); if (canvas.width !== w) { canvas.width = w; canvas.height = h; } g.setTransform(w / 320, 0, 0, w / 320, 0, 0); draw(g, t, id); };
    const run = time => { if (!on || !canvas.isConnected) return; start ||= time;
      if (time - last > 15) { const before = performance.now(); paint(calm.matches ? 5 : (time - start) / 1000 + 1.2); if (performance.now() - before > 10 && sharp > 320) sharp /= 2; last = time; }
      if (!calm.matches) requestAnimationFrame(run); };
    new IntersectionObserver(([e]) => { const seen = e.isIntersecting; if (seen && !on) { on = true; requestAnimationFrame(run); } on = seen; }).observe(canvas);
    return canvas;
  }

  // ---------- papéis a flutuar por trás de tudo ----------
  function papers() {
    const sky = document.createElement("div"); sky.id = "papers"; sky.setAttribute("aria-hidden", "true");
    for (let i = 0; i < 9; i++) sky.append(Object.assign(document.createElement("i"), { className: `p${i % 4}` }));
    document.body.prepend(sky);
    if (!calm.matches && matchMedia("(hover: hover)").matches) addEventListener("pointermove", e => { sky.style.setProperty("--mx", (e.clientX / innerWidth - 0.5).toFixed(3)); sky.style.setProperty("--my", (e.clientY / innerHeight - 0.5).toFixed(3)); }, { passive: true });
  }
  /** Um projeto criado merece festa: papéis de todas as cores saem deste sítio. */
  function party(from) {
    if (calm.matches) return;
    const canvas = Object.assign(document.createElement("canvas"), { id: "party", width: innerWidth, height: innerHeight }), g = canvas.getContext("2d"), r = from.getBoundingClientRect(), bits = Array.from({ length: 90 }, (_, i) => { const a = -Math.PI / 2 + (Math.random() - 0.5) * 2.2, v = 340 + Math.random() * 620; return { x: r.left + r.width / 2, y: r.top + r.height / 2, vx: Math.cos(a) * v, vy: Math.sin(a) * v, turn: Math.random() * 7, spin: (Math.random() - 0.5) * 12, w: 7 + Math.random() * 9, h: 9 + Math.random() * 12, color: PAPER[i % PAPER.length], flip: Math.random() * 7 }; });
    canvas.setAttribute("aria-hidden", "true"); document.body.append(canvas);
    let last = 0, life = 0;
    const run = time => { const d = Math.min(0.033, (time - (last || time)) / 1000); last = time; life += d; g.clearRect(0, 0, canvas.width, canvas.height); for (const b of bits) { b.vy += 900 * d; b.vx *= 1 - 1.4 * d; b.vy *= 1 - 0.9 * d; b.x += b.vx * d; b.y += b.vy * d; b.turn += b.spin * d; b.flip += 9 * d; g.save(); g.translate(b.x, b.y); g.rotate(b.turn); g.scale(1, Math.cos(b.flip)); g.fillStyle = b.color; g.globalAlpha = Math.max(0, Math.min(1, 2.8 - life)); g.fillRect(-b.w / 2, -b.h / 2, b.w, b.h); g.restore(); } life < 2.8 ? requestAnimationFrame(run) : canvas.remove(); };
    requestAnimationFrame(run);
  }
  /** O cartão inclina-se para onde está o rato. */
  function tilt(card) {
    if (calm.matches || !matchMedia("(hover: hover)").matches) return card;
    card.addEventListener("pointermove", e => { const r = card.getBoundingClientRect(); card.style.setProperty("--ry", `${((e.clientX - r.left) / r.width - 0.5) * 7}deg`); card.style.setProperty("--rx", `${(0.5 - (e.clientY - r.top) / r.height) * 7}deg`); });
    card.addEventListener("pointerleave", () => { card.style.removeProperty("--rx"); card.style.removeProperty("--ry"); });
    return card;
  }
  /** Troca de página como quem puxa outra pasta da gaveta. */
  const swap = go => { let done = false; const change = () => { if (!done) { done = true; go(); } }; if (calm.matches || !document.startViewTransition || document.hidden) change(); else { setTimeout(change, 250); /* num computador lento a página não espera pela animação */ const t = document.startViewTransition(change); for (const p of [t.ready, t.finished]) p.catch(() => {}); } }; // trocar depressa de página salta a animação anterior
  papers();
  return { scene, party, tilt, swap };
})();
