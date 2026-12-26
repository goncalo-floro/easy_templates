"use strict";
const field = id => document.getElementById(id);

easytp.ready.then(({ tool }) => {
  for (const option of tool.options) {
    if (option.type === "bool") field(option.id).checked = option.default;
    else field(option.id).value = option.default;
  }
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
