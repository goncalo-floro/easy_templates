"use strict";
// A ligação ao Easy Templates. Não precisas de mudar nada aqui.
const easytp = (() => {
  const urls = new Map(); // no site, os ficheiros da pessoa vêm logo com o conteúdo
  const keep = (file, blob) => {
    const old = urls.get(file);
    if (old && old.size === blob.size && old.time === blob.lastModified) return;
    if (old) URL.revokeObjectURL(old.url);
    urls.set(file, { url: URL.createObjectURL(blob), size: blob.size, time: blob.lastModified });
  };
  const ready = new Promise(resolve => addEventListener("message", event => {
    if (event.source === parent && event.data?.easytp === 1 && event.data.type === "init") {
      for (const [file, blob] of Object.entries(event.data.files ?? {})) keep(file, blob);
      resolve(event.data);
    }
  }));
  const send = message => parent.postMessage({ easytp: 1, ...message }, "*");
  const waiting = new Map();
  addEventListener("message", event => {
    if (event.source !== parent || event.data?.type !== "reply") return;
    waiting.get(event.data.id)?.(event.data); waiting.delete(event.data.id);
  });
  const ask = message => new Promise(resolve => { const id = Math.random(); waiting.set(id, resolve); send({ ...message, id }); });
  send({ type: "ready" });

  const base64 = blob => new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve({ base64: reader.result.slice(reader.result.indexOf(",") + 1) });
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(blob);
  });

  /** Pede para criar o projeto. A pessoa ainda escolhe o nome e a pasta no Easy Templates. */
  async function create({ base, options = {}, files = {}, name = "" }) {
    const ready = {};
    for (const [path, content] of Object.entries(files)) ready[path] = typeof content === "string" || typeof content?.file === "string" ? content : await base64(content instanceof Blob ? content : new Blob([content]));
    send({ type: "create", base, options, files: ready, name });
  }
  /** Guarda um rascunho (um texto). Da próxima vez que se abrir a ferramenta, vem em (await easytp.ready).draft. */
  const save = draft => send({ type: "save", draft: String(draft) });
  /** Pede ficheiros do computador, por exemplo pick([".png"], true). Vem [{ file, name }]: file é um código que podes guardar, porque o ficheiro fica onde está. */
  const pick = async (accept, multiple = false) => (await ask({ type: "pick", accept, multiple })).files.map(({ file, name, blob }) => { if (blob) keep(file, blob); return { file, name }; });
  /** O endereço de um ficheiro escolhido, para o mostrar ou ler. */
  const url = file => urls.get(file)?.url ?? `../files/${file}`;
  /** Volta a ler os ficheiros, que podem ter mudado ou desaparecido. Depois disto, pede outra vez o url. */
  async function refresh() {
    if (!urls.size) return;
    const { files } = await ask({ type: "refresh", files: [...urls.keys()] });
    for (const file of [...urls.keys()]) files[file] ? keep(file, files[file]) : urls.delete(file);
  }
  /** Ficheiros na mesma pasta de um que já foi escolhido: { caminho: file }. No site vem vazio, porque o browser não deixa. */
  const near = async (file, paths) => (await ask({ type: "near", file, paths })).files;
  return { ready, create, save, pick, url, refresh, near };
})();
