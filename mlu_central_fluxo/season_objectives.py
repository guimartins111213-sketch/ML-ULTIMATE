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
