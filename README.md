# Easy Templates

Cria a estrutura de pastas de um projeto a partir de um template, na pasta que escolheres.

![Demonstração: criar um projeto, fazer um template e detetar projetos parecidos](docs/demo.gif)

[Ver em vídeo, com mais qualidade](docs/demo.mp4)

## Começar

Precisas de Python 3.9 ou mais recente. Não há nada para instalar.

```bash
python main.py
```

Se o comando `python` não existir, usa `python3 main.py` (macOS e Linux) ou `py main.py` (Windows).

A app abre no browser e corre só no teu computador.

## O que faz

- **Novo projeto:** escolhes um template, dás nome e descrição, escolhes a pasta de destino e a app cria tudo lá. Nunca escreve por cima de uma pasta que já exista.
- **Template Creator:** montas pastas e ficheiros, com uma descrição para o template e para cada pasta, e conteúdo inicial para os ficheiros.
- **Abrir e fechar pastas:** carrega numa pasta para esconder ou mostrar o que tem dentro. Só muda o que vês, não o template.
- **myTemplates:** os teus templates. Podes usar, editar, duplicar, apagar, exportar e importar.
- **Detetar parecidos:** indicas a pasta onde tens os projetos e a app junta os que têm a mesma organização e propõe um template. Só lê nomes, nunca o conteúdo dos ficheiros.

## Variáveis

Funcionam nos nomes e no conteúdo dos ficheiros: `{{nome}}`, `{{slug}}`, `{{descricao}}`, `{{data}}` e `{{ano}}`.

## Onde ficam os templates

- `templates/`: gerais, iguais para toda a gente.
- `myTemplates/`: os teus, um ficheiro JSON cada. Faz commit para os teres noutro computador.

Quem clonar o repositório recebe também os que estão em `myTemplates/`. Para começar do zero, basta apagar esses ficheiros.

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
