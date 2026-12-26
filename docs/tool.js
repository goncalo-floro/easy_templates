"use strict";
// Põe aqui a interface de uma ferramenta: tool.html#dono/repositório@commit
// Só pode ir buscar ficheiros ao repositório dela. Sem sandbox (origin "null"), não corre.
if (origin === "null" && /^#[A-Za-z0-9-]+\/[A-Za-z0-9._-]+@[0-9a-f]{40}$/.test(location.hash)) {
  const root = `https://cdn.jsdelivr.net/gh/${location.hash.slice(1)}/`;
  const policy = `default-src ${root} data: blob:; script-src ${root} 'unsafe-inline' 'wasm-unsafe-eval' blob:; style-src ${root} 'unsafe-inline'; form-action 'none'`;
  fetch(root + "ui/index.html").then(r => { if (!r.ok) throw new Error(r.status); return r.text(); }).then(html => {
    document.open();
    document.write(`<!DOCTYPE html><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="${policy}"><base href="${root}ui/">${html}`);
    document.close();
  }).catch(error => parent.postMessage({ easytp: 1, type: "failed", error: error.message }, "*"));
}
