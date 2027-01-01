# Easy Templates

Cria a estrutura de pastas de um projeto num instante: escolhes um template, dás um nome, e está feito.

### [▶ Experimentar no browser](https://goncalo-floro.github.io/easy_templates/)

![Demonstração: criar um projeto, ver os templates e as ferramentas](demo/demo.gif)

## Escolhe como usar

| | Como |
|---|---|
| **No browser** | [Abre o site](https://goncalo-floro.github.io/easy_templates/). Não instalas nada, e os ficheiros não saem do teu computador |
| **No Windows** | [Descarrega a aplicação](https://github.com/goncalo-floro/easy_templates/releases/latest), extrai o zip e abre o `Easy Templates.exe`. Depois é só carregar em **Procurar atualizações** |
| **No terminal** | Instala o comando `easytp`, aqui em baixo |
| **No Claude** | [Instala o plugin](https://claude.ai/customize/plugins/id/3f172d71-ce53-4c08-87a3-f5f084d9b496%40anthropic-plugin-directory?via=directory) e diz o que queres fazer: o Claude escolhe a ferramenta. Ou junta [só as que quiseres](https://github.com/goncalo-floro/easy-templates-tools#no-claude) |
| **Com Python** | Descarrega o código e corre `python main.py` |

## No terminal

Com Python 3.9 ou mais recente:

```bash
python -m pip install https://github.com/goncalo-floro/easy_templates/archive/refs/heads/main.zip
```

```bash
easytp new                       # pergunta tudo passo a passo
easytp new website "O meu site"  # cria logo, na pasta onde estás
easytp list                      # mostra os templates
easytp tools                     # mostra as ferramentas, o que fazem e em que estado estão
easytp help                      # mostra todos os comandos
```

<details>
<summary><b>Todos os comandos</b></summary>

| Comando | O que faz |
|---|---|
| `new` | Cria um projeto |
| `list`, `show`, `search` | Vê e procura templates |
| `create`, `edit`, `copy`, `delete` | Faz e muda os teus |
| `export`, `import` | Guarda-os em ficheiros, ou vai buscá-los |
| `scan`, `from` | Faz templates a partir de projetos que já tens |
| `tools` | Mostra as ferramentas verificadas, o que cada uma faz, e se está instalada ou tem versão nova. `tools --short` é uma linha por ferramenta |
| `install`, `uninstall` | Instala e remove ferramentas |
| `update` | Atualiza o Easy Templates e as ferramentas. `update platformer` atualiza só essa |
| `new-tool` | Começa uma ferramenta tua |
| `app` | Abre a app no browser |
| `vars`, `version`, `help` | Variáveis, versão e ajuda |

`easytp help new` mostra as opções e exemplos de um comando. `easytp help topdown` faz o mesmo para uma ferramenta.

Se o `pip` recusar instalar (acontece no Linux e no macOS), usa `pipx install` com o mesmo endereço.

</details>

## O que faz

- **Novo projeto:** vês a estrutura antes de a criar. Nunca escreve por cima do que já existe.
- **Template Creator:** montas os teus próprios templates.
- **Detetar parecidos:** junta os projetos que já tens com a mesma organização e propõe um template. Só lê nomes, nunca o conteúdo.

Aparece na tua língua: português, inglês, espanhol, francês ou alemão.

<details>
<summary><b>Ferramentas: projetos já feitos, com interface própria</b></summary>

Uma ferramenta cria um tipo de projeto pronto a usar. Cada uma decide as pastas e o que lá vai dentro. Na app e no terminal, instalam-se. No site, cada uma abre na sua própria página, como o [platformer](https://goncalo-floro.github.io/easytp-platformer/).

```bash
easytp install utilizador/repositorio   # instala do GitHub
easytp platformer                       # abre a interface de uma ferramenta
easytp platformer new "O meu jogo"      # cria sem abrir nada
easytp platformer check recipe.json     # corre um comando da própria ferramenta (precisa do Node)
easytp help platformer                  # tudo o que ela faz
```

- **Ver as que há:** separador **Ferramentas** da app, `easytp tools`, ou a [lista das aceites](https://github.com/goncalo-floro/easy-templates-tools).
- **Fazer uma tua:** `easytp new-tool "Nome"`, ou copia o [modelo](https://github.com/goncalo-floro/easytp-tool-template). Já vem com um exemplo que funciona.
- **Pô-la na lista:** [faz um pedido](https://github.com/goncalo-floro/easy-templates-tools/issues/new?template=ferramenta.yml).

A interface de uma ferramenta corre isolada e não mexe no teu computador. Os comandos dela, como o `check`, não correm isolados: por isso só funcionam nas ferramentas verificadas, cujo código foi visto, e nas que são pastas tuas. Os projetos que ela cria têm código de quem a fez, por isso instala só de quem confias.

</details>

<details>
<summary><b>Preencher nomes e textos sozinho</b></summary>

Estas variáveis funcionam nos nomes e no conteúdo dos ficheiros:

| Escreves | Fica |
|---|---|
| `{{nome}}` | O meu site |
| `{{slug}}` | o-meu-site |
| `{{descricao}}` | A descrição que deste |
| `{{data}}` e `{{ano}}` | A data e o ano de hoje |

</details>

<details>
<summary><b>Onde ficam os teus templates</b></summary>

| Versão | Sítio |
|---|---|
| Site | No teu browser. Exporta-os para os teres noutro lado |
| Aplicação de Windows | `app\myTemplates` |
| `python main.py` | `myTemplates/` |
| `easytp` instalado | `~/.easy-templates/myTemplates`, ou a pasta que puseres em `EASY_TEMPLATES_DIR` |

</details>

<details>
<summary><b>Mexer no código</b></summary>

- `docs/` é o site, `easy_templates/` é a parte em Python e `windows/` é a aplicação de Windows.
- Os templates que vêm incluídos estão em `docs/templates.json` e `templates/`, e as traduções em `docs/lang.js`.
- Testes: `python -m unittest` e, em vários browsers, `python tests/browser.py` (precisa do Playwright).
- Criar o `.exe`: `windows/build.sh saida/`, em Linux, com `gcc-mingw-w64-x86-64`, `zip` e [uv](https://docs.astral.sh/uv/). O GitHub Actions também o cria.
- As visitas ao site são contadas pelo [Abacus](https://abacus.jasoncameron.dev), uma por sessão.

</details>

Licença [MIT](LICENSE).
