"""Durable editorial cycle on coherent sandbox previews, never on official state.

One immutable attempt identity per match shared with EDITORIAL_QWEN v1.
Read-only projection never calls a model or writes a file. Requests happen only
during explicit import/confirmation processing. No retries, including after crash.
"""
from __future__ import annotations
import hashlib,json,os,tempfile
import qwen_editorial as E
import narrative_store
import server_replay
import editorial_prose as P

SCHEMA="MLU_EditorialSelection_v2"
RECORD="MLU_EDITORIAL_CYCLE_V1"
QUESTIONS={
    "resultado":("Qual é sua avaliação do resultado?","O que este resultado indica para a preparação da próxima partida?"),
    "equilibrio":("Qual setor merece mais atenção na preparação?","Como pretende equilibrar a produção ofensiva e a proteção defensiva?"),
    "defesa":("Qual é a prioridade para a organização defensiva?","Como pretende trabalhar a proteção defensiva para o próximo compromisso?"),
    "regularidade":("O que precisa ser mantido para buscar regularidade?","Como pretende dar continuidade ao trabalho da equipe?"),
    "ataque":("Qual é a prioridade para a produção ofensiva?","Como pretende dar continuidade ao trabalho ofensivo?"),
}
REACTIONS={
    "cautela":("Reação simulada da torcida","Expectativa de acompanhar a evolução da equipe antes de tirar conclusões."),
    "cobranca":("Reação simulada da torcida","Nesta repercussão fictícia, o foco é a cobrança por evolução coletiva, sem atribuir erros a jogadores."),
    "confianca":("Reação simulada da torcida","Nesta repercussão fictícia, o foco é a confiança na continuidade do trabalho, sem presumir apoio real."),
}
REASONS={"disabled","transport","contract","interrupted","source_changed","ok"}

def require(ok,msg):
    if not ok:raise ValueError(msg)

def sporting(m):
    score=m["result"]["final_score"];side=m["venue"]
    require(side in ("home","away") and set(score)=={"home","away"} and all(type(x) is int and 0<=x<=99 for x in score.values()),"Resultado incoerente.")
    gf,ga=score[side],score["away" if side=="home" else "home"]
    return {"gf":gf,"ga":ga,"points":3 if gf>ga else 1 if gf==ga else 0,"outcome":"win" if gf>ga else "draw" if gf==ga else "loss"}

def allowed_reactions(m):
    outcome=sporting(m)["outcome"]
    return ["cautela","confianca"] if outcome=="win" else ["cautela","cobranca"]

def contract(m):
    return {"type":"object","additionalProperties":False,
      "required":["schema","match_id","source_sha256","focus","tone","reaction"],
      "properties":{"schema":{"const":SCHEMA},"match_id":{"const":m["match_id"]},
      "source_sha256":{"const":m["report_sha256"]},"focus":{"enum":E.choices(m)},
      "tone":{"enum":["direto","analise"]},"reaction":{"enum":allowed_reactions(m)}}}

def validate(s,m):
    c=contract(m)
    require(type(s) is dict and set(s)==set(c["required"]),"Campos da seleção fora do contrato.")
    for k,v in c["properties"].items():
        require(type(s[k]) is str and (s[k]==v["const"] if "const" in v else s[k] in v["enum"]),"Seleção fora do contrato: "+k)
    return s

def fallback(m):
    n=sporting(m)
    # Deterministic, stable across reload, based on the observed score only.
    key=int(hashlib.sha256(m["match_id"].encode()).hexdigest()[:8],16)
    main="defesa" if n["ga"]>=2 else "regularidade" if n["outcome"]=="win" else "equilibrio"
    return validate({"schema":SCHEMA,"match_id":m["match_id"],"source_sha256":m["report_sha256"],
       "focus":main,"tone":["direto","analise"][key%2],
       "reaction":allowed_reactions(m)[key%len(allowed_reactions(m))]},m)

def enriched_contract(m):
    c=contract(m)
    c["required"].append("prose")
    c["properties"]["prose"]=P.schema()
    return c

def payload(m,context=(),brief=None):
    factual={k:m[k] for k in ("match_id","date","round","home","away","venue","result","report_sha256")}
    return {"model":E.MODEL,"stream":False,"think":False,"format":enriched_contract(m),
      "options":{"temperature":0,"num_predict":900},
      "messages":[{"role":"system","content":"Você redige uma edição fictícia de futebol. Selecione os IDs permitidos e escreva as sete frases editoriais conforme o vocabulário e exemplos. Somente perguntas e opiniões prospectivas. Não atribua fatos, citações, emoções reais ou mudanças de estado; Python insere placar e memória verificada. Responda exclusivamente o JSON."},
      {"role":"user","content":E.json_bytes({"match":factual,"focus":{x:E.CATALOG[x][0] for x in E.choices(m)},
      "tone":{"direto":"manchete direta","analise":"manchete de análise"},"reaction":allowed_reactions(m),"prior_statement_categories":list(context),"public_context":brief or {},"language":P.guidance()}).decode()}]}

def prose_path(base,m):
    return path_for(base,m).with_suffix(".prose.json")

def read_prose(base,C,m,selection):
    """An optional sidecar; old installations can read the unchanged V1 record.
    Only expose text paired with a successfully accepted matching selection."""
    path=prose_path(base,m)
    if not path.exists() and not path.is_symlink():return None
    try:
        C.safe_directory(path.parent)
        obj=C.unpack(C.safe_read(path,100_000))
        require(type(obj) is dict and set(obj)=={"schema","selection","prose"} and obj["schema"]=="MLU_EditorialProse_v1" and obj["selection"]==selection,"Redação de outra fonte.")
        return P.validate(obj["prose"])
    except (ValueError,OSError,KeyError,TypeError,AttributeError):return None

def accepted_matches(view):
    # New accepted previews only; R16 and previous matches are never backfilled automatically.
    return [m for m in E.matches(view) if m.get("batch")]

def path_for(base,m):
    return E.folder(base)/E.filename(m)

def exists(base,m):
    p=path_for(base,m)
    return p.exists() or p.is_symlink()

def pending(base,view):
    return [m for m in accepted_matches(view) if not exists(base,m)]

def _validate_record(r,m):
    require(type(r) is dict,"Registro inválido.")
    # Respect v1 attempt markers already written; never call again for the same identity.
    require(r.get("model")==E.MODEL and r.get("match_id")==m["match_id"] and r.get("source_sha256")==m["report_sha256"],"Registro editorial de outra fonte.")
    if "schema" not in r:
        status=r.get("status")
        require(status in ("accepted","rejected","attempted"),"Marcador v1 inválido.")
        s=fallback(m)
        if status=="accepted":s["focus"]=E.validate(r["selection"],m)["focus"]
        return {"status":status,"selection":s,"attempt":True,"reason":"ok" if status=="accepted" else "interrupted" if status=="attempted" else "contract","legacy":True}
    require(set(r)=={"schema","status","model","match_id","source_sha256","attempt","reason","selection"} and r["schema"]==RECORD,"Formato de ciclo inválido.")
    status=r["status"];reason=r["reason"]
    require(status in ("accepted","rejected","attempted","deterministic") and reason in REASONS and type(r["attempt"]) is bool,"Estado de ciclo inválido.")
    require(r["attempt"]==(status!="deterministic"),"Tentativa incoerente.")
    require((status=="accepted" and reason=="ok") or (status=="attempted" and reason=="interrupted") or (status=="deterministic" and reason=="disabled") or (status=="rejected" and reason in ("transport","contract","source_changed")),"Motivo incoerente.")
    s=validate(r["selection"],m)
    require(status=="accepted" or s==fallback(m),"Fallback não verificável.")
    return {"status":status,"selection":s,"attempt":r["attempt"],"reason":reason,"legacy":False}

def read_record(base,C,m):
    path=path_for(base,m)
    if not exists(base,m):return None
    C.safe_directory(path.parent)
    return _validate_record(C.unpack(C.safe_read(path,100_000)),m)

def write_record(path,r,new):
    """Publish complete marker without overwrite, then atomic completion."""
    fd,tmp=tempfile.mkstemp(prefix=".ciclo_",dir=path.parent)
    try:
        with os.fdopen(fd,"wb") as out:
            out.write(E.json_bytes(r));out.flush();os.fsync(out.fileno())
        if new:os.link(tmp,path)
        else:os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def process_one(base,C,m,allow_qwen,transport=None):
    C.require(type(allow_qwen) is bool,"Modo editorial inválido.")
    v=C.project_reference(base)
    C.require(v["integrity"]["mode"]=="lab_verified","Laboratório necessário.")
    current=next((x for x in accepted_matches(v) if x["match_id"]==m["match_id"] and x["report_sha256"]==m["report_sha256"]),None)
    require(current is not None,"Partida ainda sem prévia coerente.")
    m=current
    if exists(base,m):return read_record(base,C,m)
    parent=base.parent/"mlu_carreira_sandbox";C.safe_directory(parent)
    root=E.folder(base);root.mkdir(exist_ok=True);C.safe_directory(root)
    path=path_for(base,m)
    r={"schema":RECORD,"model":E.MODEL,"match_id":m["match_id"],"source_sha256":m["report_sha256"],
       "attempt":allow_qwen,"status":"attempted" if allow_qwen else "deterministic",
       "reason":"interrupted" if allow_qwen else "disabled","selection":fallback(m)}
    # The marker is durable before ANY network call. A crash leaves a valid fallback
    # and consumes the attempt; concurrent processes cannot obtain a second one.
    try:write_record(path,r,True)
    except FileExistsError:return read_record(base,C,m)
    if not allow_qwen:return _validate_record(r,m)
    try:
        import statement_intent
        raw=(transport or E.local_call)(payload(m,statement_intent.editorial_context(base,v,m),statement_intent.editorial_brief(base,v,m)))
    except Exception:
        r.update(status="rejected",reason="transport")
    else:
        try:
            response=narrative_store.strict_json(raw.decode("utf8"))
            require(type(response) is dict and response.get("done") is True and response.get("model")==E.MODEL,"Modelo/resposta divergente.")
            result=narrative_store.strict_json(response["message"]["content"])
            require(type(result) is dict,"Resposta inválida.")
            prose=P.validate(result["prose"])
            selected=validate({k:v for k,v in result.items() if k!="prose"},m)
            if prose:
                # Write before completing the existing attempt marker. A crash
                # leaves only the deterministic fallback, never another call.
                write_record(prose_path(base,m),{"schema":"MLU_EditorialProse_v1","selection":selected,"prose":prose},True)
            r.update(status="accepted",reason="ok",selection=selected)
        except (ValueError,TypeError,KeyError,AttributeError,UnicodeError,OSError):
            r.update(status="rejected",reason="contract")
    # Never expose an editorial response if its source disappeared during the request.
    C.local_protections(base)
    v=C.project_reference(base)
    if not any(x["match_id"]==m["match_id"] and x["report_sha256"]==m["report_sha256"] for x in accepted_matches(v)):
        r.update(status="rejected",reason="source_changed",selection=fallback(m))
    write_record(path,r,False)
    return _validate_record(r,m)

def process_pending(base,C,allow_qwen,transport=None):
    """Run under the import lock. Failures of Ollama do not stop the sporting queue."""
    v=C.project_reference(base)
    out=[]
    for m in pending(base,v):
        try:
            r=process_one(base,C,m,allow_qwen,transport)
            print("EDITORIAL",m["match_id"],"|",r["status"],"|",r["reason"],"| tentativa registrada",int(r["attempt"]),flush=True)
            out.append(r)
        except (OSError,ValueError,KeyError,TypeError) as exc:
            # A storage/integrity error is not an Ollama retry. Stop this editorial
            # batch; the sporting preview is already preserved independently.
            print("EDITORIAL PENDENTE:",str(exc),flush=True)
            break
    return out

def project(base,C,view):
    """Pure projection of durable records and verified match evidence."""
    out={"model":E.MODEL,"matches":[],"items":[],"questions":{},"pending":0,"attempts":0,
         "summary":{"games":0,"wins":0,"draws":0,"losses":0,"points":0,"gf":0,"ga":0},
         "audit":{"status":"not_available"}}
    if view["integrity"]["mode"]!="lab_verified":return out
    for m in accepted_matches(view):
        n=sporting(m);summ=out["summary"]
        summ["games"]+=1;summ[{"win":"wins","draw":"draws","loss":"losses"}[n["outcome"]]]+=1
        for k in ("points","gf","ga"):summ[k]+=n[k]
        row={"match_id":m["match_id"],"report_sha256":m["report_sha256"],"batch":m["batch"],"round":m["round"],"date":m["date"],**n}
        # Stable question independent of model latency/status and never re-written.
        # Goal-specific followup in the shared story engine still takes precedence.
        q=fallback(m)
        out["questions"][m["match_id"]]={"text":QUESTIONS[q["focus"]][0 if q["tone"]=="direto" else 1],"source":"deterministic"}
        try:r=read_record(base,C,m)
        except (ValueError,OSError,TypeError,KeyError,AttributeError):
            out["matches"].append({**row,"status":"blocked","attempt":None,"reason":"Registro editorial divergente; não será sobrescrito."})
            continue
        if r is None:
            out["pending"]+=1;out["matches"].append({**row,"status":"pending","attempt":False});continue
        out["attempts"]+=int(r["attempt"])
        out["matches"].append({**row,**{k:r[k] for k in ("status","attempt","reason")}})
        s=r["selection"];source="qwen" if r["status"]=="accepted" else "deterministic"
        prose=read_prose(base,C,m,s) if source=="qwen" else None
        if prose:
            source="qwen_prose"
            out["questions"][m["match_id"]]={"text":prose["interview"],"source":source,
                "conversation":{k:prose[k] for k in ("board","player","fans")}}
        title,body=E.CATALOG[s["focus"]];rt,rb=REACTIONS[s["reaction"]]
        outcome={"win":"vitória","draw":"empate","loss":"derrota"}[n["outcome"]]
        title=(f"Após {outcome}: {title[0].lower()+title[1:]}" if s["tone"]=="direto" else f"{title} após {outcome}")
        score=m["result"]["final_score"]
        body=f'{m["home"]} {score["home"]}–{score["away"]} {m["away"]} (prévia não aplicada). '+(prose["analysis"] if prose else body)
        if prose:title=prose["headline"];rb=prose["reaction"]
        common={"date":m["date"],"match_id":m["match_id"],"origin":"fiction","source_refs":["ocr:"+m["report_sha256"]],"batch":m["batch"],"editorial_source":source,"editorial_status":r["status"],"focus":s["focus"],"tone":s["tone"],"reaction":s["reaction"]}
        out["items"] += [
          {**common,"id":"qwen_editorial:"+m["match_id"],"class":"qwen_editorial","title":title,"text":body,**({"proseText":prose["analysis"]} if prose else {})},
          {**common,"id":"editorial_reaction:"+m["match_id"],"class":"editorial_reaction","title":rt,"text":rb},
        ]
    if out["matches"]:
        try:
            raw=narrative_store.read(base)["raw"]
            out["audit"]=server_replay.verify(raw,view,base)
        except (ValueError,OSError,KeyError,TypeError):
            out["audit"]={"status":"blocked"}
    return out
