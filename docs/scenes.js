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

  // ---------- rabisco: uma caneta desenha, e cada coisa fica rodeada e com nome ----------
  const DRAWN = [ // [cor da volta, x, y, largura, altura, traço]
    ["#ff5c49", 60, 62, 26, 26, Array.from({ length: 22 }, (_, i) => [73 + Math.cos(i * 0.3) * 13, 75 + Math.sin(i * 0.3) * 12])], ["#3b6bff", 104, 96, 78, 18, [[106, 98], [180, 97], [180, 112], [107, 112], [106, 98]]], ["#0c9f6a", 216, 52, 34, 62, [[232, 112], [232, 56], [248, 64], [233, 72]]], ["#a03df0", 40, 126, 240, 26, [[42, 128], [278, 129], [277, 150], [43, 150], [42, 128]]]
  ];
  function scribble(g, t) {
    const now = t % 9, out = ease((now - 8.2) / 0.7); g.fillStyle = "#fcfdff"; g.fillRect(0, 0, 320, 180); g.strokeStyle = "#cfdff2"; g.lineWidth = 0.7; g.beginPath(); for (let x = 8; x < 320; x += 16) { g.moveTo(x, 0); g.lineTo(x, 180); } for (let y = 10; y < 180; y += 16) { g.moveTo(0, y); g.lineTo(320, y); } g.stroke();
    g.strokeStyle = "#f3a09c"; g.lineWidth = 1.2; g.beginPath(); g.moveTo(26, 0); g.lineTo(26, 180); g.stroke();
    g.save(); g.globalAlpha = 1 - out; g.lineCap = g.lineJoin = "round"; let pen = [290, 40];
    const trace = (points, k, color, wide) => { const long = points.slice(1).map((p, i) => Math.hypot(p[0] - points[i][0], p[1] - points[i][1])), all = long.reduce((a, b) => a + b, 0); let left = all * k; g.strokeStyle = color; g.lineWidth = wide; g.beginPath(); g.moveTo(...points[0]); let at = points[0]; for (let i = 0; i < long.length && left > 0; i++) { const f = Math.min(1, left / long[i]); at = [points[i][0] + (points[i + 1][0] - points[i][0]) * f, points[i][1] + (points[i + 1][1] - points[i][1]) * f]; g.lineTo(...at); left -= long[i]; } g.stroke(); return at; };
    DRAWN.forEach(([color, x, y, w, h, line], i) => { const k = Math.min(1, (now - 0.2 - i * 0.7) / 0.62); if (k > 0) { const at = trace(line, k, "#20222e", 2.6); if (k < 1 || i === DRAWN.length - 1) pen = at; } });
    DRAWN.forEach(([color, x, y, w, h], i) => { const k = Math.min(1, (now - 3.4 - i * 0.55) / 0.5); if (k <= 0) return; const ring = Array.from({ length: 72 }, (_, n) => { const a = -2 + n / 71 * 6.7, r = 1 + 0.03 * Math.sin(n * 0.31 + i * 2), edge = v => Math.sign(v) * Math.abs(v) ** (w > h * 2 || h > w * 1.6 ? 0.45 : 1); return [x + w / 2 + edge(Math.cos(a)) * (w / 2 + 9) * r, y + h / 2 + edge(Math.sin(a)) * (h / 2 + 8) * r]; }), at = trace(ring, k, color, 2.4); if (k < 1 || i === DRAWN.length - 1) pen = at;
      if (k === 1) { const p = bounce((now - 3.9 - i * 0.55) / 0.4), wide = [34, 46, 28, 40][i], lx = x + w / 2 - wide / 2, ly = i === 3 ? 158 : y - 22; g.save(); g.translate(lx + wide / 2, ly + 5); g.scale(p, p); g.fillStyle = "#ffe03d"; g.fillRect(-wide / 2 - 4, -6, wide + 8, 13); g.strokeStyle = "#20222e"; g.lineWidth = 1.7; g.beginPath(); for (let n = 0; n <= wide; n += 2) g.lineTo(n - wide / 2, Math.sin(n * 1.15 + i) * 2.6); g.stroke(); g.restore(); } });
    g.save(); g.translate(...pen); g.rotate(0.62); g.fillStyle = "#20222e"; g.beginPath(); g.moveTo(0, 0); g.lineTo(-3.5, -9); g.lineTo(3.5, -9); g.fill(); g.fillStyle = "#2541c4"; g.fillRect(-4.5, -58, 9, 49); g.fillStyle = "#ffffff"; g.fillRect(-4.5, -40, 9, 4); g.fillStyle = "#ff5c49"; g.fillRect(-3, -64, 6, 6); g.restore();
    g.restore();
  }

  // ---------- top-down: um herói dá a volta à aldeia, luta e abre o baú ----------
  const TOWN = ["TTTTTTTTTTTTTTTTTTTTT", "T...HHHH.........T..T", "T...HHHH......wwww..T", "T...hDhh......wwww..T", "T.f..p.....f..wwww..T", "T....p..............T", "T....ppppppppppppp..T", "T..f.p.....f.....p..T", "T....p...........p.fT", "T....ppppppppppppp..T", "T..f................T", "TTTTTTTTTTTTTTTTTTTTT"];
  const WALK = [[5, 4], [5, 6], [17, 6], [17, 9], [5, 9], [5, 4]], FACE = ["..kkkk..", ".krrrrk.", ".krrrrk.", ".kssssk.", "..kssk..", ".kyyyyk.", ".skyyks.", "..b..b.."], TINT = { k: "#2b2238", r: "#b5452c", s: "#ffd9a8", y: "#ffc933", b: "#2b2238" };
  function topdown(g, t) {
    const S = 16, now = t % 12, speed = 3.6; g.save(); g.translate(-8, -6); g.fillStyle = "#7ec850"; g.fillRect(0, 0, 336, 192);
    const tree = (x, y) => { g.fillStyle = "#6b4226"; g.fillRect(x + 6, y + 10, 4, 6); g.fillStyle = "#1f7a3d"; box(g, x, y - 3, 16, 15, 7); g.fillStyle = "#35a552"; box(g, x + 2, y - 2, 10, 8, 4); };
    TOWN.forEach((row, y) => [...row].forEach((c, x) => { const X = x * S, Y = y * S; if (c === "p" || c === "D") { g.fillStyle = "#e3c184"; g.fillRect(X, Y, S, S); g.fillStyle = "#cfa968"; g.fillRect(X + 4 + x % 3 * 3, Y + 5, 3, 2); } else if (c === "w") { g.fillStyle = "#3f9fe0"; g.fillRect(X, Y, S, S); g.fillStyle = "#9bd6fb"; g.fillRect(X + (Math.floor(t * 2) + x * 5 + y * 3) % 12, Y + 7, 4, 1.5); } else if (c === "f") { const n = Math.sin(t * 2 + x) > 0 ? 0 : 1; g.fillStyle = x % 2 ? "#fff" : "#ff8fc7"; g.fillRect(X + 6, Y + 5 + n, 4, 4); g.fillStyle = "#ffc933"; g.fillRect(X + 7, Y + 6 + n, 2, 2); } else if ((x * 7 + y * 5) % 6 === 0) { g.fillStyle = "#68b33f"; g.fillRect(X + 5, Y + 8, 2, 3); g.fillRect(X + 8, Y + 7, 2, 4); } }));
    g.fillStyle = "#f1dfb8"; g.fillRect(64, 44, 64, 20); g.fillStyle = "#c9452f"; g.fillRect(60, 14, 72, 32); g.fillStyle = "#a03322"; [22, 30, 38].forEach(y => g.fillRect(60, y, 72, 2)); g.fillStyle = "#5c3820"; g.fillRect(82, 48, 12, 16); g.fillStyle = "#6fc3ee"; g.fillRect(104, 49, 12, 9);
    // por onde vai: para a lutar no caminho de cima e a abrir o baú no de baixo
    const turn = 3.6, open = 7.95, went = (now < turn ? now : now < turn + 0.9 ? turn : now < open + 0.9 ? now - 0.9 : now < open + 2 ? open : now - 2) * speed; let left = went, hx = WALK[0][0], hy = WALK[0][1], dir = 0;
    for (let i = 1; i < WALK.length && left > 0; i++) { const [a, b] = WALK[i - 1], [c, d] = WALK[i], long = Math.abs(c - a) + Math.abs(d - b), f = Math.min(1, left / long); hx = a + (c - a) * f; hy = b + (d - b) * f; dir = Math.sign(c - a); left -= long; }
    const slime = 5 + turn * speed - 2 + 1.5, hit = now - turn - 0.35;
    [[5, 5.5], [8, 6], [10, 6], [17, 7.5], [15, 9], [13, 9]].forEach(([x, y], i) => { let away = 0, l = went; for (let n = 1; n < WALK.length; n++) { const [a, b] = WALK[n - 1], [c, d] = WALK[n], long = Math.abs(c - a) + Math.abs(d - b), on = (c === a ? x === a : y === b) && (x - a) * (x - c) <= 0 && (y - b) * (y - d) <= 0; if (on) { away = l - Math.abs(x - a) - Math.abs(y - b); break; } l -= long; } if (away > -0.4) return; const w = Math.abs(Math.cos(t * 4 + i)) * 4 + 1; g.fillStyle = "#b8620a"; box(g, x * S + 8 - w - 1, y * S + 2, w * 2 + 2, 12, 5); g.fillStyle = "#ffd23f"; box(g, x * S + 8 - w, y * S + 3, w * 2, 10, 5); });
    if (hit < 0) { const j = Math.abs(Math.sin(t * 5)) * 3; g.fillStyle = "#5b3df5"; box(g, slime * S + 1, 98 - j, 14, 12 + j, 6); g.fillStyle = "#fff"; g.fillRect(slime * S + 4, 102 - j, 3, 4); g.fillRect(slime * S + 9, 102 - j, 3, 4); } else if (hit < 0.45) { g.fillStyle = `rgb(255 255 255 / ${1 - hit / 0.45})`; for (let i = 0; i < 8; i++) g.fillRect(slime * S + 7 + Math.cos(i * 0.8) * hit * 50, 103 + Math.sin(i * 0.8) * hit * 50, 3, 3); }
    const lid = ease((now - open - 1.1) / 0.3), cx = 8 * S, cy = 8 * S - 3; g.fillStyle = "#7a4a22"; box(g, cx, cy + 4, 16, 11, 2); g.fillStyle = "#a8682f"; box(g, cx, cy - lid * 4, 16, 6, 2); g.fillStyle = "#ffc933"; g.fillRect(cx + 7, cy + 4, 3, 4);
    if (lid > 0) { const up = bounce((now - open - 1.2) / 0.5); if (now < open + 2.4) { g.save(); g.translate(cx + 8, cy - 6 - up * 8); g.scale(up, up); g.fillStyle = "#ff8fc7"; g.beginPath(); g.moveTo(0, -7); g.lineTo(6, 0); g.lineTo(0, 7); g.lineTo(-6, 0); g.fill(); g.restore(); } }
    const still = now >= turn && now < turn + 0.9 || now >= open + 0.9 && now < open + 2 || went >= 35, step = still ? 0 : Math.floor(t * 9) % 2, px = hx * S, py = hy * S - 4 - step; g.fillStyle = "rgb(20 40 20 / .25)"; box(g, px + 2, hy * S + 11, 12, 4, 2);
    FACE.forEach((row, y) => [...row].forEach((c, x) => { if (c === ".") return; g.fillStyle = TINT[y === 3 && (x === 3 + dir || x === 4 + dir + (dir ? 0 : 0)) ? "k" : c]; g.fillRect(px + x * 2, py + y * 2.2, 2.1, 2.3); }));
    const cut = (now - turn - 0.2) / 0.3; if (cut > 0 && cut < 1) { g.strokeStyle = `rgb(255 255 255 / ${1 - cut * 0.6})`; g.lineWidth = 3; g.beginPath(); g.arc(px + 12, py + 9, 15, -1.3, -1.3 + cut * 2.6); g.stroke(); }
    TOWN.forEach((row, y) => [...row].forEach((c, x) => c === "T" && tree(x * S, y * S))); g.restore();
  }

  // ---------- novela: duas pessoas, uma fala e uma escolha que muda o sítio ----------
  function novel(g, t) {
    const now = t % 11, second = now > 5.6, slide = second ? ease((now - 5.6) / 0.6) : 0, sky = g.createLinearGradient(0, 0, 0, 180); (second ? ["#141a46", "#3d3a86", "#8a5fb0"] : ["#5a4a8f", "#e27a76", "#ffcf87"]).forEach((c, i) => sky.addColorStop(i / 2, c)); g.fillStyle = sky; g.fillRect(0, 0, 320, 180);
    if (second) { g.fillStyle = "#fff"; for (let i = 0; i < 26; i++) { g.globalAlpha = 0.45 + 0.4 * Math.sin(t * 2 + i); g.fillRect((i * 67) % 320, (i * 41) % 84, 1.6, 1.6); } g.globalAlpha = 1; g.fillStyle = "#fdf6d8"; g.beginPath(); g.arc(252, 36, 13, 0, 7); g.fill(); g.fillStyle = "#1d1b47"; [[0, 70], [44, 92], [84, 60], [132, 86], [176, 68], [226, 94], [272, 74]].forEach(([x, h], n) => { g.fillRect(x, 180 - h - 34, 46, h + 34); for (let i = 0; i < 9; i++) if ((i * 5 + n * 3) % 4 === 0) { g.fillStyle = "#ffc933"; g.fillRect(x + 7 + (i % 3) * 13, 180 - h - 24 + Math.floor(i / 3) * 15, 5, 7); g.fillStyle = "#1d1b47"; } }); }
    else { g.fillStyle = "#fff3c4"; g.beginPath(); g.arc(160, 94, 24, 0, 7); g.fill(); g.fillStyle = "#4b5fa8"; g.fillRect(0, 96, 320, 30); g.fillStyle = "rgb(255 255 255 / .5)"; for (let i = 0; i < 7; i++) g.fillRect(((i * 53 + t * 9) % 350) - 20, 102 + (i * 7) % 20, 16, 1.4); g.fillStyle = "#e9bd7c"; g.fillRect(0, 124, 320, 56); }
    const person = (x, hair, top, talks, long, glad) => { const y = 62 + Math.sin(t * 1.8 + x) * 0.8; g.save(); g.translate(x, y); g.globalAlpha = 1; g.fillStyle = hair; if (long) box(g, -21, -18, 42, 62, 16); g.fillStyle = top; box(g, -27, 34, 54, 90, 18); g.fillStyle = "#f4cdb0"; box(g, -6, 20, 12, 20, 4); box(g, -16, -14, 32, 40, 15); g.fillStyle = hair; g.beginPath(); g.ellipse(0, -11, 19, 12, 0, Math.PI, 0); g.fill(); box(g, -19, -13, 38, 8, 4); const shut = (t + x) % 3.4 < 0.13; g.fillStyle = "#2a1a5e"; [-7, 7].forEach(e => box(g, e - 2, shut ? 7 : 3, 4, shut ? 1.4 : 7, 2)); g.strokeStyle = "#a8434d"; g.lineWidth = 1.8; g.lineCap = "round"; g.beginPath(); if (talks && Math.sin(t * 16) > 0) { g.fillStyle = "#a8434d"; g.ellipse(0, 17, 3, 2.6, 0, 0, 7); g.fill(); } else { g.arc(0, glad ? 13 : 16, 4.5, 0.4, Math.PI - 0.4); g.stroke(); } g.restore(); };
    const choosing = !second && now > 2.7, talk = second ? (now - 6.3) / 1.5 : now / 1.8, color = second ? "#4aa8ff" : "#ff8fc7"; person(62 + slide * 42, "#6b3a2e", "#c2415b", !second && talk < 1, true, second); person(258 - slide * 42, "#2b2f4f", "#2f8f7d", second && talk > 0 && talk < 1, false, second);
    if (choosing) [0, 1].forEach(i => { const p = bounce((now - 2.9 - i * 0.15) / 0.5); if (p <= 0) return; const on = i === 1 && now > 4.2, press = on && now > 5.1 ? 0.96 : 1; g.save(); g.translate(160, 48 + i * 32); g.scale(p * press, p * press); g.fillStyle = on ? "#ffc933" : "#fff"; box(g, -60, -12, 120, 24, 7); g.fillStyle = "#1f1147"; g.globalAlpha = 0.75; box(g, -46, -2.5, i ? 66 : 86, 5, 2.5); g.restore(); });
    g.fillStyle = "rgb(27 21 48 / .92)"; box(g, 14, 128, 292, 44, 8); g.fillStyle = color; box(g, 24, 120, 50, 15, 5); g.fillStyle = "#1f1147"; box(g, 32, 125.5, 30, 4, 2); g.fillStyle = "#fff"; let left = Math.max(0, Math.min(1, talk)) * 400; for (const [y, w] of [[143, 250], [156, 150]]) { const long = Math.min(w, left); if (long > 3) box(g, 28, y, long, 5, 2.5); left -= w; }
  }

  // ---------- qualquer outra: uma pasta de onde sai um projeto ----------
  function other(g, t, id) {
    const seed = [...id].reduce((s, c) => (s * 31 + c.charCodeAt(0)) % 9973, 7), at = n => PAPER[(seed + n) % PAPER.length], sky = g.createLinearGradient(0, 0, 320, 180); sky.addColorStop(0, mix(at(0), "#1f1147", 0.35)); sky.addColorStop(1, at(1)); g.fillStyle = sky; g.fillRect(0, 0, 320, 180);
    const now = t % 6;
    g.fillStyle = mix(at(2), "#1f1147", 0.3); box(g, 104, 84, 112, 72, 8); box(g, 104, 76, 44, 20, 6);
    for (let i = 0; i < 6; i++) { const p = bounce((now - 0.3 - i * 0.22) / 0.9) * (1 - ease((now - 4.9) / 0.8)); if (p <= 0) continue; const x = 160 + (i - 2.5) * 44 * p, y = 118 - p * (58 + (i % 2) * 20) + Math.sin(t * 2 + i) * 3; g.save(); g.translate(x, y); g.rotate((i - 2.5) * 0.12 * p + Math.sin(t + i) * 0.05); g.fillStyle = i % 3 === 1 ? at(i) : "#fff"; if (i % 3 === 2) { g.beginPath(); g.arc(0, 0, 14 * p, 0, 7); g.fill(); } else box(g, -13 * p, -16 * p, 26 * p, 32 * p, 4); g.fillStyle = "#1f1147"; g.globalAlpha = 0.6; if (i % 3 === 0) [-8, -2, 4].forEach((d, n) => box(g, -8 * p, d * p, (n === 2 ? 9 : 16) * p, 3 * p, 1)); g.restore(); }
    g.fillStyle = at(2); g.beginPath(); g.moveTo(96, 104); g.lineTo(224, 104); g.lineTo(216, 156); g.lineTo(104, 156); g.closePath(); g.fill(); g.fillStyle = "rgb(255 255 255 / .35)"; box(g, 140, 122, 40, 6, 3);
  }
  const KNOWN = { platformer, sites, scribble, topdown, novel };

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
  /** Troca de página como quem puxa outra pasta da gaveta. (As View Transitions do browser faziam o Safari fechar a página.) */
  let turning = 0;
  const swap = go => { const main = document.querySelector("main"); clearTimeout(turning); main.classList.remove("turn"); void main.offsetWidth; main.classList.add("turn"); turning = setTimeout(() => main.classList.remove("turn"), 900); go(); };
  papers();
  return { scene, party, tilt, swap };
})();
