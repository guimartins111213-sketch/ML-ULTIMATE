"""Diário narrativo opt-in e isolado. Nunca é fonte de fatos da carreira."""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import tempfile
import threading
import server_replay

# Keep V2 unchanged on disk; size budget protects the local HTTP/read boundary.
# References and records are limited by the actual career, not a fixed match count.
LIMIT = 8_000_000
ENVELOPE_LIMIT = 64_000_000
FOLDER = "mlu_sandbox_narrativa"
FILE = "diario_c_v2.json"
LOCK = threading.RLock()
class Conflict(ValueError): pass

def require(cond, message):
    if not cond: raise ValueError(message)

def strict_json(value):
    def pairs(items):
        out = {}
        for k,v in items:
            require(k not in out,"Chave repetida no diário.")
            out[k]=v
        return out
    return json.loads(value,object_pairs_hook=pairs,parse_constant=lambda x: (_ for _ in ()).throw(ValueError("Número inválido.")))

def safe_dir(path):
    for p in reversed((path,*path.parents)):
        s=p.lstat()
        require(stat.S_ISDIR(s.st_mode) and not stat.S_ISLNK(s.st_mode) and not getattr(s,"st_file_attributes",0)&0x400,"Pasta do diário insegura.")
def read_file(path,limit=1_000_000):
    s=path.lstat()
    require(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and not getattr(s,"st_file_attributes",0)&0x400,"Arquivo de diário inseguro.")
    with path.open("rb") as f: b=f.read(limit+1)
    require(len(b)<=limit,"Diário acima do limite.")
    return b

def hash_bytes(b): return hashlib.sha256(b).hexdigest()
def paths(base): 
    parent=base.parent
    safe_dir(parent)
    return parent/FOLDER,parent/FOLDER/FILE
def read(base):
    folder,path=paths(base)
    if not folder.exists() and not folder.is_symlink(): return {"revision":None,"raw":None}
    safe_dir(folder)
    if not path.exists() and not path.is_symlink(): return {"revision":None,"raw":None}
    b=read_file(path,ENVELOPE_LIMIT)
    obj=strict_json(b.decode("utf-8"))
    require(type(obj) is dict and set(obj)=={"raw"} and (obj["raw"] is None or isinstance(obj["raw"],str) and len(obj["raw"])<=LIMIT),"Envelope de diário inválido.")
    return {"revision":hash_bytes(b),"raw":obj["raw"]}

def validate(raw, view, base=server_replay.ROOT):
    """Valida estrutura, fontes e replay do mesmo motor utilizado pela interface."""
    require(isinstance(raw,str) and len(raw)<=LIMIT,"Diário inválido ou grande demais.")
    b=strict_json(raw)
    def exact(x,keys): return type(x) is dict and set(x)==set(keys)
    def clean(x,n,nonempty=False):return isinstance(x,str) and len(x)<=n and x.strip()==x and (not nonempty or bool(x))
    f=view["factual"]; i=view["integrity"]; c=view["career"]
    scope=[c["club"],c["season"],i["revision"],i["reference_sha256"],i["mode"]]
    refs=[[m["match_id"],"match:"+m["match_id"]] for m in sorted([*f["history"],f["pending_match"]],key=lambda m:(m["date"],m["match_id"]))]
    p=view["flow"]["ocr"].get("partial"); n=f["next_match"]
    r16=None
    if p and p.get("identity_ok") is True and p.get("score") and p.get("context",{}).get("round")==n["round"] and p["context"].get("date")==n["date"] and p["context"].get("venue")==n["venue"]:
        r16=n["match_id"];refs.append([r16,"ocr:"+p["report_sha256"]])
    more=[m for m in view["flow"].get("continuous",{}).get("matches",[]) if m.get("status")=="ocr_partial"] if r16 else []
    refs.extend([m["match_id"],"ocr:"+m["report_sha256"]] for m in more)
    require(exact(b,["schema","scope","refs","journal","entries"]) and b["schema"]=="MLU_NARRATIVE_V2" and b["scope"]==scope,"Base do diário incompatível.")
    require(b["refs"]==refs,"Referências do diário divergentes das fontes atuais.")
    ids={a[0] for a in refs};j=b["journal"]
    require(exact(j,["version","start","decisions"]) and type(j["version"]) is int and j["version"]==1 and j["start"] in ids and type(j["decisions"]) is list and len(j["decisions"])<=len(ids),"Diário de decisões inválido.")
    seen=set()
    for d in j["decisions"]:
        require(exact(d,["event","choice","match","cycle"]) and all(isinstance(d[k],str) and re.fullmatch(r"[a-zA-Z0-9_.:-]{1,150}",d[k]) for k in ("event","choice","match")) and d["match"] in ids and type(d["cycle"]) is int and d["cycle"]>=1,"Decisão inválida.")
        key=(d["event"],d["cycle"]);require(key not in seen,"Decisão duplicada.");seen.add(key)
    e=b["entries"]
    require((exact(e,["reviewSeen","deferred","response15","response16","plan"]) or exact(e,["reviewSeen","deferred","response15","response16","plan","responsesNext"])) and type(e["reviewSeen"]) is bool and type(e["deferred"]) is bool,"Publicações inválidas.")
    for k,match,limit in (("response15",f["pending_match"]["match_id"],2000),("response16",r16,1000)):
        a=e[k]
        require(a is None or (exact(a,["match","text"]) and match is not None and a["match"]==match and clean(a["text"],limit,True)),"Coletiva incompatível.")
    extra=e.get("responsesNext",[])
    more_ids={m["match_id"] for m in more}
    require(type(extra) is list and len(extra)<=len(more_ids),"Coletivas contínuas inválidas.")
    seen_next=set()
    for a in extra:
        require(exact(a,["match","text"]) and isinstance(a["match"],str) and a["match"] in more_ids and clean(a["text"],1000,True) and a["match"] not in seen_next,"Coletiva contínua incompatível ou duplicada.")
        seen_next.add(a["match"])
    require(not(e["deferred"] and e["response15"] is not None),"Coletiva adiada e publicada.")
    a=e["plan"]
    require(a is None or (exact(a,["match","focus","note"]) and a["match"]==n["match_id"] and a["focus"] in [x["id"] for x in view["flow"]["available_focus"]] and clean(a["note"],800)),"Plano incompatível.")

    server_replay.verify(raw,view,base)

def write(base, expected, raw, view):
    require(expected is None or isinstance(expected,str) and re.fullmatch(r"[a-f0-9]{64}",expected),"Versão de diário inválida.")
    if raw is not None: validate(raw,view,base)
    with LOCK:
        current=read(base)
        if current["revision"]!=expected:raise Conflict("Diário alterado em outra aba. Recarregue sem sobrescrever.")
        if current["raw"]==raw and current["revision"] is not None:return current
        folder,path=paths(base)
        folder.mkdir(exist_ok=True);safe_dir(folder)
        blob=json.dumps({"raw":raw},ensure_ascii=True,separators=(",",":")).encode("utf-8")
        require(len(blob)<=ENVELOPE_LIMIT,"Diário acima do limite.")
        fd,tmp=tempfile.mkstemp(prefix=".diario_",suffix=".tmp",dir=folder)
        try:
            with os.fdopen(fd,"wb") as out:
                out.write(blob);out.flush();os.fsync(out.fileno())
            if read(base)["revision"]!=expected:raise Conflict("Diário alterado antes da gravação.")
            os.replace(tmp,path)
            saved=read(base)
            require(saved["raw"]==raw and saved["revision"]==hash_bytes(blob),"Falha ao verificar a gravação.")
            return saved
        finally:
            if os.path.exists(tmp):os.unlink(tmp)
