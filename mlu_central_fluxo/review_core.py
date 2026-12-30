"""Review only the minimum match identity and score, using existing screens.
An operator's confirmation is a separate evidence source, not OCR or canonical data.
"""
from copy import deepcopy
from datetime import date
import re
import partial_view as P

FILE="revisao_visual.json"
CENT="01_central"
STATS="04_estatisticas"
NOTES="05_notas"
TABLE="06_classificacao"
LABELS={"home":"Mandante","away":"Visitante","round":"Rodada","date":"Data","venue":"Mando",
        "home.team":"Mandante","away.team":"Visitante","home.score":"Gols do mandante","away.score":"Gols do visitante"}
ROLES={CENT:"Central pré-jogo",STATS:"Estatísticas finais",NOTES:"Notas/MVP",TABLE:"Classificação"}

def require(ok,msg):
    if not ok:raise ValueError(msg)

def kind(key):
    return "team" if key in ("home","away","home.team","away.team") else "int" if key in ("round","home.score","away.score") else key

def value(key,v):
    k=kind(key)
    if k=="team":
        require(isinstance(v,str) and 1<=len(v.strip())<=80 and bool(P.key(v)) and not any(ord(c)<32 for c in v),"Nome de clube inválido.")
        return v.strip()
    if k=="int":
        if type(v) is str and re.fullmatch(r"[0-9]{1,3}",v):v=int(v)
        require(type(v) is int and (1<=v<=999 if key=="round" else 0<=v<=99),"Número inválido.")
        return v
    if k=="date":
        require(isinstance(v,str) and date.fromisoformat(v).isoformat()==v,"Data inválida; use AAAA-MM-DD.")
        return v
    if k=="venue":
        require(v in ("home","away"),"Mando inválido.")
        return v
    raise ValueError("Campo não permitido.")

def observations(p):
    fields={f["id"]:f for s in p["sections"] for f in s["fields"]}
    roles={s["role"] for s in p["sections"]}
    require({CENT,STATS,NOTES}<=roles,"Revisão exige as três capturas essenciais existentes.")
    def get(role,k):
        f=fields.get(role+":"+k)
        if not f or f["level"]=="review" or f["value"] is None:return None
        try:return value(k,f["value"])
        except (TypeError,ValueError):return None
    return fields,roles,get

def required(p, previous_date):
    fields,roles,get=observations(p)
    requests={}
    def add(role,k,reason):
        f=fields.get(role+":"+k,{})
        requests[role+":"+k]={"id":role+":"+k,"role":role,"label":LABELS[k],"screen":ROLES[role],
                             "kind":kind(k),"candidate":get(role,k),"reason":reason,
                             "options":f.get("options",[])}
    for k in ("round","date","venue","home","away"):
        if get(CENT,k) is None:add(CENT,k,"Campo da Central não lido com segurança.")
    for side in ("home","away"):
        primary=get(CENT,side)
        for role in (STATS,NOTES,TABLE):
            if role not in roles:continue
            v=get(role,side+".team")
            if primary is None or v is None or P.key(primary)!=P.key(v):
                # In conflicting observations each screen must be read independently
                # by the operator; never copy the candidate from another screen.
                add(CENT,side,"Identidade precisa de concordância entre as telas.")
                add(role,side+".team","Conferir nome nesta tela.")
    for side in ("home","away"):
        a,b=get(STATS,side+".score"),get(NOTES,side+".score")
        if a is None or b is None or a!=b:
            add(STATS,side+".score","Conferir o placar nesta tela.")
            add(NOTES,side+".score","Conferir o placar nesta tela.")
    d=get(CENT,"date")
    if d is not None and (d<=previous_date or d[:4]!=previous_date[:4]):
        add(CENT,"date","Mudança de ano ou data fora da sequência: confirme a data completa visível na captura (não presumir temporada).")
    h,a,venue=[get(CENT,k) for k in ("home","away","venue")]
    if h is not None and a is not None:
        if (P.key(h)=="internacional") == (P.key(a)=="internacional"):
            add(CENT,"home","Identidade do clube gerenciado incorreta.");add(CENT,"away","Identidade do clube gerenciado incorreta.")
            for role in (STATS,NOTES,TABLE):
                if role in roles:
                    add(role,"home.team","Conferir identidade nesta tela.");add(role,"away.team","Conferir identidade nesta tela.")
        elif venue is not None and venue!=("home" if P.key(h)=="internacional" else "away"):
            add(CENT,"venue","Mando não coincide com os clubes.")
    return list(requests.values())

def resolve(p,previous_date,values):
    req=required(p,previous_date)
    require(req and isinstance(values,dict) and set(values)=={r["id"] for r in req},"Confirme exatamente os campos críticos solicitados.")
    manual={k:value(k.split(":",1)[1],v) for k,v in values.items()}
    fields,roles,get=observations(p)
    def read(role,k):
        return manual.get(role+":"+k,get(role,k))
    ctx={**p["context"],**{k:read(CENT,k) for k in ("home","away","round","date","venue")}}
    require(all(ctx[k] is not None for k in ("home","away","round","date","venue")),"Informação essencial ausente.")
    home,away=P.key(ctx["home"]),P.key(ctx["away"])
    require(home!=away and (home=="internacional")!=(away=="internacional"),"Identidade do clube gerenciado não confere.")
    require(ctx["venue"]==("home" if home=="internacional" else "away"),"Mando inconsistente.")
    require(ctx["date"]>previous_date and int(ctx["date"][:4])-int(previous_date[:4]) in (0,1),
            "Data não pode avançar fora da sequência real ou saltar anos; preserve a ordem dos lotes.")
    if ctx["date"][:4]!=previous_date[:4]:
        require(CENT+":date" in manual,"Confirmação visual da passagem de ano obrigatória.")
    for role in (STATS,NOTES,TABLE):
        if role in roles:
            require(P.key(read(role,"home.team"))==home and P.key(read(role,"away.team"))==away,
                    "As telas não identificam o mesmo jogo. Não confirme capturas misturadas.")
    a={side:read(STATS,side+".score") for side in ("home","away")}
    b={side:read(NOTES,side+".score") for side in ("home","away")}
    require(a==b and all(type(v) is int for v in a.values()),"Placares das duas telas não coincidem.")
    out=deepcopy(p);out.update(context=ctx,score=a,identity_ok=True,
                              visual_review={"fields":[{"id":r["id"],"value":manual[r["id"]]} for r in req],"origin":"operator_visual"})
    # Complementary data, including MVP when identity was originally uncertain,
    # stays as provided by OCR. No player, goals, stats or standings are reconstructed.
    out["review_fields"]=[f for f in p["review_fields"] if f["id"] not in manual]
    return out
