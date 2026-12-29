"""Projeção de diagnóstico parcial MLU_REMOTE 1.1. Sem OCR, canonização ou escrita."""
from datetime import date
from pathlib import Path
import math
import re
import unicodedata
import numeric_recovery as NR

STEMS=("01_central","02_escalacao","03_plano","04_estatisticas","05_notas","06_classificacao")
LABELS=("Central pré-jogo","Escalação","Plano de jogo","Estatísticas","Notas e MVP","Classificação")
CONTEXT={"date":"Data","venue":"Mando","kickoff":"Horário"}
STATS={"possession":"Posse de bola (%)","shots":"Finalizações (a gol)","fouls":"Faltas (impedimentos)","corners":"Escanteios","free_kicks":"Cobranças de falta","passes":"Passes (certos)","crosses":"Cruzamentos","interceptions":"Interceptações","tackles":"Desarmes","saves":"Defesas"}

def require(ok,msg):
    if not ok: raise ValueError(msg)

def key(value):
    return "".join(c for c in unicodedata.normalize("NFKD",str(value or "")).casefold() if c.isascii() and c.isalnum())

def confidence(value):
    return type(value) in (int,float) and math.isfinite(value) and 0<=value<=1

def from_raw_context(field, raw):
    """Extrai unicamente o token efetivamente presente. Nunca usa agenda como fonte."""
    if not isinstance(raw,str): return None
    vals=[]
    if field=="date":
        for d,m,y in re.findall(r"(?<!\d)(\d{1,2})\s*/\s*(\d{1,2})\s*/\s*(\d{4})(?!\d)",raw):
            try: vals.append(date(int(y),int(m),int(d)).isoformat())
            except ValueError: pass
    elif field=="venue":
        folded=key(raw)
        if "foradecasa" in folded: vals.append("away")
        if "emcasa" in folded: vals.append("home")
    elif field=="kickoff":
        vals=re.findall(r"(?<!\d)((?:[01]\d|2[0-3])\s*:\s*[0-5]\d)(?!\d)",raw)
        vals=[re.sub(r"\s+","",x) for x in vals]
    unique=list(dict.fromkeys(vals))
    return unique[0] if len(unique)==1 else None

def recovered_value(row):
    """Só promove candidato inequívoco da faixa ampliada. Bruto permanece imutável."""
    field=row.get("k")
    wide=row.get("wide_crop_candidate")
    if field not in CONTEXT or not isinstance(wide,dict) or row.get("conflict") is True: return None
    conf=wide.get("confidence")
    if not confidence(conf) or conf<.80: return None
    value=from_raw_context(field,wide.get("raw"))
    if value is None or value!=wide.get("normalized"): return None
    if row.get("normalized") not in (None,value): return None
    return value

def clean_match(row, threshold=.85):
    """Mesma verificação de concordância de identidade do extrator congelado."""
    if row is None or row.get("conflict") or row.get("normalized") is None: return False
    return any(isinstance(a,dict) and a.get("normalized")==row["normalized"]
               and confidence(a.get("confidence")) and a["confidence"]>=threshold
               and "non_latin_noise" not in a.get("normalization",[]) for a in row.get("attempts",[]))

def value_is_valid(kind,v,field=None):
    if v is None: return False
    if kind in ("int","rank","points","percent","signed","shirt"):
        return type(v) is int and ((-999<=v<=999) if kind=="signed" else (1<=v<=20) if kind=="rank" else (0<=v<=100) if kind=="percent" else (0<=v<=999))
    if kind=="rating": return type(v) in (int,float) and math.isfinite(v) and 0<=v<=10
    if kind=="pair": return isinstance(v,list) and len(v)==2 and all(type(x) is int and 0<=x<=999 for x in v) and (field == "fouls" or v[1]<=v[0])
    if kind=="form": return isinstance(v,str) and bool(re.fullmatch("[VED]{5}",v))
    if kind=="venue": return v in ("home","away")
    if kind=="date":
        try: return isinstance(v,str) and date.fromisoformat(v).isoformat()==v
        except ValueError: return False
    if kind=="time": return isinstance(v,str) and bool(re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d",v))
    if kind=="mvp": return isinstance(v,str) and bool(re.fullmatch(r"(home|away):([1-9]|1[01])",v))
    if kind=="captain": return type(v) is int and 1<=v<=11
    if kind=="lineup": return isinstance(v,dict) and isinstance(v.get("name"),str) and bool(v["name"].strip())
    if kind=="formation": return isinstance(v,str) and bool(re.fullmatch(r"[1-5](?:-[1-5]){2,4}",v)) and sum(map(int,v.split("-")))==10
    return isinstance(v,str) and bool(v.strip()) and len(v)<=100

def project(report, actual_prints, pins, report_sha, expected=None, *, allow_full=False, independent_audit=None):
    """Recebe somente JSON proveniente do relatório verificado no disco local."""
    require(isinstance(report,dict) and report.get("version")=="1.1" and report.get("remote_version")=="1.1" and report.get("command")=="ocr" and report.get("partial") is True,"Origem parcial incompatível.")
    require(report.get("revision")==4 and report.get("applied_matches")==2 and report.get("integrity_ok") is True and report.get("hashes_before")==pins and report.get("hashes_after")==pins,"Relatório parcial sem integridade.")
    require(report.get("prints")==actual_prints and 1<=len(actual_prints)<=(6 if allow_full else 5),"Relatório parcial de outro lote.")
    names={Path(n).stem:h for n,h in actual_prints.items()}
    require(set(names)<=set(STEMS),"Tipos de tela desconhecidos.")
    absent=[s for s in STEMS if s not in names]
    require(report.get("capture_count")==len(names) and report.get("missing_screen_roles")==absent and report.get("canonical_validated") is False and report.get("state_committed") is False,"Metadados parciais inconsistentes.")
    status=report.get("status")
    if status=="OCR_PARCIAL_BLOQUEADO":
        raise ValueError("MLU_OCR parcial bloqueado. Confira o relatório local.")
    require((status,report.get("exit_code")) in (("OCR_PARCIAL_CANDIDATOS_NAO_VALIDADOS",0),("OCR_PARCIAL_REVISAO_VISUAL_NECESSARIA",3)),"Status/código parcial incorreto.")
    d=report.get("partial_diagnostic")
    require(isinstance(d,dict) and d.get("kind")=="partial_ocr_diagnostic" and d.get("backend")=="RapidOCR local (OCR 4.4.1 congelado)","Diagnóstico RapidOCR ausente.")
    require(d.get("capture_count")==len(names) and d.get("present_screen_roles")==[s for s in STEMS if s in names] and d.get("missing_screen_roles")==absent,"Inventário OCR inconsistente.")
    require(d.get("canonical_validated") is False and d.get("state_committed") is False and d.get("canonical_preview") is None and d.get("state_writes")==0 and d.get("ollama_calls")==0,"Travas do diagnóstico violadas.")
    missing=d.get("missing_fields")
    required={"goals","goal_minutes","assists","substitutions","expected_points"}
    if "02_escalacao" in absent: required.update(("lineups","captains","starting_eleven"))
    if "03_plano" in absent: required.update(("formations","tactical_plan"))
    for stem,field in (("01_central","pre_match"),("04_estatisticas","final_stats"),("05_notas","player_ratings"),("05_notas","mvp"),("06_classificacao","standings_after")):
        if stem in absent: required.add(field)
    require(isinstance(missing,dict) and required<=set(missing) and all(v is None for v in missing.values()),"Lacunas não preservadas como null.")
    screens=d.get("screens"); issues=d.get("issues")
    require(isinstance(screens,dict) and set(screens)==set(names) and isinstance(issues,list),"Telas ou ressalvas incompatíveis.")
    require(bool(issues)==(report["exit_code"]==3) and all(isinstance(i,dict) and not i.get("fatal") for i in issues),"Ressalvas incompatíveis com o código de saída.")
    rows={}; sections=[]; count=0; total_seconds=0
    for s in STEMS:
        if s not in screens: continue
        sc=screens[s]
        require(isinstance(sc,dict) and sc.get("sha256")==names[s] and sc.get("filename") in actual_prints and Path(sc["filename"]).stem==s and sc.get("role")==STEMS.index(s),"Hash ou tipo da tela divergente.")
        require(type(sc.get("ocr_calls")) is int and sc["ocr_calls"]>=0 and type(sc.get("seconds")) in (int,float) and math.isfinite(sc["seconds"]) and sc["seconds"]>=0,"Contadores OCR inválidos.")
        total_seconds+=sc["seconds"]; count+=sc["ocr_calls"]
        require(isinstance(sc.get("rows"),list) and len(sc["rows"])<=200,"Campos OCR inválidos.")
        section={"role":s,"label":LABELS[STEMS.index(s)],"fields":[],"ocr_calls":sc["ocr_calls"],"seconds":sc["seconds"],"table_resolution":sc.get("table_resolution"),"unresolved_table":sc.get("unresolved_table")}
        for r in sc["rows"]:
            require(isinstance(r,dict) and isinstance(r.get("k"),str) and re.fullmatch(r"[a-zA-Z0-9_.]+",r["k"]) and len(r["k"])<=80 and isinstance(r.get("label"),str) and isinstance(r.get("kind"),str) and "raw" in r and "normalized" in r and isinstance(r.get("attempts"),list),"Campo OCR inválido.")
            id=s+":"+r["k"];require(id not in rows,"Campo OCR repetido.")
            recovered=recovered_value(r); original=r["normalized"]
            valid=value_is_valid(r["kind"],original,r["k"].rsplit(".",1)[-1])
            effective=recovered if recovered is not None else original if valid and not r.get("conflict") else None
            conf=r.get("confidence")
            # Low confidence is review only when significant. Syntax/semantic conflicts always explicit.
            review=effective is None or (recovered is None and (r.get("conflict") is True or (confidence(conf) and conf<.70)))
            f={"id":id,"key":r["k"],"label":r["label"],"kind":r["kind"],"raw":r["raw"],"normalized":original,
               "value":effective,"confidence":conf,"box":r.get("box"),"critical":r.get("critical") is True,
               "conflict":r.get("conflict") is True,"attempts":r["attempts"],"wide":r.get("wide_crop_candidate"),
               "level":"review" if review else "recovered" if recovered is not None else "candidate",
               "reason":str(r.get("reason","")),"role":s}
            options=[]
            for candidate in [original,*[a.get("normalized") for a in r["attempts"] if isinstance(a,dict)],recovered]:
                if value_is_valid(r["kind"],candidate,r["k"].rsplit(".",1)[-1]) and candidate not in options:options.append(candidate)
            f["options"]=options
            f["numeric_recrops"]=r.get("numeric_recrops")
            rows[id]=f;section["fields"].append(f)
        sections.append(section)
    require(count==d.get("ocr_calls") and d.get("ocr_count_complete") is True,"Contador OCR incompleto.")
    original_issues=[]
    for idx,i in enumerate(issues,1):
        role=i.get("role")
        require(type(role) is int and 0<=role<6 and STEMS[role] in names and isinstance(i.get("reason"),str),"Ressalva inválida.")
        stem=STEMS[role]; field=i.get("field"); id=stem+":"+field if isinstance(field,str) else None
        f=rows.get(id)
        # Only the explicit lack-of-primary-candidate issue is resolved by a sound wide crop.
        recovered=bool(f and f["level"]=="recovered" and i["reason"]=="Campo crítico sem candidato único")
        original_issues.append({"number":idx,"role":stem,"field":field,"field_id":id if f else None,
            "label":f["label"] if f else LABELS[role],"reason":i["reason"],"recovered":recovered})
        if f and not recovered:
            f["level"]="review"
            f["reason"]=i["reason"]
    def get(role,k):return rows.get(role+":"+k)
    def val(role,k):
        f=get(role,k);return f["value"] if f and f["level"]!="review" else None
    def needs(f,reason):
        if f: f["level"]="review";f["reason"]=reason
    # Integrity of match identity: compare distinct OCR surfaces, and the known fixture only
    # as a guard against cross-match mixups (never as extraction/fill).
    primary=[val(STEMS[0],side) for side in ("home","away")]
    keys=[key(x) for x in primary]
    identity_ok=all(keys) and keys[0]!=keys[1]
    if identity_ok:
        for role in (STEMS[3],STEMS[4],STEMS[5]):
            if role not in names:continue
            for side,k in zip(("home","away"),keys):
                actual=val(role,side+".team")
                if key(actual)!=k:
                    identity_ok=False;needs(get(role,side+".team"),"Identidade diverge da Central.")
    if expected and identity_ok and keys!=[key(expected["home"]),key(expected["away"])]:
        identity_ok=False
        for side in ("home","away"):needs(get(STEMS[0],side),"Identidade diverge da agenda R16; nenhum valor foi preenchido pela agenda.")
    if expected:
        for field,wanted in (("round",expected["round"]),("date",expected["date"]),("venue",expected["venue"])):
            actual=val(STEMS[0],field)
            if actual is not None and actual!=wanted:identity_ok=False;needs(get(STEMS[0],field),"Identidade da partida diverge da agenda; conferir.")
    # Score must concur across the two post-match screens; never infer from standings.
    score=None
    if identity_ok and all(s in names for s in (STEMS[3],STEMS[4])):
        a=[val(STEMS[3],x+".score") for x in ("home","away")]
        b=[val(STEMS[4],x+".score") for x in ("home","away")]
        if a==b and all(type(x) is int for x in a):score={"home":a[0],"away":a[1]}
        else:
            for stem in (STEMS[3],STEMS[4]):
                for side in ("home","away"):needs(get(stem,side+".score"),"Placar sem concordância entre as duas telas.")
    # Complementary recovery is separate from the immutable report/identity/score.
    # Never promote a field when the underlying screen identity is disputed.
    if identity_ok:
        audit_candidates=NR.independent_audit(independent_audit,actual_prints,*primary)
        for f in rows.values():
            if f["level"]!="review" or not NR.eligible(f["role"],f["key"],f["kind"]):continue
            recrop=NR.from_recrops(f.get("numeric_recrops"),f["kind"],f["id"].rsplit(".",1)[-1])
            audit=audit_candidates.get(f["id"])
            if recrop and audit and recrop["value"] != audit["value"]:
                f["reason"]="Recorte e auditoria divergem. Confira a captura."
                continue
            extra=recrop or audit
            if not extra or not value_is_valid(f["kind"],extra["value"],f["key"].rsplit(".",1)[-1]) or not NR.consistent_existing(f,extra["value"]):continue
            f.update(value=extra["value"],level="recovered",reason="Evidência numérica complementar; não canônica.",recovery=extra)
            if extra["value"] not in f["options"]:f["options"].append(extra["value"])
    mvp=None;marker=val(STEMS[4],"mvp")
    if identity_ok and isinstance(marker,str):
        match=re.fullmatch(r"(home|away):([1-9]|1[01])",marker)
        if match:
            side,j=match[1],int(match[2])-1
            name=val(STEMS[4],f"{side}.name.{j}");rating=val(STEMS[4],f"{side}.rating.{j}")
            if name is not None and rating is not None:mvp={"side":side,"name":name,"rating":rating,"marker":marker}
            else:needs(get(STEMS[4],"mvp"),"Selo localizado; nome ou nota precisa de conferência.")
    for issue in original_issues:
        if issue["recovered"] and rows[issue["field_id"]]["level"]!="recovered": issue["recovered"]=False
    review=[f for f in rows.values() if f["level"]=="review"]
    recovered=[f for f in rows.values() if f["level"]=="recovered"]
    return {"kind":"partial_review","report_sha256":report_sha,"capture_count":len(names),"missing_screen_roles":absent,"missing_fields":missing,
            "ocr_calls":count,"field_count":len(rows),"seconds":round(total_seconds,3),"sections":sections,
            "issues":original_issues,"review_fields":review,"recovered_fields":recovered,"identity_ok":bool(identity_ok),
            "context":{k:val(STEMS[0],k) for k in ("home","away","round","date","venue","kickoff","competition")},
            "score":score,"mvp":mvp,"stats":[{"label":label,**{side:val(STEMS[3],side+"."+k) for side in ("home","away")}} for k,label in STATS.items()],
            "standings":[{"side":side,**{k:val(STEMS[5],side+"."+k) for k in ("team","position","points","played","w","d","l","gf","ga","gd")}} for side in ("home","away")],
            "players":{side:[{k:val(STEMS[4],side+"."+k+"."+str(i)) for k in ("shirt","name","rating")} for i in range(11)] if STEMS[4] in names else [] for side in ("home","away")},
            "canonical_validated":False,"state_committed":False,"state_writes":0,"ollama_calls":0}
