"""Authoritative replay of persisted narrative using exactly the UI rule engine."""
import functools,json,shutil,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parent

@functools.lru_cache(maxsize=16)
def _run(base,payload):
    node=shutil.which("node")
    if not node:raise ValueError("Node.js indisponível: nenhuma nova memória será gravada sem validação do replay.")
    try:
        result=subprocess.run([node,str(Path(base)/"replay_server.cjs")],input=payload,text=True,encoding="utf-8",capture_output=True,timeout=12,check=False)
    except (OSError,subprocess.TimeoutExpired) as exc:raise ValueError("Validação do replay indisponível.") from exc
    if result.returncode!=0:raise ValueError("Validação do replay falhou.")
    audit=json.loads(result.stdout)
    if audit.get("status")!="verified":raise ValueError("Diário incompatível com a sequência de acontecimentos.")
    if len(audit["timeline_ids"])!=len(set(audit["timeline_ids"])) or len(audit["reaction_ids"])!=len(set(audit["reaction_ids"])):raise ValueError("Eventos narrativos duplicados.")
    return audit

def verify(raw,view,base=ROOT):
    if raw is None:return {"status":"disabled"}
    # Only data required for deterministic replay, cache key changes with the match inputs.
    f=view["factual"];flow=view["flow"];p=flow["ocr"].get("partial")
    keys=("kind","identity_ok","canonical_validated","state_committed","state_writes","ollama_calls","score","context","report_sha256","mvp")
    partial={k:p.get(k) for k in keys} if p else None
    mkeys=("match_id","round","date","home","away","venue","status","result","mvp","report_sha256","mode")
    def narrow(m):return {k:m[k] for k in mkeys if k in m}
    slim={"career":view["career"],"integrity":view["integrity"],"factual":{"history":[narrow(m) for m in f["history"]],"pending_match":narrow(f["pending_match"]),"next_match":f["next_match"]},
          "flow":{"available_focus":flow["available_focus"],"ocr":{"partial":partial},"continuous":{"matches":[narrow(m) for m in flow.get("continuous",{}).get("matches",[])]}}}
    return _run(str(base),json.dumps({"view":slim,"raw":raw},sort_keys=True,ensure_ascii=False,allow_nan=False))
