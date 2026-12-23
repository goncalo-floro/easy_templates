"""Arranque da versão com .exe: o Python embutido corre isolado, por isso a pasta da app é indicada aqui."""
import os
import runpy
import sys

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
runpy.run_path(os.path.join(here, "main.py"), run_name="__main__")
