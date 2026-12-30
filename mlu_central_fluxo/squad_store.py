"""Evidence-driven roster journal; deterministic fictional follow-up, no official writes."""
import json
import os
import tempfile
import threading
import uuid
from narrative_store import safe_dir, read_file, strict_json, hash_bytes, require, Conflict
from market_store import scope, clean, day, identity

FILE="elenco_v1.json"
LOCK=threading.RLock()
ACTIONS={"profile","injury","recovered","suspension","cleared","available","participation"}
PART={"starter","substitute","not_played"}
FIELDS={"player","action","date","source","position","importance","match","participation","rating"}

def matches(view):
    f=view["factual"]; p=view["flow"]["ocr"].get("partial")
    rows=[*f["history"],f["pending_match"]]
    if p and p.get("identity_ok") and p.get("score"):
        rows += [{**f["next_match"],"status":"ocr_partial"}]
        rows += view["flow"]["continuous"]["matches"]
    return {m["match_id"]:{"id":m["match_id"],"date":m["date"],"round":m["round"],"status":m.get("status"),"home":m["home"],"away":m["away"]} for m in rows}

def normalize(r,refs):
    require(type(r) is dict and set(r)==FIELDS,"Campos do elenco inválidos.")
    r=dict(r);r["player"]=clean(r["player"],100,True);r["source"]=clean(r["source"],240,True);r["position"]=clean(r["position"],30)
    require(isinstance(r["action"],str) and r["action"] in ACTIONS,"Tipo inválido.")
    day(r["date"])
    require(r["importance"] in ("unknown","regular","key"),"Importância inválida.")
    if r["action"]=="participation":
        require(isinstance(r["match"],str) and r["match"] in refs and refs[r["match"]]["date"]==r["date"],"Partida/data sem referência.")
        require(r["participation"] in PART,"Participação inválida.")
        require(r["rating"] is None or type(r["rating"]) in (int,float) and 0<=r["rating"]<=10 and r["participation"]!="not_played","Nota incompatível.")
    else:
        require(r["match"] is None and r["participation"] is None and r["rating"] is None,"Dados de partida não se aplicam.")
    if r["action"]!="profile":require(not r["position"] and r["importance"]=="unknown","Posição e importância apenas no perfil.")
    return r

def validate(rows,refs):
    require(type(rows) is list and len(rows)<=1200,"Diário de elenco inválido.")
    ids=set();observations=set()
    for e in rows:
        require(type(e) is dict and set(e)==FIELDS|{"id"} and isinstance(e["id"],str) and len(e["id"])==32 and all(c in "0123456789abcdef" for c in e["id"]),"Registro inválido.")
        r=normalize({k:e[k] for k in FIELDS},refs)
        key=(identity(r["player"]),r["action"],r["match"] or r["date"])
        require(e["id"] not in ids and key not in observations,"Registro duplicado ou contraditório.")
        ids.add(e["id"]);observations.add(key)

def read(base,view):
    folder=base.parent/"mlu_sandbox_narrativa";path=folder/FILE
    safe_dir(base.parent)
    if not folder.exists() and not folder.is_symlink():return {"revision":None,"rows":[]}
    safe_dir(folder)
    if not path.exists() and not path.is_symlink():return {"revision":None,"rows":[]}
    b=read_file(path);obj=strict_json(b.decode("utf-8"))
    require(type(obj) is dict and set(obj)=={"scope","rows"} and obj["scope"]==scope(view),"Diário de outra carreira.")
    validate(obj["rows"],matches(view))
    return {"revision":hash_bytes(b),"rows":obj["rows"]}

def append(base,view,expected,row):
    refs=matches(view);r=normalize(row,refs)
    with LOCK:
        old=read(base,view)
        if old["revision"]!=expected:raise Conflict("Elenco alterado em outra aba. Recarregue.")
        if any(all(e[k]==r[k] for k in FIELDS) for e in old["rows"]):return old
        rows=[*old["rows"],{**r,"id":uuid.uuid4().hex}];validate(rows,refs)
        folder=base.parent/"mlu_sandbox_narrativa";folder.mkdir(exist_ok=True);safe_dir(folder)
        path=folder/FILE;b=json.dumps({"scope":scope(view),"rows":rows},ensure_ascii=False,separators=(",",":")).encode()
        require(len(b)<=1_000_000,"Diário acima do limite.")
        fd,tmp=tempfile.mkstemp(prefix=".elenco_",dir=folder)
        try:
            with os.fdopen(fd,"wb") as f:f.write(b);f.flush();os.fsync(f.fileno())
            if read(base,view)["revision"]!=expected:raise Conflict("Elenco alterado antes da gravação.")
            os.replace(tmp,path);saved=read(base,view)
            require(saved["revision"]==hash_bytes(b),"Falha na conferência.");return saved
        finally:
            if os.path.exists(tmp):os.unlink(tmp)

def project(journal,market,refs):
    validate(journal["rows"],refs)
    people={};feed=[];pending=[]
    def player(name):
        k=identity(name)
        return people.setdefault(k,{"player":name,"position":"","importance":"unknown","membership":"unknown",
               "injury":None,"suspension":None,"available":None,"participation":[],"history":[],"market":None,"vacancy":None,"profile":None})
    def card(e,title,body,kind="squad",fiction=False,suffix="",**extra):
        return {"id":"squad:"+e["id"]+suffix,"class":kind,"date":e["date"],"title":title,"text":body,
                "squadSource":None if fiction else e["source"],"squadPlayer":e["player"],
                "origin":"fiction" if fiction else "user_record",**extra}
    # Chronology of observations; same-day market movement has precedence for membership.
    events=[(r["date"],0,i,r) for i,r in enumerate(journal["rows"])]
    events += [(r["date"],1,i,r) for i,r in enumerate(market["rows"]) if r["status"] in ("confirmed","effective")]
    for _,is_market,_,r in sorted(events,key=lambda x:x[:3]):
        p=player(r["player"])
        if is_market:
            if r["status"]=="effective":
                p["membership"]="member" if r["direction"]=="in" else "departed"
                p["vacancy"]=r if r["direction"]=="out" and p["position"] else None
                p["injury"]=p["suspension"]=p["available"]=None
                p["history"].append({"movement":r})
                p["participation"]=[] # new spell, not a full career statistic
            p["market"]=r;continue
        a=r["action"]
        if a=="profile":
            if p["membership"]!="departed" and not (p["market"] and p["market"]["direction"]=="in" and p["market"]["status"]=="confirmed" and p["membership"]=="unknown"):p["membership"]="member"
            p["position"]=r["position"];p["importance"]=r["importance"];p["profile"]=r
        elif a=="injury":p["injury"]=r;p["available"]=None
        elif a=="recovered":p["injury"]=None
        elif a=="suspension":p["suspension"]=r;p["available"]=None
        elif a=="cleared":p["suspension"]=None
        elif a=="available":
            if not (p["injury"] or p["suspension"]):p["available"]=r
        else:
            if p["membership"]!="departed":
                observation={**r,"followup_eligible":not (p["injury"] or p["suspension"]),"role_at_observation":p["importance"]}
                p["participation"].append(observation);p["history"].append(observation)
        labels={"injury":"Lesão registrada","recovered":"Recuperação registrada","suspension":"Suspensão registrada","cleared":"Fim da suspensão registrado","available":"Disponibilidade registrada"}
        if a in labels:feed.append(card(r,labels[a]+": "+r["player"],"Registro informado pelo jogador em "+r["date"]+"; não altera o PES."))
    for p in people.values():
        r=p["market"]
        if p["membership"]=="departed":p["availability"]="Saída efetiva registrada"
        elif p["membership"]=="unknown" and r and r["direction"]=="in":p["availability"]="Aguardando chegada efetiva"
        elif p["injury"] or p["suspension"]:p["availability"]=" / ".join(x for x,b in (("Lesão registrada",p["injury"]),("Suspensão registrada",p["suspension"])) if b)
        elif p["available"]:p["availability"]="Disponível em "+p["available"]["date"]+" (registro)"
        else:p["availability"]="Condição de jogo não confirmada"
        obs=p["participation"];p["starts"]=sum(r["participation"]=="starter" for r in obs);p["subs"]=sum(r["participation"]=="substitute" for r in obs)
        p["unused"]=sum(r["participation"]=="not_played" for r in obs)
        notes=[r["rating"] for r in obs if r["rating"] is not None];p["average"]=round(sum(notes)/len(notes),2) if notes else None
        # At least three explicit non-starts, never silence or missing match records.
        if p["history"]:
            streak=[];episode=None;seen_start=False
            for ob in p["history"]:
                if "movement" in ob:
                    if episode:feed.append(card(ob["movement"],"Pauta de titularidade encerrada: "+p["player"],"Movimentação efetiva registrada; encerra o acompanhamento deste vínculo.","storylet",True,":moved",eventId="squad:"+episode["id"]))
                    streak=[];episode=None;seen_start=False;continue
                if ob["participation"]=="starter":
                    seen_start=True
                    if episode:
                        feed.append(card(ob,"Pauta de titularidade ganha novo capítulo: "+p["player"],"Titularidade registrada. A cobrança simulada anterior é encerrada; satisfação real não verificada.","storylet",True,":resolved",eventId="squad:"+episode["id"]))
                    streak=[];episode=None
                elif ob["followup_eligible"]:
                    streak.append(ob)
                    if len(streak)==3 and (ob["role_at_observation"]=="key" or seen_start):
                        episode=ob
                        feed.append(card(ob,"Debate sobre espaço de "+p["player"],"Três registros consecutivos sem titularidade; pauta fictícia de relacionamento com o treinador. Não é declaração ou insatisfação comprovada.","storylet",True,":opened",eventId="squad:"+ob["id"]))
                        feed.append(card(ob,"Como administrar o espaço de "+p["player"]+"?","Pergunta simulada da imprensa sobre os registros de participação, sem atribuir sentimentos ao jogador.","editorial_proposal",True,":question",eventId="squad:"+ob["id"]))
                else:
                    if episode:feed.append(card(ob,"Pauta de titularidade suspensa: "+p["player"],"Há impedimento registrado no período; não se atribui a ausência a escolha técnica.","storylet",True,":paused",eventId="squad:"+episode["id"]))
                    streak=[];episode=None
            if episode and p["membership"]!="departed" and not p["injury"] and not p["suspension"]:
                pending.append({"player":p["player"],"title":"Acompanhamento de titularidade","text":f"{len(streak)} registros sem titularidade; aguardar nova evidência de titularidade. Pauta fictícia.", "since":episode["date"],"episode":episode["id"]})
        if p["vacancy"]:
            e=p["vacancy"];others=[q for q in people.values() if q is not p and q["membership"]=="member" and q["position"] and identity(q["position"])==identity(p["position"])]
            if not others:
                pending.append({"player":p["player"],"title":"Reavaliar reposição","text":"Saída efetiva de jogador com posição informada ("+p["position"]+"). Nenhum outro perfil registrado na mesma posição; cobertura real não verificada.","since":e["date"],"episode":e["id"]})
                feed.append(card(e,"Diretoria acompanha reposição após saída de "+p["player"],"Pauta simulada sobre a posição "+p["position"]+"; não comprova carência no elenco.","storylet",True,":vacancy",phase="board_squad"))
    # A current position group can generate one discussion when two registered players
    # each have observed starts. It is not an assertion of a dispute or of a depth chart.
    groups={}
    for p in people.values():
        if p["membership"]=="member" and p["position"] and p["starts"] and not (p["injury"] or p["suspension"]):
            groups.setdefault(identity(p["position"]),[]).append(p)
    for group in groups.values():
        if len(group)<2:continue
        obs=max((r for p in group for r in p["participation"] if r["participation"]=="starter"),key=lambda r:r["date"])
        names=", ".join(p["player"] for p in group)
        feed.append(card(obs,"Concorrência por posição: "+group[0]["position"],"Pauta fictícia a partir de titularidades registradas de "+names+". Não presume conflito, escalação futura ou preferência do treinador.","editorial_reaction",True,":competition"))
    return {"revision":journal["revision"],"rows":journal["rows"],"players":list(people.values()),"matches":list(refs.values()),"feed":list(reversed(feed)),"pending":pending}
