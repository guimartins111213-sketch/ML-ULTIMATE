"""Read-only environment checks. Never start OCR, download or generate text."""
import importlib.util
import json
import shutil
import subprocess
import sys
from http.client import HTTPConnection, HTTPException

PACKAGES = ("rapidocr_onnxruntime", "onnxruntime", "cv2", "numpy")
MODEL = "qwen3:8b"

def discover():
    missing = [name for name in PACKAGES if importlib.util.find_spec(name) is None]
    return {"python": sys.version.split()[0], "executable": sys.executable,
            "node": bool(shutil.which("node")), "ocr_missing": missing}

def ocr_import_check():
    """Detect native DLL/import failures without reading images or creating sessions."""
    try:
        result = subprocess.run(
            [sys.executable, "-B", "-c", "import rapidocr_onnxruntime, onnxruntime, cv2, numpy"],
            capture_output=True, timeout=30, check=False)
        return result.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False

def model_status():
    """Optional explicit diagnostic: loopback metadata GET only, no model load."""
    connection = HTTPConnection("127.0.0.1", 11434, timeout=3)
    try:
        connection.request("GET", "/api/tags")
        response = connection.getresponse()
        if response.status != 200:
            return "unavailable"
        raw = response.read(1_000_001)
        if len(raw) > 1_000_000:
            return "unavailable"
        models = json.loads(raw)["models"]
        if not isinstance(models, list) or not all(isinstance(m, dict) for m in models):
            return "unavailable"
        return "present" if any(m.get("name") == MODEL or m.get("model") == MODEL for m in models) else "missing"
    except (OSError, HTTPException, ValueError, KeyError, TypeError):
        return "unavailable"
    finally:
        connection.close()

def report(*, detailed=False, check_ocr=True):
    state = discover()
    print("PYTHON:", state["python"], "|", state["executable"])
    issues = []
    if not state["node"]:
        issues.append("Node.js ausente no PATH. Instale/repare Node.js LTS e reabra a Central.")
    else:
        print("NODE: localizado")
    if check_ocr:
        if state["ocr_missing"]:
            issues.append("OCR: faltam " + ", ".join(state["ocr_missing"]) +
                          ". Use o Python da .venv original do laboratório; não reinstale o motor.")
        elif detailed and not ocr_import_check():
            issues.append("OCR: pacotes presentes, mas falha de importação/DLL. Repare a .venv original; as capturas permanecem salvas.")
        else:
            print("OCR:", "imports carregados; leitura real ainda não testada" if detailed else "pacotes localizados")
    if detailed:
        status = model_status()
        if status == "present":
            print("QWEN: qwen3:8b disponível na lista local (sem inferência).")
        elif status == "missing":
            print("QWEN OPCIONAL: qwen3:8b não listado. Confira os modelos no Ollama; use a narrativa local por enquanto.")
        else:
            print("QWEN OPCIONAL: serviço local indisponível. Abra o Ollama se desejar; a narrativa local funciona sem ele.")
    return issues
