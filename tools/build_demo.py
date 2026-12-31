"""Assemble the private mobile demo from shared Central code and fictitious fixtures."""
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def build(output):
    output.mkdir(parents=True, exist_ok=True)
    for folder, names in (
        (ROOT / "demo", ("index.html", "demo.js", "demo.css", "fixtures.js", "stadium.webp")),
        (ROOT / "mlu_central_fluxo/web", ("matchday.js", "matchday.css", "storylets.js", "editorial-estadio.webp", "editorial-imprensa.webp", "editorial-torcida.webp", "editorial-vestiario.webp")),
    ):
        for name in names:
            shutil.copyfile(folder / name, output / name)

if __name__ == "__main__":
    build(Path(sys.argv[1]))
