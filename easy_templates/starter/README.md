# TOOL_NAME

Uma ferramenta para o [Easy Templates](https://github.com/goncalo-floro/easy_templates).

**Copiaste o modelo no GitHub?** Muda primeiro o `id` e o `name` no `tool.json`. O `id` é o nome do comando.

## Experimentar enquanto a fazes

Nesta pasta:

```bash
easytp install .           # liga esta pasta: as mudanças veem-se logo
easytp TOOL_ID               # abre a interface
easytp TOOL_ID new "Teste"   # cria um projeto sem interface
```

## O que há aqui

| Pasta | Para que serve |
|---|---|
| `tool.json` | Nome, versão, motores e opções |
| `ui/` | A interface, em HTML, CSS e JavaScript. Se a apagares, aparece um formulário com as opções |
| `engines/godot/` | O projeto já feito. É copiado tal e qual |
| `assets/` | Imagens, sons e letras. Vão para `assets/` do projeto |
| `extras/notes/` | Só entra se a opção `notes` estiver ligada. Há uma pasta por cada opção de sim ou não |

Nos ficheiros de texto podes escrever `{{nome}}`, `{{slug}}`, `{{descricao}}`, `{{data}}`, `{{ano}}` e o nome de qualquer opção, como `{{message}}`.

## A interface

`ui/easytp.js` trata da ligação. Só precisas disto:

```js
const { tool, lang } = await easytp.ready;
easytp.create({
  engine: "godot",
  options: { message: "Olá" },
  files: { "src/levels/1.json": "...", "assets/sprites/player.png": ficheiro }
});
```

Em `files` podes pôr textos ou ficheiros escolhidos pela pessoa, e só em `src/` e `assets/`. Um ficheiro com o mesmo nome substitui o do motor. A interface não tem internet nem `localStorage`, por isso leva tudo o que precisa dentro da pasta. Pode usar também as imagens de `../assets/`.

## Partilhar

Põe a pasta num repositório público do GitHub. Qualquer pessoa a instala com `easytp install utilizador/repositorio`.

Para aparecer na app, [pede para entrar na lista](https://github.com/goncalo-floro/easy-templates-tools/issues/new?template=ferramenta.yml).
