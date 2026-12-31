"""Observed calendar and windows, separate from results and official clock."""
import json, os, tempfile, threading, uuid
from narrative_store import safe_dir,read_file,strict_json,hash_bytes,require,Conflict
from market_store import scope,clean,day,identity

FILE="agenda_v1.json"
LOCK=threading.RLock()
FIELDS={"kind","code","competition","opponent","venue","status","date","end","observed","source","match_ref"}

def normalize(r,known):
    require(type(r) is dict and set(r)==FIELDS,"Campos de agenda inválidos.")
    r=dict(r)
    for k,n in (("code",80),("competition",100),("opponent",100),("source",240)):
        r[k]=clean(r[k],n,k in ("code","source"))
    day(r["observed"])
    require(r["kind"] in ("fixture","window"),"Tipo inválido.")
    if r["kind"]=="fixture":
        require(r["competition"] and r["opponent"] and r["venue"] in ("home","away","unknown"),"Informe competição, adversário e mando observado.")
        require(r["status"] in ("scheduled","postponed") and r["end"] is None,"Estado inválido.")
        if r["status"]=="scheduled":day(r["date"])
        else:require(r["date"] is None,"Adiada sem data confirmada deve ficar sem data.")
        if r["match_ref"] is not None:
            require(isinstance(r["match_ref"],str) and r["match_ref"] in known,"Referência de jogo desconhecida.")
            m=known[r["match_ref"]]
            require(identity(r["opponent"])==identity(m["opponent"]) and r["venue"] in ("unknown",m["venue"]) and (not m["competition"] or identity(r["competition"])==identity(m["competition"])),"Referência contradiz adversário, mando ou competição.")
    else:
        require(r["status"]=="window" and r["venue"]=="unknown" and not r["competition"] and not r["opponent"] and r["match_ref"] is None,"Janela inválida.")
        require(day(r["date"])<=day(r["end"]),"Intervalo inválido.")
    return r

def known_matches(view):
    f=view["factual"];n=f["next_match"];p=view["flow"]["ocr"].get("partial");club=view["career"]["club"]
    history=[*f["history"],f["pending_match"]];future=dict(n)
    if p and p.get("identity_ok") and p.get("score"):
        future={**n,"status":"ocr_partial","date":p["context"]["date"],"result":{"final_score":p["score"]}}
        history.append(future);history.extend(view["flow"]["continuous"]["matches"]);future=None
    def item(m):
        return {"id":m["match_id"],"date":m["date"],"round":m["round"],"opponent":m["away"] if identity(m["home"])==identity(club) else m["home"],"venue":m["venue"],"status":m["status"],"competition":m.get("competition") or (m.get("diagnostic") or {}).get("context",{}).get("competition"),"source":"Resultado de referência / prévia OCR" if m.get("result") else "Agenda de referência, a confirmar"}
    return {m["match_id"]:item(m) for m in history+([future] if future else [])}

def key(r):return (r["kind"],identity(r["competition"]),identity(r["code"]))
def validate(rows,known):
    require(type(rows) is list and len(rows)<=1000,"Agenda inválida.");latest={};ids=set()
    for e in rows:
        require(type(e) is dict and set(e)==FIELDS|{"id"} and isinstance(e["id"],str) and len(e["id"])==32 and all(c in "0123456789abcdef" for c in e["id"]) and e["id"] not in ids,"Identidade inválida.")
        r=normalize({k:e[k] for k in FIELDS},known);k=key(r);old=latest.get(k)
        if old:
            require(r["observed"]>=old["observed"],"Observação anterior à atualização existente.")
            require(identity(r["opponent"])==identity(old["opponent"]) and (old["venue"]=="unknown" or r["venue"]==old["venue"]) and (old["match_ref"] is None or old["match_ref"]==r["match_ref"]),"Use o mesmo identificador apenas para o mesmo compromisso.")
        require(not any(ok!=k and r["match_ref"] is not None and x["match_ref"]==r["match_ref"] for ok,x in latest.items()),"Partida já associada a outro compromisso.")
        latest[k]=e;ids.add(e["id"])
    return latest

def read(base,view):
    folder=base.parent/"mlu_sandbox_narrativa";path=folder/FILE;safe_dir(base.parent)
    if not folder.exists() and not folder.is_symlink():return {"revision":None,"rows":[]}
    safe_dir(folder)
    if not path.exists() and not path.is_symlink():return {"revision":None,"rows":[]}
    b=read_file(path);o=strict_json(b.decode("utf-8"));require(type(o) is dict and set(o)=={"scope","rows"} and o["scope"]==scope(view),"Agenda de outra carreira.")
    validate(o["rows"],known_matches(view));return {"revision":hash_bytes(b),"rows":o["rows"]}

def append(base,view,expected,row):
    known=known_matches(view);row=normalize(row,known)
    with LOCK:
        old=read(base,view)
        if old["revision"]!=expected:raise Conflict("Agenda alterada em outra aba. Recarregue.")
        if any(all(e[k]==row[k] for k in FIELDS) for e in old["rows"]):return old
        rows=[*old["rows"],{**row,"id":uuid.uuid4().hex}];validate(rows,known)
        folder=base.parent/"mlu_sandbox_narrativa";folder.mkdir(exist_ok=True);safe_dir(folder)
        b=json.dumps({"scope":scope(view),"rows":rows},ensure_ascii=False,separators=(",",":")).encode();require(len(b)<=1_000_000,"Agenda acima do limite.")
        fd,tmp=tempfile.mkstemp(prefix=".agenda_",dir=folder)
        try:
            with os.fdopen(fd,"wb") as f:f.write(b);f.flush();os.fsync(f.fileno())
            if read(base,view)["revision"]!=expected:raise Conflict("Agenda alterada antes da gravação.")
            os.replace(tmp,folder/FILE);saved=read(base,view);require(saved["revision"]==hash_bytes(b),"Falha na conferência.");return saved
        finally:
            if os.path.exists(tmp):os.unlink(tmp)

def project(journal,known):
    latest=validate(journal["rows"],known);fixtures=[];windows=[];linked=set()
    last=max((m["date"] for m in known.values() if m["status"]!="scheduled_unconfirmed"),default=None)
    for r in latest.values():
        if r["kind"]=="window":windows.append(r);continue
        m=known.get(r["match_ref"])
        if not m and r["date"] and r["venue"]!="unknown":
            exact=[x for x in known.values() if x["date"]==r["date"] and identity(x["opponent"])==identity(r["opponent"]) and x["venue"]==r["venue"] and x["competition"] and identity(x["competition"])==identity(r["competition"])]
            if len(exact)==1:m=exact[0]
        result=bool(m and m["status"]!="scheduled_unconfirmed")
        if m:linked.add(m["id"])
        fixtures.append({**r,"match":m,"display_status":"Resultado existente · data divergente (conferir)" if result and r["date"]!=m["date"] else "Resultado existente · não reaplicado" if result else "Adiado · aguardando nova data" if r["status"]=="postponed" else "Data passada · sem resultado associado" if last and r["date"]<last else "Agenda informada"})
    # Only a 1:1 correspondence is offered. Never infer competition or write
    # a link from GET; the existing calendar POST requires user confirmation.
    def compatible(r,m):
        return (m["status"]!="scheduled_unconfirmed" and r["date"]==m["date"]
                and identity(r["opponent"])==identity(m["opponent"]) and r["venue"]==m["venue"]
                and (not m["competition"] or identity(r["competition"])==identity(m["competition"])))
    candidates={}
    for r in fixtures:
        if r["status"]!="scheduled" or r["match"] or r["venue"]=="unknown":continue
        matches=[m for m in known.values() if m["id"] not in linked and compatible(r,m)]
        if len(matches)==1:candidates[r["id"]]=matches[0]
    links=[]
    for r in fixtures:
        m=candidates.get(r["id"])
        if not m:continue
        # Reject ambiguous competing fixtures even if a competing fixture had
        # multiple possible results and was not included in candidates.
        if sum(x["status"]=="scheduled" and not x["match"] and compatible(x,m) for x in fixtures)!=1:continue
        row={k:r[k] for k in FIELDS}
        row.update(match_ref=m["id"],observed=max(r["observed"],m["date"]))
        links.append({"fixture_id":r["id"],"match_id":m["id"],"row":row})
        r["display_status"]="Resultado compatível · confirmar vínculo"
    for m in known.values():
        if m["id"] not in linked:fixtures.append({"id":"reference:"+m["id"],"kind":"reference","code":"R"+str(m["round"]),"competition":m["competition"],"opponent":m["opponent"],"venue":m["venue"],"date":m["date"],"source":m["source"],"match":m,"display_status":"Agenda de referência · a confirmar" if m["status"]=="scheduled_unconfirmed" else "Resultado existente"})
    fixtures.sort(key=lambda r:(r["date"] is None,r["date"] or "",r["id"]))
    upcoming=[r for r in fixtures if r["date"] and (not last or r["date"]>=last) and (not r.get("match") or r["match"]["status"]=="scheduled_unconfirmed") and r.get("status")!="postponed"]
    return {"revision":journal["revision"],"rows":journal["rows"],"fixtures":fixtures,"windows":windows,"last_result":last,"next":upcoming[0] if upcoming else None,"known":list(known.values()),"link_suggestions":links}
