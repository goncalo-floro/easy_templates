"use strict";
const field = id => document.getElementById(id);

easytp.ready.then(({ tool }) => {
  for (const option of tool.options) {
    if (option.type === "bool") field(option.id).checked = option.default;
    else field(option.id).value = option.default;
  }
});

field("form").addEventListener("submit", event => {
  event.preventDefault();
  const image = field("image").files[0];
  easytp.create({
    engine: "godot",
    options: { message: field("message").value, notes: field("notes").checked },
    files: image ? { "assets/sprites/player.png": image } : {}
  });
});
