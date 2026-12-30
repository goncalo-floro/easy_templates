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
| `tool.json` | Nome, versão, bases, opções, e o que dá para fazer (`can`) |
| `ui/` | A interface, em HTML, CSS e JavaScript. Se a apagares, aparece um formulário com as opções |
| `bases/simples/` | O projeto já feito, com as pastas que quiseres. É copiado tal e qual |
| `common/` | Opcional. Vai também para o projeto, seja qual for a base |
| `extras/notes/` | Só entra se a opção `notes` estiver ligada. Há uma pasta por cada opção de sim ou não. Numa escolha, é `extras/opção/valor/` |

Podes ter várias bases, por exemplo uma para Godot e outra para Unity, e a pessoa escolhe. Se só houver uma, não se pergunta nada. Para uma base levar coisas diferentes, põe `@base` no fim da pasta: `common@unity/` ou `extras/notes@unity/` entram em vez das normais.

Nos ficheiros de texto podes escrever `{{nome}}`, `{{slug}}`, `{{descricao}}`, `{{data}}`, `{{ano}}` e o nome de qualquer opção, como `{{message}}`.

## A interface

`ui/easytp.js` trata da ligação. Só precisas disto:

```js
const { tool, lang } = await easytp.ready;
easytp.create({
  base: "simples",
  options: { message: "Olá" },
  files: { "notes/first.txt": "...", "images/photo.png": ficheiro }
});
```

Para não se perder o que a pessoa está a fazer, chama `easytp.save(texto)`. Da próxima vez, esse texto vem em `(await easytp.ready).draft`.

Em `files` podes pôr textos, imagens feitas por ti ou `{ file }`.

**Ficheiros da pessoa:** `await easytp.pick([".png"], true)` abre a janela de escolher e devolve `[{ file, name }]`. O `file` é só uma referência: podes guardá-la, mostrar o ficheiro com `easytp.url(file)`, e ele só é copiado quando se cria o projeto. Um ficheiro com o mesmo nome substitui o da base. A interface não tem internet nem `localStorage`, por isso leva tudo o que precisa dentro da pasta. Pode usar também as imagens de `../common/` e `../extras/`.

## Para pessoas e para IA

Uma ferramenta poupa trabalho a uma IA quando ela só tem de escrever o que é diferente. O [Platformer](https://github.com/goncalo-floro/easytp-platformer) faz assim, e podes copiar as ideias:

- **Uma descrição curta:** um ficheiro JSON com o que muda em relação ao exemplo, e um comando que faz o projeto a partir dele, com o mesmo código da interface (`game.mjs` e `RECIPE.md`).
- **Erros claros:** o comando diz onde está o problema e o que se pode usar, para se corrigir sem ler o código.
- **Um `AGENTS.md` em cada projeto criado:** onde se muda cada coisa, o que não é preciso ler, e como se testa.
- **Um teste rápido dentro do projeto:** corre tudo sozinho e acaba em `OK`.
- **Um tutorial curto na interface:** já vem feito, só tens de escrever os passos (vê abaixo).

## A ajuda no terminal

`easytp tools` e `easytp help TOOL_ID` mostram as frases de `can`, no `tool.json`: até 8, curtas.

Se a ferramenta tiver um programa em Node (o `bin` do `package.json`), descreve também os comandos dele. Quem a instala da lista corre-os com `easytp TOOL_ID check`:

```json
"commands": {
  "check": {
    "use": { "pt": "JOGO.json", "en": "GAME.json" },
    "about": { "pt": "Dizer o que está mal", "en": "Say what is wrong" },
    "options": { "--base": { "arg": "web|godot", "about": { "pt": "Em que sai", "en": "What it comes out in" } } },
    "examples": ["check game.json"]
  }
}
```

Para o teu programa mostrar a mesma ajuda, copia o [`cli/help.mjs`](https://github.com/goncalo-floro/easytp-topdown/blob/main/cli/help.mjs) do Top-Down.

## O tutorial da interface

`ui/tutorial.js` já traz tudo: aparece na primeira vez que se abre cada parte, um clique passa à frente, manter o botão de baixo 2 segundos salta tudo, e um interruptor liga-o e desliga-o. Em `ui/app.js` escreves só os passos:

```js
["#message", "A tua mensagem", "Vai para dentro do projeto."]   // onde está a luz, título, texto
```

Poucos passos e frases curtas. Se a interface tiver abas, faz uma lista para cada uma em `steps`, diz em `page` qual está aberta, e chama `Tutorial.visit()` ao mudar. As cores mudam-se com as variáveis do princípio de `ui/tutorial.css`. Se não o quiseres, apaga os dois ficheiros e o `Tutorial.setup`.

## Partilhar

Põe a pasta num repositório público do GitHub. Qualquer pessoa a instala com `easytp install utilizador/repositorio`.

**Versões novas:** muda a `version` no `tool.json` e publica uma release com esse número, por exemplo `v1.1.0`. Quem já tem a ferramenta recebe-a em **Procurar atualizações**. O que estiver no ramo principal e ainda não tiver release não chega a ninguém. Sem nenhuma release, usa-se o ramo principal.

Para aparecer na app, [pede para entrar na lista](https://github.com/goncalo-floro/easy-templates-tools/issues/new?template=ferramenta.yml).
