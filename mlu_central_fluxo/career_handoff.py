"""Integrated career preparation and contextual decisions; no official writes."""
import json, os, re, tempfile, threading
from narrative_store import safe_dir, read_file, strict_json, hash_bytes, require, Conflict
from market_store import scope, identity, day
import dialogue_layer as D
import statement_intent as I
import season_objectives

FILE="acompanhamento_v1.json"
LOCK=threading.RLock()
CHOICES={
 "market":{"wait":"Aguardar a confirmação do PES","review":"Reavaliar a necessidade com a diretoria","communicate":"Comunicar cautela à torcida"},
 "squad":{"listen":"Conversar com o jogador e acompanhar","review":"Reavaliar a posição com a comissão","explain":"Explicar o critério de escolha sem prometer titularidade"},
 "prep":{"balance":"Priorizar equilíbrio coletivo","availability":"Rever as condições registradas do elenco","recovery":"Priorizar recuperação e organização"}
}
CHOICES["dialogue"]=D.CHOICES
for kind in ("market","squad","prep"):CHOICES[kind]["free"]="Responder livremente (sem promessa presumida)"
def key(kind,*parts):
    return kind+":"+hash_bytes(json.dumps(parts,ensure_ascii=False,separators=(",",":")).encode())[:32]

def fixture_key(f):
    return key("prep",identity(f["competition"] or ""),identity(f["code"]))

def context(view,rows=()):
    c=view["calendar"];m=view["market"];s=view["squad"]
    require(not any(x.get("error") for x in (c,m,s)),"Agenda, mercado ou elenco indisponível; acompanhamento suspenso.")
    match_dates=sorted({x["date"] for x in c["known"] if x["status"]!="scheduled_unconfirmed"})
    last=c["last_result"]
    observed=max([last]+[r["observed"] for r in c["rows"]]+[r["date"] for r in m["rows"]+s["rows"]])
    live={};closed={};fixtures={fixture_key(f):f for f in c["fixtures"] if f["kind"]=="fixture"}
    latest={r["deal"]:r for r in m["latest"]}
    def add(k,kind,title,detail,anchor,audience):
        live[k]={"id":k,"kind":kind,"title":title,"detail":detail,"anchor":anchor,"audience":audience,"choices":CHOICES[kind]}
        if kind=="market":live[k]["actor"]=D.actor("Diretoria",club=view["career"]["club"])
        elif kind=="prep":live[k]["actor"]=D.actor("Comissão técnica")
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
        # A vacancy is discussed by the board, never with a departed player.
        live[k]["actor"]=D.actor("Diretoria",club=view["career"]["club"]) if p["title"]=="Reavaliar reposição" else D.actor("Comissão técnica",player=p["player"])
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
    raw=read_file(path,32_000_000);o=strict_json(raw.decode("utf-8"))
    require(type(o) is dict and set(o)=={"scope","rows"} and o["scope"]==scope(view),"Acompanhamento de outra carreira.")
    require(type(o["rows"]) is list and len(o["rows"])<=16000,"Acompanhamento inválido.")
    seen=set()
    for r in o["rows"]:
        require(type(r) is dict and {"case","kind","choice","date","title"}<=set(r)<={"case","kind","choice","date","title","answer","actor_id"} and r["kind"] in CHOICES and isinstance(r["case"],str) and re.fullmatch(r["kind"]+r":[a-f0-9]{32}",r["case"]) and r["case"] not in seen and r["choice"] in CHOICES[r["kind"]] and isinstance(r["title"],str) and 0<len(r["title"])<=250,"Decisão inválida.")
        answer=r.get("answer","");require(isinstance(answer,str) and len(answer)<=1000 and answer==answer.strip() and (r["choice"]!="free" or bool(answer)),"Resposta inválida.")
        require("actor_id" not in r or isinstance(r["actor_id"],str) and re.fullmatch(r"[a-z0-9_:]{1,80}",r["actor_id"]), "Identidade de interlocutor inválida.")
        day(r["date"]);seen.add(r["case"])
    return {"revision":hash_bytes(raw),"rows":o["rows"]}

def project(journal,view):
    live,closed,fixtures,dates,observed,availability,windows=context(view)
    saved={r["case"]:r for r in journal["rows"]}
    extra=D.project(view,journal["rows"],key)
    cases=list(extra["cases"].values());feed=list(extra["feed"])
    actors=dict(extra["actors"]);signals=list(extra["signals"])
    games=D.results(view);now=games[-1]["date"]
    # Reconstruct actor identity from retained observation IDs, not the current
    # pending list or an unvalidated name parsed from the saved title.
    by_case={key("squad",r["id"]):D.actor("Comissão técnica",player=r["player"]) for r in view["squad"]["rows"]}
    by_case.update({key("squad",r["id"]):D.actor("Diretoria",club=view["career"]["club"]) for r in view["market"]["rows"] if r["status"]=="effective" and r["direction"]=="out"})
    def person(kind,k):
        a=live.get(k,{}).get("actor") or (D.actor("Diretoria",club=view["career"]["club"]) if kind=="market" else by_case.get(k) if kind=="squad" else D.actor("Comissão técnica"))
        return D.recorded_actor(a,saved[k]) if k in saved else a
    def card(r,suffix,title,body,date):
        a=person(r["kind"],r["case"])
        return {"id":r["case"]+":"+suffix,"class":"storylet","title":title,"text":body,"date":date,"origin":"fiction","handoff":True,"audience":{"market":"Diretoria","squad":"Elenco","prep":"Comissão técnica"}[r["kind"]],
                **({"actor":a} if a and suffix!="reaction" else {})}
    for k,c in live.items():
        a=person(c["kind"],k)
        if a:
            actors[a["id"]]=a
            c={**c,"actor":a,"personality":a["style"]}
        half={"market":10,"squad":7,"prep":5}[c["kind"]];base={"market":2,"squad":1.5,"prep":1}[c["kind"]]
        c["half_life"]=half;c["severity"]=round(base*2**(-max(0,(day(observed)-day(c["anchor"])).days)/half),2)
        c["question"]={"market":"Como pretende conduzir este assunto com a diretoria?","squad":"O que diria ao jogador sobre os registros e o acompanhamento?","prep":"Qual será a intenção para o próximo compromisso?"}[c["kind"]]
        if a and a.get("question"):c["question"]=a["question"]
        if k not in saved:
            prior=[r for r in journal["rows"] if r["kind"]!="dialogue" and r["date"]<c["anchor"]
                   and a and (person(r["kind"],r["case"]) or {}).get("id")==a["id"]]
            if prior:
                last=max(prior,key=lambda r:r["date"])
                c["context"]="Na conversa anterior deste interlocutor ("+last["date"]+"), ficou registrada a decisão: "+CHOICES[last["kind"]][last["choice"]]+"."
                if last.get("answer"):
                    q=I.followup(last["answer"],a)
                    if q:c["question"]=q
            # Player conversation is only enriched when an observed result
            # shares its anchor, not on a presumed appearance/availability.
            if not prior and a and a["id"].startswith("player:"):
                m=next((g for g in reversed(games) if g["date"]==c["anchor"]),None)
                q=view.get("editorial",{}).get("cycle",{}).get("questions",{}).get(m["id"],{}) if m else {}
                if q.get("source")=="qwen_prose" and q.get("conversation",{}).get("player"):
                    c["question"]=q["conversation"]["player"];c["editorial_source"]="qwen_prose"
            cases.append({**c,"status":"open"});continue
        r=saved[k];cases.append({**c,"status":"monitoring","decision":CHOICES[r["kind"]][r["choice"]],"answer":r.get("answer","")})
    for k,r in saved.items():
        if r["kind"]=="dialogue":continue
        choice=CHOICES[r["kind"]][r["choice"]]
        a=person(r["kind"],k)
        if a:
            actors[a["id"]]=a
            # Recognition for explicit constructive choices only. A result or
            # appearance alone cannot prove agreement, satisfaction or trust.
            signals.append((a["id"],r["date"],.12 if D.constructive(r["choice"],r.get("answer","")) else 0))
        feed.append(card(r,"decision","Decisão do treinador: "+r["title"],choice+" · Compromisso narrativo; não modifica o PES.",r["date"]))
        if r.get("answer"):
            feed.append({**card(r,"answer","Resposta individual do treinador",r["answer"],r["date"]),"private":True,"interpretation":I.interpret(r["answer"])})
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
    journey=season_objectives.trajectory(view,games,key,extra["evaluations"])
    feed.extend(journey["feed"])
    # The crisis is a continuing context, not a second forced meeting.
    # Relate a current board conversation to the fixed simulated reference
    # only when its anchor is not older than that reference. Never change choices.
    outlook=journey["expectation_cycles"]["current"]
    if outlook:
        for c in cases:
            if (c.get("audience")=="Diretoria" and c["kind"]=="dialogue" and c["status"]=="open"
                    and not c.get("parent") and c["anchor"]>=outlook["start"]):
                c["context"]+=f" Referência editorial de {outlook['competition']}: {outlook['wins']} vitória(s) em {outlook['played']}/5 resultados observados; referência da diretoria {outlook['board_target']}. Não é meta oficial."
    for c in cases:
        if (journey["pressure"] and c.get("audience")=="Diretoria" and c["kind"]=="dialogue"
                and c["status"]=="open" and not c.get("parent") and c["anchor"]>=journey["pressure"]["since"]):
            c["context"]+=" A cobrança esportiva simulada permanece em acompanhamento. Nenhuma decisão sobre o cargo foi registrada."
            if journey["pressure"]["risk"]:
                c.pop("editorial_source",None)
                c["detail"]="O recorte de resultados continua abaixo da referência simulada. Que prioridade mensurável você considera realista para os próximos compromissos?"
    return {"revision":journal["revision"],"cases":cases,"feed":feed,"availability":availability,"windows":windows,"observed":observed,"delta":extra["delta"],"previousDelta":extra["previousDelta"],"relationshipDelta":D.relationship_impact(signals,observed),"previousRelationshipDelta":D.relationship_impact(signals,games[-2]["date"] if len(games)>1 else None),"objectives":season_objectives.project(view,journal["rows"],extra),
            "relationships":D.relationships(actors,signals,games,max(now,observed)),
            "reputation":D.reputation(games,extra["evaluations"],now),
            "trajectory":{k:v for k,v in journey.items() if k!="feed"}}

def append(base,view,expected,case,choice,answer=""):
    with LOCK:
        old=read(base,view)
        if old["revision"]!=expected:raise Conflict("Acompanhamento alterado em outra aba. Recarregue.")
        require(isinstance(case,str) and isinstance(choice,str) and isinstance(answer,str) and len(answer)<=1000 and answer==answer.strip() and (choice!="free" or bool(answer)),"Escolha ou resposta inválida.")
        prior=next((r for r in old["rows"] if r["case"]==case),None)
        if prior:
            require(prior["choice"]==choice and prior.get("answer","")==answer,"Decisão já registrada.");return old
        live,_,_,_,observed,_,_=context(view)
        live.update({k:c for k,c in D.project(view,old["rows"],key)["cases"].items() if c["status"]=="open"})
        require(case in live and choice in live[case]["choices"],"Pauta ou resposta já não disponível.")
        c=live[case]
        rows=[*old["rows"],{"case":case,"kind":c["kind"],"choice":choice,"date":observed,"title":c["title"]}]
        if answer:rows[-1]["answer"]=answer
        if c.get("actor"):rows[-1]["actor_id"]=c["actor"]["id"]
        require(len(rows)<=16000,"Limite de decisões alcançado.")
        folder=base.parent/"mlu_sandbox_narrativa";folder.mkdir(exist_ok=True);safe_dir(folder)
        raw=json.dumps({"scope":scope(view),"rows":rows},ensure_ascii=False,separators=(",",":")).encode()
        require(len(raw)<=32_000_000,"Diário acima do limite.")
        fd,tmp=tempfile.mkstemp(prefix=".acompanhamento_",dir=folder)
        try:
            with os.fdopen(fd,"wb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
            if read(base,view)["revision"]!=expected:raise Conflict("Acompanhamento alterado antes de gravar.")
            os.replace(tmp,folder/FILE);saved=read(base,view);require(saved["revision"]==hash_bytes(raw),"Falha na conferência.")
            return saved
        finally:
            if os.path.exists(tmp):os.unlink(tmp)
