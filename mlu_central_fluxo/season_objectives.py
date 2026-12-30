"""Read-only board assessment from observed evidence, not official season targets."""
import dialogue_layer as D

def project(view,rows,extra):
    games=D.results(view)
    recent=games[-5:]
    latest=games[-1]
    expectations={r["match_id"]:r["expectation"]["points"] for r in view["factual"]["history"]
                  if r.get("expectation",{}).get("origin")=="pre_match_user_confirmed"}
    def assessment(sample):
        if len(sample)<3:return 0
        weights=[2**(-D.age(sample[-1]["date"],g["date"])/14) for g in sample]
        # Confirmed expectations only; absence means a neutral observed-form benchmark,
        # not a guessed pre-match expectation. Draws without expectation are neutral.
        diffs=[(({"V":3,"E":1,"D":0}[g["result"]]-expectations[g["id"]])/3
                if g["id"] in expectations else {"V":.5,"E":0,"D":-.5}[g["result"]]) for g in sample]
        return round(max(-.30,min(.30,.30*sum(w*d for w,d in zip(weights,diffs))/sum(weights))),2)
    confidence=assessment(recent)
    previous=assessment(games[:-1][-5:])
    verified=[g for g in recent if g["id"] in expectations]
    comparisons=sum({"V":3,"E":1,"D":0}[g["result"]]-expectations[g["id"]] for g in verified)
    # Compare only the latest recorded price and budget of incoming active deals.
    market=view.get("market",{})
    comparable=[r for r in market.get("latest",[]) if r["direction"]=="in" and r["status"] not in ("refused","effective") and r["date"]<=latest["date"] and r["fee"] is not None and r["budget"] is not None]
    over=sum(r["fee"]>r["budget"] for r in comparable)
    evaluations=[r for r in extra["feed"] if r["id"].endswith(":evaluation")]
    active=sum(c.get("progress") is not None for c in extra["cases"].values())
    return {"origin":"fiction","asof":latest["date"],"official":"Não há objetivos oficiais de temporada registrados nas fontes atuais.",
            "confidence":confidence,"previous":previous,"pressure":"Atenção gradual" if confidence<-.04 else "Confiança gradual" if confidence>.04 else "Observação",
            "goals":[
                {"name":"Esportivo · regularidade","detail":f"{sum(g['result']!='D' for g in recent)}/{len(recent)} resultados sem derrota no recorte disponível. Não é meta de acesso ou título.","status":"observação"},
                {"name":"Expectativas pré-jogo confirmadas","detail":f"{len(verified)} comparação(ões) no recorte · saldo {comparisons:+.2f} ponto(s) frente à expectativa registrada." if verified else "Sem expectativa pré-jogo confirmada no recorte.","status":"evidência"},
                {"name":"Financeiro · cautela no mercado","detail":f"{over}/{len(comparable)} negociação(ões) com valor acima do orçamento informado para aquela negociação; não é saldo do clube." if comparable else "Sem comparação de orçamento e valor disponível. Nenhuma avaliação financeira presumida.","status":"observação"},
                {"name":"Institucional · compromissos","detail":f"{active} em acompanhamento · {sum(e['title']=='Compromisso cumprido' for e in evaluations)} cumprido(s) · {sum(e['title']=='Compromisso não cumprido' for e in evaluations)} não cumprido(s). Apenas metas explicitamente assumidas nesta camada.","status":"observação"}]}

def trajectory(view,games,key,evaluations=()):
    """Permanent replay of milestones and a bounded, explicitly simulated outlook.
    Year is the observed calendar year, not an inferred competition edition/title.
    """
    club=view["career"]["club"]
    institutional={"club":club,"manager":view["career"]["manager"],
                   "identity":"Internacional · continuidade institucional" if D.identity(club)=="internacional" else club,
                   "source":"Identidade da carreira; as expectativas e diálogos são simulados.",
                   "leaders":[D.actor("Diretoria",i,club=club) for i in (0,2)] if D.identity(club)=="internacional" else []}
    segments={};archive=[];pressure=None;last_end=-99;prior_year=None;feed=[]
    def mark(m,kind,token,title,body,refs):
        row={"id":key("trajectory",kind,token,m["id"]),"class":"storylet","phase":"board_trajectory" if kind in ("crisis","risk","recovery") else "career_milestone",
             "title":title,"text":body,"date":m["date"],"origin":"fiction",
             "audience":"Diretoria" if kind in ("crisis","risk","recovery") else "Imprensa",
             "historical":True,"sourceRefs":[g["source"] for g in refs]}
        archive.append(row);feed.append(row)
    for i,m in enumerate(games):
        year=m["date"][:4];competition=m.get("competition")
        if prior_year and prior_year!=year:
            mark(m,"year",year,"Novo ano de carreira: "+year,
                 "Primeiro resultado disponível em "+year+". A memória anterior permanece; não confirma encerramento de competição, renovação ou início oficial de temporada.",[m])
        prior_year=year
        if competition:
            k=(year,D.identity(competition))
            seg=segments.setdefault(k,{"year":year,"competition":competition,"games":[],"marks":set()})
            s=seg["games"];s.append(m)
            # Record only visible result sequences within one known competition/year.
            for n,kind,predicate,title in (
                (5,"wins",lambda x:x["result"]=="V","Cinco vitórias nos registros da competição"),
                (7,"unbeaten",lambda x:x["result"]!="D","Sete resultados sem derrota nos registros da competição")):
                if len(s)>=n and kind not in seg["marks"] and all(predicate(x) for x in s[-n:]):
                    seg["marks"].add(kind)
                    mark(m,kind,year+":"+k[1],title+" · "+competition,
                         "Reconhecimento editorial simulado do recorte observado de "+competition+" ("+year+"). Não confirma título, acesso, classificação ou ausência de jogos intermediários.",s[-n:])
        recent=[g for g in games[max(0,i-4):i+1] if D.age(m["date"],g["date"])<=35]
        loss=sum(x["result"]=="D" for x in recent)
        if pressure:
            after=games[pressure["index"]+1:i+1]
            if (len(after)>=2 and sum(x["result"]=="V" for x in after[-3:])>=2) or (len(after)>=4 and all(x["result"]!="D" for x in after[-4:]) and any(x["result"]=="V" for x in after[-4:])):
                mark(m,"recovery",pressure["id"],"Confiança em recuperação",
                     "Recorte posterior suficiente para registrar recuperação (duas vitórias em até três resultados ou quatro sem derrota com vitória). A pressão simulada é encerrada; não comprova decisão da diretoria.",after[-4:])
                pressure=None;last_end=i
            elif not pressure["risk"] and len(after)>=2 and loss>=4 and not any(x["result"]=="V" for x in after):
                pressure["risk"]=True
                mark(m,"risk",pressure["id"],"Continuidade do treinador em avaliação",
                     "A sequência disponível mantém a pressão. Risco de demissão exclusivamente narrativo: nenhuma decisão, prazo ou ameaça oficial registrada.",recent)
        elif len(recent)==5 and loss>=4 and not any(x["result"]=="V" for x in recent) and i-last_end>=6:
            pressure={"id":key("pressure",m["id"]),"index":i,"since":m["date"],"risk":False}
            mark(m,"crisis",pressure["id"],"Cobrança esportiva ganha prioridade",
                 "Quatro ou mais derrotas em cinco resultados observados, sem vitória no recorte. Avaliação institucional simulada, sem inventar conflito ou demissão.",recent)
    latest=games[-1]
    year=latest["date"][:4];comp=latest.get("competition")
    active=segments.get((year,D.identity(comp))) if comp else None
    # Dynamic targets are calibrated before the latest match. Unknown competitions
    # stay unknown and never borrow a table, league points or a cup classification.
    prior=[g for g in games[:-1] if comp and g.get("competition") and D.identity(g["competition"])==D.identity(comp)][-8:]
    wins=sum(g["result"]=="V" for g in prior)
    target=None;fan_target=None
    previous_date=games[-2]["date"] if len(games)>1 else None
    prior_reputation=D.reputation(games[:-1],evaluations,previous_date)["score"] if previous_date else 0
    if len(prior)>=3:
        # Shrink small samples to a neutral reference. Cross-year data is a prior,
        # not a statement about the current edition or squad.
        form=(wins+1)/(len(prior)+2)
        # A stronger established trajectory raises expectations gradually;
        # a slump does not make the bar zero. No invented season targets.
        target=max(1,min(4,round(5*form)+(1 if prior_reputation>=1.25 else 0)))
        fan_target=max(1,min(4,target+(1 if sum(g["result"]=="V" for g in games[:-1][-3:])==3 else 0)))
    general=games[-5:]
    fans="Apoio cauteloso"
    if len(general)>=3:
        if sum(g["result"]=="V" for g in general)>=3:fans="Expectativa de continuidade"
        elif sum(g["result"]=="D" for g in general)>=3:fans="Cobrança por reação"
    board="Observação"
    if pressure:board="Risco narrativo de demissão" if pressure["risk"] else "Pressão esportiva simulada"
    elif len(general)>=3 and sum(g["result"]=="V" for g in general)>=3:board="Confiança em crescimento"
    samples=[]
    for seg in segments.values():
        s=seg["games"];samples.append({"year":seg["year"],"competition":seg["competition"],"games":len(s),
                                      "wins":sum(g["result"]=="V" for g in s),"draws":sum(g["result"]=="E" for g in s),
                                      "losses":sum(g["result"]=="D" for g in s)})
    return {"origin":"fiction","institution":institutional,"year":year,"competition":comp,"samples":samples,
            "unknown":sum(not g.get("competition") for g in games),"board":board,"fans":fans,"target":target,
            "target_basis":len(prior),"fan_target":fan_target,"prior_reputation":prior_reputation,
            "target_note":"Referência simulada de vitórias em cinco resultados, calibrada antes do último placar; não é promessa nem meta oficial.",
            "pressure":({"since":pressure["since"],"risk":pressure["risk"]} if pressure else None),
            "archive":archive,"feed":feed}
