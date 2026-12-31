"""Opt-in local editorial selector. Never changes sporting facts or frozen v1 contracts.
No network except the explicit single request to local Ollama. IDs only, no free text.
"""
import argparse,hashlib,json,os,re,sys,tempfile
from pathlib import Path
from urllib.request import Request,ProxyHandler,HTTPRedirectHandler,build_opener
import partial_view

MODEL="qwen3:8b"
SCHEMA="MLU_EditorialSelection_v1"
FOLDER="editorial_qwen"
CATALOG={
 "equilibrio":("Equilíbrio em pauta","Enfoque editorial fictício: discutir o equilíbrio entre setores."),
 "regularidade":("Regularidade em pauta","Enfoque editorial fictício: acompanhar a continuidade da equipe."),
 "defesa":("Organização defensiva em pauta","Enfoque editorial fictício: discutir a proteção defensiva."),
 "ataque":("Produção ofensiva em pauta","Enfoque editorial fictício: discutir a produção ofensiva."),
 "resultado":("Resultado em perspectiva","Enfoque editorial fictício: analisar o resultado sem presumir lances."),
}
def json_bytes(x):return json.dumps(x,ensure_ascii=False,allow_nan=False,sort_keys=True,separators=(",",":")).encode("utf8")
def require(ok,msg):
    if not ok:raise ValueError(msg)
def matches(v):
    f=v["factual"];n=f["next_match"];p=v["flow"]["ocr"].get("partial")
    rows=[]
    if p and p.get("identity_ok") is True and p.get("score") and all(p["context"].get(k)==n[k] for k in ("date","round","venue")) and all(partial_view.key(p["context"].get(k))==partial_view.key(n[k]) for k in ("home","away")) and re.fullmatch(r"[a-f0-9]{64}",p.get("report_sha256","")) and p.get("canonical_validated") is False and p.get("state_committed") is False:
        rows.append({"match_id":n["match_id"],"date":p["context"]["date"],"round":p["context"]["round"],"home":p["context"]["home"],"away":p["context"]["away"],"venue":p["context"]["venue"],"result":{"final_score":p["score"]},"report_sha256":p["report_sha256"]})
    if rows:rows.extend(v["flow"]["continuous"]["matches"])
    return rows
def choices(m):
    s=m["result"]["final_score"];side=m["venue"];gf=s[side];ga=s["away" if side=="home" else "home"]
    return ["resultado","equilibrio"]+(["defesa"] if ga>=2 else ["regularidade"])+(["ataque"] if gf>=1 else [])
def contract(m):
    return {"type":"object","additionalProperties":False,"required":["schema","match_id","source_sha256","focus"],"properties":{"schema":{"const":SCHEMA},"match_id":{"const":m["match_id"]},"source_sha256":{"const":m["report_sha256"]},"focus":{"enum":choices(m)}}}
def validate(value,m):
    require(type(value) is dict and set(value)=={"schema","match_id","source_sha256","focus"} and value["schema"]==SCHEMA and value["match_id"]==m["match_id"] and value["source_sha256"]==m["report_sha256"] and value["focus"] in choices(m),"Saída editorial fora do contrato. Nenhum texto publicado.")
    return value
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):raise ValueError("Redirecionamento recusado.")
def local_call(payload):
    opener=build_opener(ProxyHandler({}),NoRedirect())
    req=Request("http://127.0.0.1:11434/api/chat",data=json_bytes(payload),headers={"Content-Type":"application/json"})
    with opener.open(req,timeout=90) as r:
        data=r.read(64_001);require(len(data)<=64_000,"Resposta excede limite.")
    return data
def payload(m):
    scope={k:m[k] for k in ("match_id","date","round","home","away","venue","result","report_sha256")}
    return {"model":MODEL,"stream":False,"think":False,"format":contract(m),"options":{"temperature":0,"num_predict":192},
        "messages":[{"role":"system","content":"Selecione apenas um ID editorial permitido. Não escreva fatos, manchetes, análises livres ou citações. Retorne exclusivamente o JSON do contrato."},
                    {"role":"user","content":json_bytes({"match":scope,"options":{x:CATALOG[x][0] for x in choices(m)}}).decode()}]}
def filename(m):return hashlib.sha256(m["match_id"].encode()).hexdigest()+".json"
def folder(base):return base.parent/"mlu_carreira_sandbox"/FOLDER
def public_items(base,view,C):
    from narrative_store import strict_json
    root=folder(base)
    if not root.exists() and not root.is_symlink():return []
    C.safe_directory(root)
    out=[]
    for m in matches(view):
        path=root/filename(m)
        if not path.exists() and not path.is_symlink():continue
        try:
            r=C.unpack(C.safe_read(path,100_000))
            if r.get("status")!="accepted" or r.get("model")!=MODEL:continue
            selection=validate(r.get("selection"),m);title,body=CATALOG[selection["focus"]]
            out.append({"id":"qwen_editorial:"+m["match_id"],"class":"qwen_editorial","title":title,"text":body,"date":m["date"],"match_id":m["match_id"],"origin":"fiction","source_refs":["ocr:"+m["report_sha256"]],"batch":m.get("batch")})
        except (ValueError,OSError,TypeError,KeyError):continue
    return out
def run_once(base,view,C,m,transport=local_call):
    from narrative_store import strict_json
    require(view["integrity"]["mode"]=="lab_verified","Laboratório real necessário.")
    require(any(x["match_id"]==m["match_id"] and x["report_sha256"]==m["report_sha256"] for x in matches(view)),"Partida sem evidência coerente.")
    parent=base.parent/"mlu_carreira_sandbox"
    if not parent.exists():parent.mkdir()
    C.safe_directory(parent)
    root=folder(base);root.mkdir(exist_ok=True);C.safe_directory(root)
    path=root/filename(m)
    marker={"status":"attempted","model":MODEL,"match_id":m["match_id"],"source_sha256":m["report_sha256"]}
    try:
        with path.open("xb") as f:f.write(json_bytes(marker));f.flush();os.fsync(f.fileno())
    except FileExistsError:raise ValueError("Já houve uma tentativa para esta partida. Sem retry.")
    try:
        response=strict_json(transport(payload(m)).decode("utf8"))
        require(response.get("done") is True and response.get("model")==MODEL,"Resposta incompleta ou modelo divergente.")
        selected=validate(strict_json(response["message"]["content"]),m)
        # Recheck protected state before publishing; original marker prevents any retry.
        C.local_protections(base)
        record={**marker,"status":"accepted","selection":selected}
    except Exception:
        record={**marker,"status":"rejected"}
    fd,tmp=tempfile.mkstemp(prefix=".editorial_",dir=root)
    try:
        with os.fdopen(fd,"wb") as f:f.write(json_bytes(record));f.flush();os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
    return record
def main():
    import central as C
    p=argparse.ArgumentParser();p.add_argument("--executar",action="store_true",help="uma solicitação local para a última prévia coerente")
    a=p.parse_args();C.manifest_files(C.BASE);v=C.project_reference(C.BASE);ms=matches(v)
    require(ms,"Nenhuma prévia coerente disponível.")
    m=ms[-1]
    import career_cycle
    if not a.executar:
        print(json.dumps({"model":MODEL,"match_id":m["match_id"],"contract":career_cycle.enriched_contract(m) if m.get("batch") else contract(m),"calls":0},ensure_ascii=False,indent=2));return 0
    # Legacy R16 is never automatically processed. Its explicit CLI option is kept.
    r=career_cycle.process_one(C.BASE,C,m,True) if m.get("batch") else run_once(C.BASE,v,C,m)
    print(r["status"],"| sem commit, sem retry")
    return 0 if r["status"]=="accepted" else 3
if __name__=="__main__":
    try:sys.exit(main())
    except (OSError,ValueError,KeyError,TypeError) as e:print("BLOQUEADO:",e);sys.exit(2)
