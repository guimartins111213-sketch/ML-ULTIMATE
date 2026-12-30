"""Exercise the real updater with a complete, pinned previous Central directory.

Usage: python tools/test_atualizacao_incremental.py PATH_TO_PREVIOUS_CENTRAL
Uses disposable copies only; no OCR or Ollama calls.
"""
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UPDATER = ROOT / "tools/atualizar_lab.py"

def fingerprint(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def files_match(target, manifest):
    assert json.loads((target / "MANIFEST.json").read_text(encoding="utf8")) == manifest
    for name, digest in manifest["files"].items():
        assert fingerprint(target / name) == digest, name

def run(previous):
    old = json.loads((previous / "MANIFEST.json").read_text(encoding="utf8"))
    new = json.loads((ROOT / "mlu_central_fluxo/MANIFEST.json").read_text(encoding="utf8"))
    with tempfile.TemporaryDirectory(prefix="mlu_upgrade_test_") as tmp:
        lab = Path(tmp)
        target = lab / "mlu_central_fluxo"
        shutil.copytree(previous, target, ignore=shutil.ignore_patterns("__pycache__"))
        files_match(target, old)
        sandbox = lab / "sandbox_studio_v2/r15"
        sandbox.mkdir(parents=True)
        for src, dest in (
            ("reference_state.json", lab / "career_state.json"),
            ("reference_state.json", sandbox / "career_state.json"),
            ("r15_draft.json", sandbox / "r15_studio_v2_draft.json"),
        ):
            shutil.copyfile(target / "data" / src, dest)
        diary = lab / "mlu_sandbox_narrativa/diario_c_v2.json"
        diary.parent.mkdir()
        diary.write_bytes(b'{"test_only":"preserve bytes"}')
        legacy = target / ".ciclo_rollback.json"
        legacy.write_bytes(b'{"test_only":"previous backup"}')
        extra_diaries = [diary.parent / name for name in ("agenda_v1.json","mercado_v1.json","elenco_v1.json","acompanhamento_v1.json")]
        for d in extra_diaries:
            d.write_text(json.dumps({"test_only":d.name}),encoding="utf8")
        protected = {p:fingerprint(p) for p in (
            diary, *extra_diaries, legacy, lab / "career_state.json", sandbox / "career_state.json",
            sandbox / "r15_studio_v2_draft.json")}
        def invoke(*args, expected=0):
            result = subprocess.run([sys.executable, "-B", str(UPDATER), str(lab), *args],
                                    text=True, capture_output=True, encoding="utf8")
            assert result.returncode == expected, result.stdout + result.stderr
            assert all(fingerprint(p) == h for p, h in protected.items())
            return result.stdout
        assert "CICLO OK" in invoke()
        files_match(target, new)
        assert "CICLO JA ATUALIZADO" in invoke()
        assert "ROLLBACK OK" in invoke("--rollback")
        files_match(target, old)
        assert all(not (target / p).exists() for p in new["files"].keys()-old["files"].keys())
        # A second update proves rollback did not leave locks or conflicting backups.
        assert "CICLO OK" in invoke()
        files_match(target, new)
        (target / "web/app.js").write_bytes(b"TEST_ONLY: altered code")
        assert "BLOQUEADO" in invoke("--rollback", expected=2)
        assert (target / "web/app.js").read_bytes() == b"TEST_ONLY: altered code"
        print("ATUALIZAÇÃO INCREMENTAL OK | instalação, repetição, rollback, reinstalação e recusa de alteração | dados preservados")

if __name__ == "__main__":
    run(Path(sys.argv[1]).absolute())
