"""Integrated career preparation and contextual decisions; no official writes."""
import json, os, re, tempfile, threading
from narrative_store import safe_dir, read_file, strict_json, hash_bytes, require, Conflict
from market_store import scope, identity, day

FILE="acompanhamento_v1.json"
LOCK=threading.RLock()
CHOICES={
 "market":{"wait":"Aguardar a confirmação do PES","review":"Reavaliar a necessidade com a diretoria","communicate":"Comunicar cautela à torcida"},
 "squad":{"listen":"Conversar com o jogador e acompanhar","review":"Reavaliar a posição com a comissão","explain":"Explicar o critério de escolha sem prometer titularidade"},
 "prep":{"balance":"Priorizar equilíbrio coletivo","availability":"Rever as condições registradas do elenco","recovery":"Priorizar recuperação e organização"}
}
def key(kind,*parts):
    return kind+":"+hash_bytes(json.dumps(parts,ensure_ascii=False,separators=(",",":")).encode())[:32]

def fixture_key(f):
    return key("prep",identity(f["competition"] or ""),identity(f["code"]))

def context(view):
    c=view["calendar"];m=view["market"];s=view["squad"]
    require(not any(x.get("error") for x in (c,m,s)),"Agenda, mercado ou elenco indisponível; acompanhamento suspenso.")
    match_dates=sorted({x["date"] for x in c["known"] if x["status"]!="scheduled_unconfirmed"})
    last=c["last_result"]
    observed=max([last]+[r["observed"] for r in c["rows"]]+[r["date"] for r in m["rows"]+s["rows"]])
    live={};closed={};fixtures={fixture_key(f):f for f in c["fixtures"] if f["kind"]=="fixture"}
    latest={r["deal"]:r for r in m["latest"]}
    def add(k,kind,title,detail,anchor,audience):
        live[k]={"id":k,"kind":kind,"title":title,"detail":detail,"anchor":anchor,"audience":audience,"choices":CHOICES[kind]}
    for p in m["pending"]:
        if p["priority"]!="alta":continue
        r=latest[p["deal"]]
        add(key("market",p["deal"]),"market","Diretoria consulta o treinador: "+p["player"],p["text"],r["date"],"Diretoria")
    for r in m["latest"]:
        if r["status"] in ("effective","refused"):
            closed[key("market",r["deal"])]=(r["date"],"Acompanhamento concluído","Movimentação efetiva registrada." if r["status"]=="effective" else "Recusa registrada; negociação encerrada.")
    for p in s["pending"]:
        k=key("squad",p["episode"])
        add(k,"squad",p["title"]+": "+p["player"],p["text"],p["since"],"Elenco / comissão")
    for r in s["feed"]:
        if r.get("eventId","").startswith("squad:") and r["id"].endswith((":resolved",":moved",":paused")):
            closed[key("squad",r["eventId"].split(":",1)[1])]=(r["date"],"Acompanhamento suspenso" if r["id"].endswith(":paused") else "Acompanhamento concluído",r["text"])
    # Only explicit registered fixtures can create preparation decisions.
    n=c["next"]
    if n and n["kind"]=="fixture" and n["status"]=="scheduled":
        add(fixture_key(n),"prep","Preparar "+n["opponent"],"Próximo compromisso registrado: "+n["date"]+". Confirme condições no PES antes de escalar.",n["observed"],"Comissão técnica")
    for k,f in fixtures.items():
        if f.get("match") and f["match"]["status"]!="scheduled_unconfirmed":
            closed[k]=(f["match"]["date"],"Acompanhamento concluído","Resultado associado à agenda; intenção pré-jogo encerrada, sem inferir execução tática.")
    availability=[]
    for p in s["players"]:
        if p["membership"]=="departed":continue
        if p["injury"] or p["suspension"] or p["availability"]=="Aguardando chegada efetiva":
            availability.append({"player":p["player"],"status":p["availability"]})
    windows=[w for w in c["windows"] if n and w["date"]<=n["date"]<=w["end"]]
    return live,closed,fixtures,match_dates,observed,availability,windows

def read(base,view):
    folder=base.parent/"mlu_sandbox_narrativa";path=folder/FILE;safe_dir(base.parent)
    if not folder.exists() and not folder.is_symlink():return {"revision":None,"rows":[]}
    safe_dir(folder)
    if not path.exists() and not path.is_symlink():return {"revision":None,"rows":[]}
    raw=read_file(path);o=strict_json(raw.decode("utf-8"))
    require(type(o) is dict and set(o)=={"scope","rows"} and o["scope"]==scope(view),"Acompanhamento de outra carreira.")
    require(type(o["rows"]) is list and len(o["rows"])<=256,"Acompanhamento inválido.")
    seen=set()
    for r in o["rows"]:
        require(type(r) is dict and set(r)=={"case","kind","choice","date","title"} and r["kind"] in CHOICES and isinstance(r["case"],str) and re.fullmatch(r["kind"]+r":[a-f0-9]{32}",r["case"]) and r["case"] not in seen and r["choice"] in CHOICES[r["kind"]] and isinstance(r["title"],str) and 0<len(r["title"])<=250,"Decisão inválida.")
        day(r["date"]);seen.add(r["case"])
    return {"revision":hash_bytes(raw),"rows":o["rows"]}

def project(journal,view):
    live,closed,fixtures,dates,observed,availability,windows=context(view)
    saved={r["case"]:r for r in journal["rows"]}
    cases=[];feed=[]
    def card(r,suffix,title,body,date):
        return {"id":r["case"]+":"+suffix,"class":"storylet","title":title,"text":body,"date":date,"origin":"fiction","handoff":True,"audience":{"market":"Diretoria","squad":"Elenco","prep":"Comissão técnica"}[r["kind"]]}
    for k,c in live.items():
        if k not in saved:
            cases.append({**c,"status":"open"});continue
        r=saved[k];cases.append({**c,"status":"monitoring","decision":CHOICES[r["kind"]][r["choice"]]})
    for k,r in saved.items():
        choice=CHOICES[r["kind"]][r["choice"]]
        feed.append(card(r,"decision","Decisão do treinador: "+r["title"],choice+" · Compromisso narrativo; não modifica o PES.",r["date"]))
        if r["choice"]=="communicate":
            feed.append({**card(r,"reaction","Torcida acompanha a posição do treinador","Repercussão simulada: expectativa por confirmação oficial, sem tratar a negociação como concluída.",r["date"]),"class":"editorial_reaction","audience":"Torcida"})
        if k in closed:
            dt,title,detail=closed[k]
            # An older result must not be interpreted as a subsequent consequence.
            if dt>=r["date"]:
                feed.append(card(r,"closed",title,r["title"]+". "+detail,dt));continue
        if k not in live:
            if k in fixtures and k not in closed:
                cases.append({**r,"id":k,"status":"monitoring","decision":choice,"detail":"Partida adiada; compromisso preservado até nova data." if fixtures[k]["status"]=="postponed" else "Compromisso preservado para "+fixtures[k]["date"]+"; ainda sem resultado associado.","audience":"Comissão técnica"})
            else:
                cases.append({**r,"id":k,"status":"inactive","decision":choice,"detail":"Pauta não consta mais entre as pendências atuais; nenhuma conclusão esportiva presumida.","audience":"Acompanhamento"})
            continue
        following=next((x for x in dates if x>r["date"]),None)
        if following and r["kind"]!="prep":
            feed.append(card(r,"followup","Compromisso volta à pauta",r["title"]+". Decisão anterior: "+choice+". Após nova partida, a pendência continua registrada; acompanhar sem presumir causa ou resolução.",following))
    cases.sort(key=lambda c:(c["status"]!="open",c["kind"]=="prep",c["id"]))
    return {"revision":journal["revision"],"cases":cases,"feed":feed,"availability":availability,"windows":windows,"observed":observed}

def append(base,view,expected,case,choice):
    with LOCK:
        old=read(base,view)
        if old["revision"]!=expected:raise Conflict("Acompanhamento alterado em outra aba. Recarregue.")
        require(isinstance(case,str) and isinstance(choice,str),"Escolha inválida.")
        prior=next((r for r in old["rows"] if r["case"]==case),None)
        if prior:
            require(prior["choice"]==choice,"Decisão já registrada.");return old
        live,_,_,_,observed,_,_=context(view)
        require(case in live and choice in live[case]["choices"],"Pauta ou resposta já não disponível.")
        c=live[case]
        rows=[*old["rows"],{"case":case,"kind":c["kind"],"choice":choice,"date":observed,"title":c["title"]}]
        require(len(rows)<=256,"Limite de decisões alcançado.")
        folder=base.parent/"mlu_sandbox_narrativa";folder.mkdir(exist_ok=True);safe_dir(folder)
        raw=json.dumps({"scope":scope(view),"rows":rows},ensure_ascii=False,separators=(",",":")).encode()
        require(len(raw)<=1_000_000,"Diário acima do limite.")
        fd,tmp=tempfile.mkstemp(prefix=".acompanhamento_",dir=folder)
        try:
            with os.fdopen(fd,"wb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
            if read(base,view)["revision"]!=expected:raise Conflict("Acompanhamento alterado antes de gravar.")
            os.replace(tmp,folder/FILE);saved=read(base,view);require(saved["revision"]==hash_bytes(raw),"Falha na conferência.")
            return saved
        finally:
            if os.path.exists(tmp):os.unlink(tmp)
