"""Seleciona a instalação existente, verifica a atualização e abre a Central."""
import os
from pathlib import Path
import subprocess
import sys


def iniciar(raiz):
    raiz = Path(raiz).absolute()
    central = raiz / "mlu_central_fluxo" / "central.py"
    if not central.is_file() or not (raiz / "career_state.json").is_file():
        print("Selecione a pasta do laboratório que contém career_state.json e mlu_central_fluxo.")
        return 2
    python = raiz / ".venv" / "Scripts" / "python.exe"
    interpretador = str(python) if python.is_file() else sys.executable
    ambiente = {**os.environ, "PYTHONUTF8": "1", "PYTHONPATH": "", "PYTHONHOME": ""}
    atualizador = Path(__file__).with_name("atualizar_lab.py")
    try:
        resultado = subprocess.run([interpretador, "-B", str(atualizador), str(raiz)], env=ambiente)
        if resultado.returncode:
            print("Atualização interrompida. Não copie arquivos manualmente; confira a mensagem acima.")
            return resultado.returncode
        return subprocess.run([interpretador, "-B", str(central), "--open"], cwd=central.parent, env=ambiente).returncode
    except OSError as exc:
        print("Não foi possível iniciar o Python do laboratório. Repare a .venv existente:", exc)
        return 2


def main():
    if len(sys.argv)==2:
        return iniciar(sys.argv[1])
    if len(sys.argv)>2:
        print("Informe apenas a pasta do laboratório.")
        return 2
    from tkinter import Tk, filedialog, TclError
    try:
        janela = Tk()
    except TclError:
        print("Seletor de pastas indisponível. Arraste a pasta do laboratório para ATUALIZAR_E_ABRIR.cmd.")
        return 2
    janela.withdraw()
    try:
        raiz = filedialog.askdirectory(title="Selecione a raiz do laboratório MLU", mustexist=True)
    finally:
        janela.destroy()
    return iniciar(raiz) if raiz else 0


if __name__ == "__main__":
    sys.exit(main())
