"""Diagnóstico parcial: OCR verdadeiro nas telas existentes, sem build/commit."""
from __future__ import annotations

import argparse
import json
import re
import time
from pathlib import Path

# Em execução real, estes são os dois módulos 4.4.1 já congelados,
# copiados e verificados por MLU_REMOTE antes de iniciar o subprocesso.
from ocr_extract import ROLES, SIDES, scan, init, rec_only, normalize, key_name, clean_match
from studio_v2 import Studio, file_bytes, sha

STEMS = ("01_central","02_escalacao","03_plano","04_estatisticas","05_notas","06_classificacao")
EXTS = {".png", ".jpg", ".jpeg", ".webp"}


def inventory(folder):
    """Role index is derived from filename, never enumeration of a partial lot."""
    paths = {}
    for p in folder.iterdir():
        if p.suffix.lower() not in EXTS:
            continue
        if p.stem.casefold() not in STEMS:
            raise ValueError("Nome não reconhecido: " + p.name)
        role = STEMS.index(p.stem.casefold())
        if role in paths:
            raise ValueError("Tipo de tela duplicado: " + STEMS[role])
        paths[role] = p
    if not 1 <= len(paths) < 6:
        raise ValueError("Diagnóstico parcial aceita 1 a 5 capturas.")
    return paths


def alternate_central_context(runtime, bytes_, batch):
    """OCR de faixas mais amplas quando o layout 'fora de casa' muda de posição.
    Nunca seleciona uma data, hora ou mando pela agenda de referência.
    Guarda as leituras originais e a tentativa de faixa como candidatos separados.
    """
    engine, cv, np = runtime
    img = cv.imdecode(np.frombuffer(bytes_, dtype=np.uint8), cv.IMREAD_COLOR)
    if img.shape[:2] != (1080,1920):
        img = cv.resize(img,(1920,1080))
    start = time.perf_counter()
    observations = {}
    for k, box in (("footer",(300,542,1000,582)),("kickoff",(275,478,870,542))):
        x,y,u,v = box
        raw,conf = rec_only(engine,img[y:v,x:u].copy())
        observations[k] = {"raw":raw,"confidence":conf,"box":list(box)}
    batch["ocr_calls"] += 2
    batch["seconds"] = round(batch["seconds"] + time.perf_counter()-start,3)
    additions = {"date": [], "venue": [], "kickoff": []}
    f = observations["footer"]
    for s in re.findall(r"(?<!\d)\d{1,2}\s*/\s*\d{1,2}\s*/\s*\d{4}(?!\d)", f["raw"]):
        v, _ = normalize("date",s)
        if v is not None:
            additions["date"].append(v)
    folded=key_name(f["raw"]) or ""
    for key in ("foradecasa", "emcasa"):
        if key in folded:
            additions["venue"].append("away" if key=="foradecasa" else "home")
    for s in re.findall(r"(?<!\d)\d{1,2}\s*:\s*\d{2}(?!\d)", observations["kickoff"]["raw"]):
        v,_=normalize("time",s)
        if v is not None:
            additions["kickoff"].append(v)
    # No automatic override: the alternate is visible even if the legacy crop
    # produced a valid (but truncated) value. All are unvalidated candidates.
    for field, candidates in additions.items():
        row=next((r for r in batch["rows"] if r["k"]==field),None)
        if row is None:
            continue
        unique=list(dict.fromkeys(candidates))
        ev=observations["kickoff" if field=="kickoff" else "footer"]
        row["wide_crop_candidate"]={"raw":ev["raw"],"confidence":ev["confidence"],"box":ev["box"],
                                    "normalized":unique[0] if len(unique)==1 else None}
        row["level"]="individual"
        if len(unique)==1 and row["normalized"] is not None and row["normalized"]!=unique[0]:
            row["conflict"]=True
            row["reason"]="Faixa ampliada e recorte original divergem; conferir"
        elif len(unique)==1 and row["normalized"] is None:
            row["reason"]="Candidato da faixa ampliada disponível; conferir"
    batch["central_wide_observations"]=observations


def isolated_reads(studio, paths, runtime):
    found, issues = {}, []
    identity = None
    before = {}
    for role,p in sorted(paths.items()):
        b=file_bytes(p,16_000_000)
        before[role]=sha(b)
    if len(set(before.values()))!=len(before):
        raise ValueError("Capturas duplicadas.")
    for role,p in sorted(paths.items()):
        try:
            data=file_bytes(p,16_000_000)
            if sha(data)!=before[role]:
                raise ValueError("Captura alterada durante a leitura.")
            result=scan(runtime,role,data,None,None,identity,diagnostic=True)
            if role==0:
                resolution=result.get("table_resolution")
                unresolved=result.get("unresolved_table")
                if resolution:
                    identity=resolution["targets"]
                elif unresolved:
                    identity=unresolved.get("identity_read")
                try:
                    alternate_central_context(runtime,data,result)
                except Exception as e:
                    issues.append({"role":role,"reason":"Faixa ampliada: "+str(e)})
            result.update(role=role,screen=ROLES[role],filename=p.name,sha256=before[role])
            if result.get("unresolved_table"):
                u=result["unresolved_table"]
                issues.append({"role":role,"reason":"Tabela/identidade não resolvida; linhas não assumidas."})
                print("DIAGNÓSTICO",ROLES[role],u.get("message"),flush=True)
                for side,opt in u.get("options",{}).items():
                    print("CANDIDATO:",ROLES[role],side,json.dumps(opt,ensure_ascii=False),flush=True)
                for candidate in u.get("rows",[]):
                    print("CANDIDATO:",ROLES[role],"linha",candidate.get("row"),
                          json.dumps({"raw":candidate.get("raw"),"value":candidate.get("normalized"),"confidence":candidate.get("confidence")},ensure_ascii=False),flush=True)
            elif result.get("table_resolution"):
                print("DIAGNÓSTICO",ROLES[role],"linhas OCR",result["table_resolution"]["selected"],flush=True)
            # Never reconcile names against absent lineup. Retain independent OCR
            # exactly as produced, including empty and conflicting candidates.
            found[role]=result
            for row in result["rows"]:
                if row["critical"] and (row["normalized"] is None or row.get("conflict")):
                    issues.append({"role":role,"field":row["k"],"reason":"Campo crítico sem candidato único"} )
            print("LEITURA",ROLES[role],len(result["rows"]),"campos | OCR",result["ocr_calls"],"| segundos",result["seconds"],flush=True)
        except Exception as e:
            issues.append({"role":role,"reason":str(e),"fatal":True})
            print("BLOQUEADO:",ROLES[role],str(e),flush=True)
    def row(role,key):
        return next((r for r in found.get(role,{}).get("rows",[]) if r["k"]==key),None)
    for role in (1,2,3,4,5):
        if role not in found:
            continue
        for side in SIDES:
            a,b=row(0,side),row(role,side+".team")
            if not a or not b or not clean_match(a) or not clean_match(b) or key_name(a["normalized"])!=key_name(b["normalized"]):
                issues.append({"role":role,"field":side+".team","reason":"Identidade sem concordância limpa entre telas."})
    for side in SIDES:
        a,b=row(3,side+".score"),row(4,side+".score")
        if 3 in paths and 4 in paths and (not a or not b or a["normalized"] is None or b["normalized"] is None or a["normalized"]!=b["normalized"] or a.get("conflict") or b.get("conflict")):
            issues.append({"role":4,"field":side+".score","reason":"Placar sem concordância inequívoca entre telas."})
    for k in ("home","away","date","round","competition","venue","kickoff"):
        r=row(0,k)
        if r:
            print("CANDIDATO:", "Central",k,json.dumps({"value":r["normalized"],"raw":r["raw"],"wide":r.get("wide_crop_candidate")},ensure_ascii=False),flush=True)
    for role,keys in ((3,("home.score","away.score","home.possession","away.possession","home.shots","away.shots","home.passes","away.passes")),(4,("home.score","away.score","mvp")),(5,("home.team","away.team","home.position","away.position","home.points","away.points"))):
        for k in keys:
            r=row(role,k)
            if r:
                data={"value":r["normalized"]}
                if k!="mvp":
                    data["raw"]=r["raw"]
                elif isinstance(r["normalized"],str):
                    m=re.fullmatch(r"(home|away):([1-9]|1[01])",r["normalized"])
                    if m:
                        name=row(4,m[1]+".name."+str(int(m[2])-1))
                        rating=row(4,m[1]+".rating."+str(int(m[2])-1))
                        data.update(name_candidate=name["normalized"] if name else None,
                                    rating_candidate=rating["normalized"] if rating else None)
                print("CANDIDATO:",ROLES[role],k,json.dumps(data,ensure_ascii=False),flush=True)
    studio.verify()
    if any(sha(file_bytes(p,16_000_000))!=before[role] for role,p in paths.items()):
        raise ValueError("Captura alterada durante o diagnóstico.")
    missing=[i for i in range(6) if i not in paths]
    unavailable={"goals":None,"goal_minutes":None,"assists":None,"substitutions":None,
                 "expected_points":None}
    if 1 in missing:
        unavailable.update(lineups=None,captains=None,starting_eleven=None)
    if 2 in missing:
        unavailable.update(formations=None,tactical_plan=None)
    if 3 in missing:
        unavailable.update(final_stats=None)
    if 4 in missing:
        unavailable.update(player_ratings=None,mvp=None)
    if 5 in missing:
        unavailable.update(standings_after=None)
    if 0 in missing:
        unavailable.update(pre_match=None)
    # Even if identities and scores agree, this is not an approved match.
    report={"kind":"partial_ocr_diagnostic","backend":"RapidOCR local (OCR 4.4.1 congelado)",
            "capture_count":len(paths),"missing_screen_roles":[STEMS[i] for i in missing],
            "missing_fields":unavailable,"present_screen_roles":[STEMS[i] for i in sorted(paths)],
            "identity_candidates":identity,"issues":issues,
            "screens":{STEMS[i]:r for i,r in found.items()},
            "canonical_preview":None,"canonical_validated":False,"state_committed":False,
            "ollama_calls":0,"state_writes":0,
            "ocr_calls":sum(r["ocr_calls"] for r in found.values()),
            "ocr_count_complete":not any(e.get("fatal") for e in issues),
            "bindings":"somente candidatos/recortes; sem preencher lacunas e sem cálculo de expectativa"}
    print("DIAGNÓSTICO PARCIAL:",f"{len(found)}/{6} telas lidas; ausentes: "+", ".join(report["missing_screen_roles"]),flush=True)
    print("TOTAL",report["ocr_calls"],"leituras OCR |",len(issues),"ressalvas | 0 gravações de estado | 0 Ollama",flush=True)
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("sandbox","engine","schema","prints","output"):
        p.add_argument("--"+name,type=Path,required=True)
    a=p.parse_args()
    studio=Studio(a.sandbox,a.engine,a.schema)
    studio.verify()
    paths=inventory(a.prints)
    runtime=init()
    result=isolated_reads(studio,paths,runtime)
    # The path is a report in the remote wrapper's disposable directory.
    with a.output.open("x",encoding="utf-8") as f:
        json.dump(result,f,ensure_ascii=False,allow_nan=False,indent=2)
    return 2 if any(e.get("fatal") for e in result["issues"]) else 3 if result["issues"] else 0


if __name__=="__main__":
    raise SystemExit(main())
