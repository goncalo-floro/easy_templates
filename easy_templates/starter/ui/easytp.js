"use strict";
// A ligação ao Easy Templates. Não precisas de mudar nada aqui.
const easytp = (() => {
  const ready = new Promise(resolve => addEventListener("message", event => {
    if (event.source === parent && event.data?.easytp === 1 && event.data.type === "init") resolve(event.data);
  }));
  const send = message => parent.postMessage({ easytp: 1, ...message }, "*");
  send({ type: "ready" });

  const base64 = blob => new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve({ base64: reader.result.slice(reader.result.indexOf(",") + 1) });
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(blob);
  });

  /** Pede para criar o projeto. A pessoa ainda escolhe o nome e a pasta no Easy Templates. */
  async function create({ engine, options = {}, files = {}, name = "" }) {
    const ready = {};
    for (const [path, content] of Object.entries(files)) ready[path] = typeof content === "string" ? content : await base64(content instanceof Blob ? content : new Blob([content]));
    send({ type: "create", engine, options, files: ready, name });
  }
  return { ready, create };
})();
