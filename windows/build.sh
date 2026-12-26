#!/bin/sh
# Cria o zip com o Easy Templates.exe, a partir de Linux.
# Precisa de: gcc-mingw-w64-x86-64, zip e uv (que descarrega o Python para Windows).
# Uso: windows/build.sh PASTA_DE_SAIDA
set -eu
PYTHON=3.12
root=$(cd "$(dirname "$0")/.." && pwd)
VERSION=$(sed -n 's/__version__ = "\(.*\)"/\1/p' "$root/easy_templates/__init__.py")
out=$(mkdir -p "$1" && cd "$1" && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
name="Easy Templates"  # sem a versão, porque a app atualiza-se na mesma pasta
dir="$work/$name"
mkdir -p "$dir/app"

# Lançador
cd "$root/windows"
x86_64-w64-mingw32-windres launcher.rc -O coff -o "$work/launcher.res"
x86_64-w64-mingw32-gcc -O2 -Wall -municode -mwindows -static -s launcher.c "$work/launcher.res" -o "$dir/Easy Templates.exe"

# Python, sem o que a app não usa
uv python install --no-bin --install-dir "$work/py" "cpython-$PYTHON-windows-x86_64-none"
mv "$work"/py/cpython-$PYTHON.*-windows-x86_64-none "$dir/python"
cd "$dir/python"
rm -rf include libs tcl Scripts Lib/test Lib/idlelib Lib/tkinter Lib/turtledemo Lib/ensurepip Lib/lib2to3 Lib/pydoc_data Lib/site-packages/* BUILD
rm -f DLLs/_tkinter.pyd DLLs/tcl*.dll DLLs/tk*.dll DLLs/_test*.pyd DLLs/_ctypes_test.pyd DLLs/*sqlite3* DLLs/_sqlite3.pyd
uv pip install --quiet --target Lib/site-packages --python-platform x86_64-pc-windows-msvc --python-version $PYTHON \
  --only-binary :all: --no-binary proxy-tools -r "$root/windows/requirements.txt"
rm -rf Lib/site-packages/bin Lib/site-packages/webview/lib/*.jar  # as pastas em lib/runtimes têm de ficar todas: o pywebview procura-as
rm -f python.exe pythonw.exe
find . -name '*.pdb' -delete
find . -name __pycache__ -type d -prune -exec rm -rf {} +

# Aplicação
cd "$root"
cp -r easy_templates docs templates myTemplates LICENSE windows/iniciar.py "$dir/app/"
find "$dir/app" -name __pycache__ -type d -prune -exec rm -rf {} +
sed 's/$/\r/' windows/LEIA-ME.txt > "$dir/LEIA-ME.txt"

rm -f "$out/easy_templates-$VERSION-windows.zip"
cd "$work" && zip -qr9 "$out/easy_templates-$VERSION-windows.zip" "$name"
ls -l "$out/easy_templates-$VERSION-windows.zip"
