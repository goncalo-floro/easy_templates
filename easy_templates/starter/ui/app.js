"use strict";
const field = id => document.getElementById(id);

easytp.ready.then(({ tool, lang, draft }) => {
  for (const option of tool.options) {
    if (option.type === "bool") field(option.id).checked = option.default;
    else field(option.id).value = option.default;
  }
  // O tutorial: onde está a luz, um título e uma frase. Com várias abas, uma lista para cada, e Tutorial.visit() ao mudar de aba.
  Tutorial.setup({
    button: field("tutorial"), lang,
    steps: () => ({
      start: [
        ["#message", "A tua mensagem", "Vai para dentro do projeto."],
        ["#image-field", "Uma imagem", "É só uma referência: copia-se quando crias o projeto."],
        ["#create", "Criar o projeto", "A seguir escolhes o nome e a pasta."]
      ]
    }),
    seen: draft ? JSON.parse(draft).seen : [], save: seen => easytp.save(JSON.stringify({ seen }))
  });
});

let image = null;
field("image").addEventListener("click", async () => {
  [image = image] = await easytp.pick([".png"]);
  if (image) field("image-name").textContent = image.name;
});

field("form").addEventListener("submit", event => {
  event.preventDefault();
  easytp.create({
    base: "simples",
    options: { message: field("message").value, notes: field("notes").checked },
    files: image ? { "images/photo.png": { file: image.file } } : {}
  });
});
