# Easy Templates

Cria a estrutura de pastas de um projeto a partir de um template, na pasta que escolheres.

**Experimenta em https://goncalo-floro.github.io/easy_templates/**, sem instalar nada.

![Demonstração: criar um projeto, fazer um template e detetar projetos parecidos](demo/demo.gif)

[Ver em vídeo, com mais qualidade](demo/demo.mp4)

## Formas de usar

**No browser, sem instalar nada.** O [site](https://goncalo-floro.github.io/easy_templates/) corre todo no browser: as tuas pastas, projetos e templates não saem do teu computador.

- **Chrome e Edge no computador:** escolhes a pasta, autorizas, e os projetos são criados lá.
- **Outros browsers:** o projeto vem num `.zip`.
- Os teus templates ficam guardados no browser. Podes exportá-los e importá-los.

O contador de visitas usa o [Abacus](https://abacus.jasoncameron.dev), um serviço externo gratuito. Conta uma visita por sessão e não recebe nada do que fazes no site.

Os ficheiros do site estão em `docs/`. O GitHub Pages publica-os a partir do branch `main`.

**No computador, com Python.** Funciona com qualquer browser, guarda os templates em ficheiros e pode iniciar o repositório Git.

**Como aplicação de Windows.** Descarrega `easy_templates-1.0.0-windows.zip` nas [releases](https://github.com/goncalo-floro/easy_templates/releases), extrai-o e abre o `Easy Templates.exe`. Tem a sua própria janela, não abre nenhum browser e não precisa de Python instalado. Os templates ficam em `app/myTemplates`.

## Começar com Python

Precisas de Python 3.9 ou mais recente. Não há nada para instalar.

```bash
python main.py
```

Se o comando `python` não existir, usa `python3 main.py` (macOS e Linux) ou `py main.py` (Windows).

A app abre no browser e corre só no teu computador.

## No terminal, com o comando `easytp`

Faz tudo o que a app faz, sem abrir nada. Precisas de Python 3.9 ou mais recente:

```bash
python -m pip install https://github.com/goncalo-floro/easy_templates/archive/refs/heads/main.zip
```

No Linux e no macOS, se o `pip` recusar, usa o [pipx](https://pipx.pypa.io): `pipx install` com o mesmo endereço. Sem instalar, na pasta do repositório: `python -m easy_templates` em vez de `easytp`.

```bash
easytp new                               # pergunta tudo passo a passo
easytp new website "O meu site" --git    # cria logo, na pasta onde estás
easytp help                              # mostra todos os comandos
easytp help new                          # opções e exemplos de um comando
```

| Comando | O que faz |
|---|---|
| `new [TEMPLATE] [NOME]` | Cria um projeto. `--in`, `--desc`, `--git`, `--no-gitkeep`, `--open`, `--dry-run` |
| `list`, `show`, `search` | Vê os templates, a estrutura de um, ou procura |
| `create`, `edit` | Template Creator no terminal, com perguntas ou só com opções (`--add src/`) |
| `copy`, `delete`, `export`, `import` | Gere os teus templates |
| `scan PASTA` | Junta projetos parecidos e propõe templates |
| `from PASTA` | Faz um template a partir de um projeto |
| `app` | Abre a app no browser |
| `vars`, `version`, `help` | Variáveis, versão e ajuda |

Fala português ou inglês, conforme o computador. Para escolher: `EASY_TEMPLATES_LANG=pt`.

Instalado, os teus templates ficam em `~/.easy-templates/myTemplates`. Para usar os de outra pasta, como a deste repositório, põe o caminho em `EASY_TEMPLATES_DIR`.

## Línguas

O site e a app aparecem na língua do browser: português, inglês, espanhol, francês ou alemão. Também se pode escolher no topo. Noutras línguas aparecem em inglês e, no Chrome e no Edge do computador, são traduzidos pelo próprio browser. As traduções estão em `docs/lang.js`.

## O que faz

- **Novo projeto:** escolhes um template, dás nome e descrição, escolhes a pasta de destino e a app cria tudo lá. Nunca escreve por cima de uma pasta que já exista.
- **Template Creator:** montas pastas e ficheiros, com uma descrição para o template e para cada pasta, e conteúdo inicial para os ficheiros.
- **Abrir e fechar pastas:** carrega numa pasta para esconder ou mostrar o que tem dentro. Só muda o que vês, não o template.
- **myTemplates:** os teus templates. Podes usar, editar, duplicar, apagar, exportar e importar.
- **Detetar parecidos:** indicas a pasta onde tens os projetos e a app junta os que têm a mesma organização e propõe um template. Só lê nomes, nunca o conteúdo dos ficheiros.

## Variáveis

Funcionam nos nomes e no conteúdo dos ficheiros: `{{nome}}`, `{{slug}}`, `{{descricao}}`, `{{data}}` e `{{ano}}`.

## Onde ficam os templates

- `docs/templates.json`: os que aparecem no site. É uma lista à parte: o que guardares em `myTemplates/` não vai para lá.
- `templates/`: gerais da versão Python, iguais para toda a gente.
- `myTemplates/`: os teus, um ficheiro JSON cada. Faz commit para os teres noutro computador.

Quem clonar o repositório recebe também os que estão em `myTemplates/`. Para começar do zero, basta apagar esses ficheiros.

## Criar o `.exe`

`windows/build.sh saida/` cria o zip de Windows a partir de Linux. Precisa do `gcc-mingw-w64-x86-64`, do `zip` e do [uv](https://docs.astral.sh/uv/).

## Testes

```bash
python -m unittest
```

Há também um teste que usa a app em Chrome, Firefox e Safari (WebKit), em janelas de vários tamanhos:

```bash
python -m pip install playwright
python -m playwright install
python tests/browser.py
```

Com o GitHub Actions ativo na conta, `.github/workflows/testes.yml` corre os dois em Windows, macOS e Linux.

## Licença

[MIT](LICENSE).
