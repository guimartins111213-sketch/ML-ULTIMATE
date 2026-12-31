"""Deterministic additional conversation episodes. No I/O, no official effects."""
from market_store import day, identity
from hashlib import sha256
import statement_intent as I

CHOICES={"reflect":"Explicar o contexto sem assumir uma meta",
         "commit":"Assumir a meta: pelo menos uma vitória nos próximos dois resultados",
         "listen":"Ouvir a avaliação e manter o acompanhamento",
         "free":"Responder livremente (sem meta presumida)"}
KEYS=("board","squad","dressing_room","fans","press")
LIMIT=.30
HALF_LIFE=10

# Fictional recurring interlocutors; never descriptions of real people.
# An actor key depends on role and stable identity, not browser/session/time.
PERSONAS={
    "Diretoria":(
        ("board_plan","Marina Torres","Planejamento","Pragmática: acompanha critérios e compromissos verificáveis."),
        ("board_sport","Caio Ribeiro","Futebol","Direto: busca continuidade esportiva sem prometer mudanças no elenco.")),
    "Imprensa":(
        ("press_analysis","Lia Campos","Jornal da Jornada","Analítica: compara resultados e retoma declarações anteriores."),
        ("press_reporter","Bruno Vale","Sala de Imprensa","Investigativo: pede exemplos e critérios, sem atribuir causas não observadas.")),
    "Torcida":(
        ("fans_voice","Nina Rocha","Voz da Arquibancada","Paciente: valoriza clareza e regularidade."),
        ("fans_debate","Davi Luz","Voz da Arquibancada","Exigente: questiona resultados sem acusações pessoais.")),
    "Comissão técnica":(
        ("staff","Comissão técnica","Preparação","Colaborativa: considera condições registradas, sem presumir disponibilidade."),)
}
PLAYER_STYLES=(
    ("Reflexivo: pergunta quais critérios orientarão a próxima avaliação.","Quais critérios vão orientar a sua próxima avaliação da minha participação?"),
    ("Direto: pede clareza sobre o espaço nas próximas partidas.","Como devo entender meu espaço nos próximos compromissos?"),
    ("Colaborativo: prefere conversar sobre preparação e oportunidades.","O que podemos acompanhar juntos na preparação para as próximas oportunidades?")
)
def actor(audience, occurrence=0, player=None, club=None):
    if audience=="Diretoria" and club and identity(club)=="internacional" and player is None:
        roles=(
          ("inter_board_president","Roberto Melo","Presidência","Pauta institucional: critérios de trabalho e confiança."),
          ("inter_board_football","Abel Braga","Direção técnica","Pauta esportiva: continuidade e critérios de avaliação."))
        k,name,role,style=roles[(occurrence//2)%2]
        return {"id":k,"name":name,"role":role,"style":style,"origin":"fiction","established":True}

    if player is not None:
        name=identity(player)
        digest=sha256(name.encode()).hexdigest()
        style,question=PLAYER_STYLES[int(digest[:8],16)%len(PLAYER_STYLES)]
        return {"id":"player:"+digest[:24],"name":player,"role":"Elenco","style":style,"question":question,"origin":"fiction"}
    options=PERSONAS[audience]
    k,name,role,style=options[(occurrence//2)%len(options)]
    return {"id":k,"name":name,"role":role,"style":style,"origin":"fiction"}

def recorded_actor(person,row):
    if not person:return None
    if person.get("established") and not row.get("actor_id"):
        # Legacy v1 rows recorded the institutional role, not a named individual.
        # Keep that memory independent of the newly attributed fictional dialogues.
        return {"id":"legacy:"+person["id"],"name":"Diretoria (registro anterior)","role":person["role"],
                "style":"Registro de função sem autoria individual confirmada.","origin":"fiction"}
    if row.get("actor_id") and row["actor_id"]!=person["id"]:
        # A rebuilt case must not silently transfer a saved interaction.
        return {"id":row["actor_id"],"name":"Interlocutor anterior","role":person["role"],
                "style":"Identidade anterior preservada; autoria atual não presumida.","origin":"fiction"}
    return person

def relationship_score(signals, now, who):
    # Long memory (35 career days); bounded. No inference of sentiment from text.
    return round(max(-2,min(2,sum(weight*2**(-age(now,date)/35)
                      for person,date,weight in signals if person==who and date<=now))),2)

def relationships(actors, signals, games, observed):
    current=observed
    past=next((g["date"] for g in reversed(games) if g["date"]<current),None)
    out=[]
    for who,a in actors.items():
        entries=[x for x in signals if x[0]==who and x[1]<=current]
        score=relationship_score(signals,current,who)
        previous=relationship_score(signals,past,who) if past else 0
        out.append({**a,"score":score,"trend":round(score-previous,2),
                    "interactions":len(entries),"last":max((x[1] for x in entries),default=None),
                    "standing":"Confiança em construção" if score>=.3 else "Cautela após compromisso" if score<=-.3 else "Em observação"})
    return sorted(out,key=lambda x:(-bool(x["last"]),x["role"],x["id"]))

def reputation(games, evaluations, observed):
    # Results and evaluated commitments, not a popularity survey or an official ranking.
    def score(asof):
        if not asof:return 0
        recent=[g for g in games if g["date"]<=asof][-12:]
        sports=sum({"V":.36,"E":0,"D":-.36}[g["result"]]*2**(-age(asof,g["date"])/35) for g in recent)
        promises=sum((.45 if success else -.45)*2**(-age(asof,date)/35) for date,success in evaluations if date<=asof)
        return round(max(-5,min(5,sports+promises)),2)
    current=score(observed)
    prior=next((g["date"] for g in reversed(games) if g["date"]<observed),None)
    done=[success for date,success in evaluations if date<=observed]
    return {"origin":"fiction","score":current,"trend":round(current-score(prior),2),
            "evaluated":len(done),"fulfilled":sum(done),"asof":observed,
            "standing":"Credibilidade em evolução" if current>=.5 else "Credibilidade sob avaliação" if current<=-.5 else "Trajetória em observação"}

def results(view):
    f=view["factual"];p=view["flow"]["ocr"].get("partial");n=f["next_match"]
    rows=[*f["history"],f["pending_match"]]
    if p and p.get("identity_ok") and p.get("score"):
        rows.append({**n,"result":{"final_score":p["score"]},"report_sha256":p["report_sha256"]})
        rows.extend(view["flow"]["continuous"]["matches"])
    assignments={}
    for f in view.get("calendar",{}).get("fixtures",[]):
        match=f.get("match")
        if match and f.get("competition") and match.get("id") and f.get("date")==match.get("date"):
            assignments.setdefault(match["id"],set()).add(f["competition"])
    out=[]
    for m in rows:
        score=m["result"]["final_score"];home=m["venue"]=="home"
        gf,ga=(score["home"],score["away"]) if home else (score["away"],score["home"])
        linked=assignments.get(m["match_id"],set())
        competition=m.get("competition") or (m.get("diagnostic") or {}).get("context",{}).get("competition")
        if not competition and len(linked)==1:competition=next(iter(linked))
        out.append({"id":m["match_id"],"date":m["date"],"round":m["round"],"gf":gf,"ga":ga,"competition":competition,
                    "opponent":m["away"] if home else m["home"],"source":m.get("report_sha256") or "match:"+m["match_id"],
                    "result":"V" if gf>ga else "D" if gf<ga else "E"})
    return sorted(out,key=lambda m:(m["date"],m["round"],m["id"]))

def age(now,then):
    return max(0,(day(now)-day(then)).days)

def dialogue_candidates(view,key):
    games=results(view);catalog={};last=None;last_index=-99;counts={};rare_index=-99;rare_date=None;win_run=0;featured_win_run=False
    # First post-R16 opportunity, then at least 3 accepted results and 9 career days apart.
    # No RNG, no wall clock, no generation from page visits, no forced crises.
    anchor=view.get("factual",{}).get("next_match",{}).get("match_id")
    boundary=next((i for i,m in enumerate(games) if m["id"]==anchor),len(games) if anchor else -1)
    for i,m in enumerate(games):
        if m["result"]=="V":win_run+=1
        else:win_run=0;featured_win_run=False
        if i<=boundary or i-last_index<3 or (last and age(m["date"],last)<9):continue
        recent=games[max(0,i-2):i+1];trend="".join(x["result"] for x in recent)
        if trend.count("D")>=2:
            audience="Diretoria";style="Pragmática: cobra critérios e evita promessas vagas."
            title="Reunião de avaliação com a diretoria"
            question="O recorte recente tem derrotas. Qual compromisso realista você assume para os próximos resultados?"
            severity=2;half=8;public=False
        elif m["result"]=="V":
            audience="Imprensa";style="Analítica: pede coerência e continuidade, não euforia."
            title="Entrevista sobre continuidade"
            question="A vitória contra "+m["opponent"]+" é uma referência positiva. Como pretende sustentar a evolução?"
            severity=1;half=7;public=True
        else:
            audience="Torcida";style="Exigente, mas paciente: valoriza clareza e evita cobranças pessoais."
            title="Pergunta da arquibancada"
            question="Depois do resultado contra "+m["opponent"]+", o que podemos esperar da próxima sequência?"
            severity=1.5;half=6;public=True
        count=counts.get(audience,0);counts[audience]=count+1
        if count%2:
            if audience=="Diretoria":
                title="Diretoria pede um plano de reação";question="Com base nos resultados recentes, como pretende medir a recuperação sem prometer uma mudança que ainda não aconteceu?"
            elif audience=="Imprensa":
                title="Entrevista: regularidade em discussão";question="O resultado contra "+m["opponent"]+" dá margem para continuidade. Que critério usará nas próximas duas partidas?"
            else:
                title="Arquibancada pergunta sobre prioridades";question="O recorte atual pede clareza. Qual será a prioridade nos próximos resultados?"
        person=actor(audience,count,club=view.get("career",{}).get("club"))
        if person["id"]=="press_reporter":
            question="O placar contra "+m["opponent"]+" é conhecido. Qual aspecto você pretende acompanhar para avaliar a continuidade do trabalho?"
        elif person["id"]=="board_sport":
            question="Que critério de acompanhamento esportivo considera adequado diante dos resultados recentes?"
        elif person["id"]=="fans_debate":
            question="Depois de enfrentar "+m["opponent"]+", o que a torcida pode acompanhar no próximo compromisso sem esperar garantias?"
        # A rare feature replaces (never adds to) a regular opportunity. It is
        # anchored to observed form, and is replay-stable / at least 6 games and
        # 24 days apart. No fabricated meeting, injury, quote or conflict.
        rare=False
        previous=games[max(0,i-3):i]
        if i-rare_index>=6 and (not rare_date or age(m["date"],rare_date)>=24) and len(previous)==3 and m["result"]=="V":
            if all(x["result"]!="V" for x in previous):
                rare=True;title="Pauta especial: uma vitória após o recorte sem vencer"
                question="Depois de três resultados disponíveis sem vitória, o placar contra "+m["opponent"]+" mudou. O que pretende consolidar a partir daqui?"
            elif all(x["result"]=="V" for x in previous) and not featured_win_run:
                rare=True;title="Pauta especial: continuidade em alta"
                featured_win_run=True
                question=str(win_run)+" vitórias seguidas nos registros disponíveis. O que vale preservar, mesmo que o próximo resultado seja diferente?"
            if rare:rare_index=i;rare_date=m["date"];featured_win_run=True
        k=key("dialogue",m["id"],m["source"])
        catalog[k]={"id":k,"kind":"dialogue","title":title,"detail":question,"actor":person,"rare":rare,
                    "context":"Resultados recentes: "+trend+" (V/E/D) · R"+str(m["round"])+". Cena inteiramente simulada.",
                    "anchor":m["date"],"anchor_match":m["id"],"source":m["source"],"audience":audience,
                    "personality":person["style"],"choices":{**CHOICES},"severity_base":severity,"half_life":half,"public":public}
        # Suppress only later routine slots in stable form. Keep all candidate
        # identities and historically saved decisions, including skipped slots.
        catalog[k]["quiet"]=not rare and count>=2 and len(set(trend))==1 and (count%4!=0 if trend=="VVV" else count%2==1) and trend!="DDD"
        last=m["date"];last_index=i
    return games,catalog

def contributions(items,asof):
    if not asof:return dict.fromkeys(KEYS,0)
    delta=dict.fromkeys(KEYS,0.0)
    for date,sign in items:
        if date>asof:continue
        decay=2**(-age(asof,date)/HALF_LIFE)
        for k,v in zip(KEYS,(.12,.04,.07,.11,.09)):
            delta[k]+=sign*v*decay
    return {k:round(max(-LIMIT,min(LIMIT,v)),2) for k,v in delta.items()}

def constructive(choice,answer):
    # Explicit choice or exact constructive free reply; no sentiment inference.
    return choice in ("reflect","listen","explain","communicate") or (
        choice=="free" and I.fold(answer).rstrip(".!") in
        ("assumo a responsabilidade pelo resultado","reconheco o trabalho do elenco",
         "elogio o trabalho do elenco","agradeco a conversa"))

def relationship_impact(signals,asof):
    """Small role-specific recognition for recorded constructive choices only.
    Evaluation signals already enter contributions; never count them twice.
    Deduplicate actor/day, cap each dimension and decay by career dates.
    """
    delta=dict.fromkeys(KEYS,0.0)
    if not asof:return delta
    for who,date in {(who,date) for who,date,weight in signals if weight==.12 and date<=asof}:
        who=who.removeprefix("legacy:")
        weights=({"board":.04} if who.startswith(("board","inter_board")) else
                 {"squad":.04,"dressing_room":.03} if who.startswith("player:") else
                 {"dressing_room":.04,"squad":.02} if who=="staff" else
                 {"fans":.04} if who.startswith("fans") else
                 {"press":.04} if who.startswith("press") else {})
        for k,v in weights.items():delta[k]+=v*2**(-age(asof,date)/21)
    return {k:round(min(.15,v),2) for k,v in delta.items()}

def authored_question(view,c):
    if c.get("parent") or c.get("rare"):return None
    q=view.get("editorial",{}).get("cycle",{}).get("questions",{}).get(c["anchor_match"],{})
    if q.get("source")!="qwen_prose":return None
    kind={"Diretoria":"board","Torcida":"fans","Elenco":"player"}.get(c["audience"])
    return q.get("conversation",{}).get(kind) if kind else q.get("text") if c["audience"]=="Imprensa" else None

def project(view,rows,key):
    games,catalog=dialogue_candidates(view,key)
    now=games[-1]["date"];saved={r["case"]:r for r in rows if r["kind"]=="dialogue"}
    for k,c in catalog.items():
        if k in saved:c["actor"]=recorded_actor(c["actor"],saved[k])
    active={};feed=[];impact=[];evaluated={};signals=[];evaluations=[]
    def card(k,suffix,c,date,title,body,private=False,phase="dialogue",kind="storylet"):
        return {"id":k+":"+suffix,"class":kind,"phase":phase,"title":title,"text":body,
                "date":date,"origin":"fiction","handoff":True,"audience":c["audience"],"actor":c["actor"],"private":private,**({"editorial_source":c["editorial_source"]} if c.get("editorial_source") else {})}
    # Explicit choice or exact standalone measurable free commitment; no inferred promises.
    # Only subsequent results after the decision date count; same-day ambiguity excluded.
    for k,r in saved.items():
        c=catalog.get(k)
        if not c or c.get("parent") or not (r["choice"]=="commit" or (r["choice"]=="free" and I.interpret(r.get("answer",""))["goal"]=="win_one_next_two")):continue
        later=[m for m in games if m["date"]>r["date"]][:2]
        hits=sum(m["result"]=="V" for m in later)
        if len(later)<2:
            evaluated[k]={"status":"monitoring","progress":str(hits)+"/1 vitória · "+str(len(later))+"/2 resultados"}
            continue
        done=later[-1];success=hits>=1
        evaluated[k]={"status":"resolved" if success else "reopened","progress":str(hits)+" vitória(s) em 2 resultados"}
        impact.append((done["date"],1 if success else -1))
        evaluations.append((done["date"],success))
        signals.append((c["actor"]["id"],done["date"],.65 if success else -.65))
        feed.append(card(k,"evaluation",c,done["date"],"Compromisso cumprido" if success else "Compromisso não cumprido",
                         "Meta escolhida: pelo menos uma vitória em dois resultados. "+str(hits)+" vitória(s) observada(s). Repercussão simulada; não atribui causalidade.",private=not c["public"],phase="followup" if success else "reopened"))
        if not success:
            follow=key("dialogue",k,"reopen")
            catalog[follow]={**c,"id":follow,"title":"Retomada do compromisso","detail":"A meta que você assumiu não foi atingida nas duas evidências seguintes. Como responde à cobrança?",
                             "context":"A meta anterior retorna uma única vez. Não implica crise ou punição.",
                             "anchor":done["date"],"anchor_match":done["id"],"source":done["source"],"severity_base":min(3,c["severity_base"]+.5),
                             "choices":{x:y for x,y in CHOICES.items() if x!="commit"},"parent":k,"rare":False}
    # All opportunities derive from immutable results. An expired unanswered scene is
    # never counted as a failure and creates no pressure.
    from bisect import bisect_left
    from collections import defaultdict
    history=defaultdict(list)
    for x in saved.values():
        actor_id=catalog.get(x["case"],{}).get("actor",{}).get("id")
        if actor_id:history[actor_id].append(x)
    for items in history.values():items.sort(key=lambda r:r["date"])
    dates={who:[r["date"] for r in items] for who,items in history.items()}
    for k,c in catalog.items():
        r=saved.get(k);a=age(now,c["anchor"])
        recent=sum(m["date"]>c["anchor"] for m in games)
        severity=round(c["severity_base"]*2**(-a/c["half_life"]),2)
        who=c["actor"]["id"];end=bisect_left(dates.get(who,[]),r["date"] if r else c["anchor"])
        previous=history[who][max(0,end-8):end]
        reference=I.interpret(previous[-1].get("answer","")) if previous else None
        if r:
            choice=CHOICES[r["choice"]]
            reply=r.get("answer","")
            signals.append((c["actor"]["id"],r["date"],.12 if constructive(r["choice"],reply) else 0))
            private=not c["public"]
            feed.append(card(k,"decision",c,r["date"],"Conversa do treinador: "+r["title"],
                             choice+" · FICÇÃO",private=private))
            if reply:
                feed.append({**card(k,"answer",c,r["date"],"Resposta do treinador: "+r["title"],reply,private=private,kind="dialogue_response"),"interpretation":{**I.interpret(reply),"relation":I.compare(I.interpret(reply),reference)}})
            result=evaluated.get(k)
            if result and result["status"]=="monitoring":
                active[k]={**c,"status":"monitoring","decision":choice,"answer":reply,"progress":result["progress"],"severity":severity}
            elif not result:
                feed.append(card(k,"response",c,r["date"],"Repercussão da conversa",
                                 I.reaction(reply,c["actor"],r["choice"],reference)+" Repercussão fictícia; sem nova meta esportiva.",private=private,
                                 kind="storylet" if private else "editorial_reaction"))
            continue
        if c.get("quiet") and not c.get("parent"):
            continue
        if recent>=2 or a>=2*c["half_life"]:
            expiry=next((m["date"] for i,m in enumerate([x for x in games if x["date"]>c["anchor"]]) if i>=1 or age(m["date"],c["anchor"])>=2*c["half_life"]),now)
            feed.append(card(k,"expired",c,expiry,"Pauta perdeu prioridade: "+c["title"],
                             "Cena simulada não respondida; nenhuma penalidade ou compromisso assumido.",private=not c["public"]))
            continue
        match=next(m for m in games if m["id"]==c["anchor_match"])
        relation=I.compare(reference,I.interpret(previous[-2].get("answer",""))) if len(previous)>=2 else "none"
        question=I.followup(reference,c["actor"],match["opponent"],relation,match["round"]) if reference else None
        if previous:
            prior=previous[-1];reference=prior.get("answer") or CHOICES[prior["choice"]]
            if len(reference)>180:reference=reference[:177]+"…"
            c={**c,"context":c["context"]+" Na conversa anterior deste interlocutor ("+prior["date"]+"), ficou registrada a posição: "+reference+". "+("A posição anterior serve de referência; nenhuma promessa implícita é inferida.")}
        prior_score=relationship_score([x for x in signals if x[1]<c["anchor"]],c["anchor"],c["actor"]["id"])
        # One natural follow-up, not a second generic question. Specific reopened
        # commitment prompts take precedence over lexical memory.
        if not c.get("parent") and not c.get("rare") and question:
            c={**c,"detail":question}
        elif not c.get("parent") and not c.get("rare") and prior_score<=-.3:
            c={**c,"detail":"Após a avaliação anterior, e com o resultado frente a "+next(m["opponent"] for m in games if m["id"]==c["anchor_match"])+", qual critério você considera realista?"}
        elif not c.get("parent") and not c.get("rare") and prior_score>=.3:
            c={**c,"detail":"Já temos uma posição anterior registrada. Que critério você pretende manter nos próximos resultados?"}
        elif not previous and (authored:=authored_question(view,c)):
            c={**c,"detail":authored,"editorial_source":"qwen_prose"}
        active[k]={**c,"status":"open","severity":severity}
        feed.append(card(k,"opened",c,c["anchor"],c["title"],c["detail"],private=not c["public"],kind="editorial_proposal" if c["public"] else "storylet"))
    return {"cases":active,"feed":feed,"delta":contributions(impact,now),
            "previousDelta":contributions(impact,games[-2]["date"] if len(games)>1 else None),
            "actors":{c["actor"]["id"]:c["actor"] for c in catalog.values()},
            "signals":signals,"evaluations":evaluations}
