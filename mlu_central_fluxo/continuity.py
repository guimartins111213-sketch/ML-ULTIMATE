"""Read-only projection of sequential, independent real capture batches.
A batch is not a round number. Chronology comes from the game, not the PC.
No canonical match creation, inferred values, or official writes.
"""
from pathlib import Path
import re
import partial_view
import review_core

FOLDER = "mlu_carreira_sandbox"
BATCHES = "lotes"
REPORT = "diagnostico.json"
# Canonical IDs retain the existing 001–999 names and grow without renaming.
# Twelve digits bound path input, not a season/record quota.
BATCH_PATTERN = r"(?:[0-9]{3}|[1-9][0-9]{3,11})"

def batch_names(root):
    return sorted((p.name for p in root.iterdir() if re.fullmatch(BATCH_PATTERN,p.name)), key=int)

CORE = {"01_central", "04_estatisticas", "05_notas"}

def require(ok, message):
    if not ok: raise ValueError(message)

def inventory(folder, C):
    C.safe_directory(folder)
    files = {}
    for p in sorted(folder.iterdir()):
        if p.suffix.lower() not in C.PRINT_EXTS: continue
        role = p.stem
        require(p.name == p.name.lower() and role in C.PRINT_STEMS, "Nome de captura inválido: " + p.name)
        require(role not in files, "Tipo de captura duplicado: " + role)
        b = C.safe_read(p, 16_000_000)
        digest = C.sha(b)
        # Validate basic file signature, not image content; the OCR decodes real images.
        valid = (p.suffix==".png" and b.startswith(b"\x89PNG\r\n\x1a\n") or
                 p.suffix in (".jpg",".jpeg") and b.startswith(b"\xff\xd8\xff") or
                 p.suffix==".webp" and b[:4]==b"RIFF" and b[8:12]==b"WEBP")
        require(valid, "Formato de imagem incompatível: " + p.name)
        files[role] = {"name":p.name,"role":role,"sha256":digest}
    require(len(files)<=6 and len({f["sha256"] for f in files.values()})==len(files), "Capturas duplicadas.")
    return list(files.values())

def ready_r16(ocr, expected):
    p = ocr.get("partial")
    return bool(p and p.get("identity_ok") is True and p.get("score") and
                p["context"].get("date")==expected["date"] and p["context"].get("venue")==expected["venue"] and
                p["context"].get("round")==expected["round"])

def load(base, C, protections, ocr, expected, forbidden):
    out = {"matches":[],"batches":[],"status":"awaiting", "next_batch":"001",
           "folder":FOLDER+"/"+BATCHES}
    if protections["mode"]!="lab_verified":
        out["status"]="reference_only";return out
    root=base.parent/FOLDER/BATCHES
    if not root.exists() and not root.is_symlink(): return out
    try:
        C.safe_directory(root)
        names=batch_names(root)
    except (ValueError,OSError) as e:
        out.update(status="blocked",message=str(e));return out
    seen=set(forbidden)|{f["sha256"] for f in ocr.get("files",[])}
    prev=expected["date"]
    anchored=ready_r16(ocr,expected)
    match_ids=set()
    halted=False
    for i,name in enumerate(names,1):
        row={"id":name,"status":"waiting","files":[]}
        out["batches"].append(row)
        try:
            require(name==f"{i:03d}","Falta lote anterior. Numere os lotes por ordem real dos jogos, sem lacunas.")
            folder=root/name
            files=inventory(folder,C);row["files"]=files
            if halted:
                row.update(status="queued",message="Capturas preservadas. Aguardando os lotes anteriores.")
                continue
            require(anchored,"R16 sem evidência coerente. Restabeleça a base antes de avançar.")
            require(CORE<=set(f["role"] for f in files),"Faltam Central pré-jogo, estatísticas ou notas/MVP.")
            hashes={f["name"]:f["sha256"] for f in files}
            require(not seen.intersection(hashes.values()),"Captura já utilizada em outra partida.")
            path=folder/REPORT
            if not path.exists() and not path.is_symlink():
                row["message"]="Aguardando processamento da fila OCR.";halted=True;continue
            b=C.safe_read(path,30_000_000); report=C.unpack(b)
            require(report.get("career_batch")==name,"Relatório pertence a outro lote.")
            p=partial_view.project(report,hashes,C.REMOTE_PINS,C.sha(b),allow_full=True)
            row["review_count"]=len(p["review_fields"])
            row["review_fields"]=[{k:f[k] for k in ("role","label","key","reason","value","options")} for f in p["review_fields"] if f["role"] in CORE]
            row["context"]=p["context"];row["score"]=p["score"]
            row["report_sha256"]=p["report_sha256"]
            requirements=review_core.required(p,prev)
            review_path=folder/review_core.FILE
            if review_path.exists() or review_path.is_symlink():
                raw=C.safe_read(review_path,100_000);review=C.unpack(raw)
                require(set(review)=={"schema","batch","report_sha256","prints","confirmed","values"} and
                        review["schema"]=="MLU_VISUAL_REVIEW_V1" and review["batch"]==name and
                        review["confirmed"] is True and review["report_sha256"]==p["report_sha256"] and
                        review["prints"]==hashes,"Revisão visual não corresponde às fontes originais.")
                p=review_core.resolve(p,prev,review["values"])
                p["ocr_report_sha256"]=p["report_sha256"]
                p["report_sha256"]=C.sha((p["ocr_report_sha256"]+":"+C.sha(raw)).encode("ascii"))
                row["visual_review"]=True
            elif requirements:
                row["required_review"]=requirements
                row["review_source_sha256"]=p["report_sha256"]
                row["diagnostic_ready"]=True
                row.update(status="review",message="Somente os campos críticos abaixo precisam de conferência visual.")
                halted=True
                continue
            ctx=p["context"];score=p["score"]
            # Only context and score are required to evaluate story rules. Missing
            # complementary data stays null; no schedule or table is used to fill it.
            missing=[label for field,label in (("round","rodada"),("date","data"),("venue","mando"),("home","mandante"),("away","visitante")) if ctx.get(field) is None]
            require(not missing,"Revisar campos de identidade: "+", ".join(missing))
            require(p["identity_ok"] and score is not None,"Identidade ou placar sem concordância entre as telas.")
            require(type(ctx["round"]) is int and 1<=ctx["round"]<=999,"Rodada inválida.")
            require(ctx["date"]>prev and int(ctx["date"][:4])-int(prev[:4]) in (0,1),"Data não posterior à última partida ou salto de ano.")
            if ctx["date"][:4]!=prev[:4]:
                require(any(f["id"]=="01_central:date" and f["value"]==ctx["date"] for f in (p.get("visual_review") or {}).get("fields",[])),
                        "Passagem de ano exige confirmação visual da data.")
            home,away=partial_view.key(ctx["home"]),partial_view.key(ctx["away"])
            require((home=="internacional") != (away=="internacional"),"Clube gerenciado não identificado.")
            require(ctx["venue"]==("home" if home=="internacional" else "away"),"Mando contradiz a identidade do clube.")
            require(all(type(score[x]) is int and 0<=score[x]<=99 for x in ("home","away")),"Placar inválido.")
            # The canonical club identity is explicit. Round labels can repeat in
            # postponed matches; dates/teams, not an assumed next round, anchor IDs.
            mid=f'{ctx["date"]}_r{ctx["round"]}_{home}_{away}'
            require(len(mid)<=110,"Identidade textual acima do limite.")
            require(mid not in match_ids,"Partida duplicada.")
            match_ids.add(mid)
            match={"match_id":mid,"round":ctx["round"],"date":ctx["date"],"home":ctx["home"],"away":ctx["away"],
                   "venue":ctx["venue"],"status":"ocr_partial","result":{"final_score":score},
                   "mvp":p["mvp"],"report_sha256":p["report_sha256"],"batch":name,
                   "capture_count":p["capture_count"],"files":files,"diagnostic":p}
            out["matches"].append(match)
            row.update(status="preview",message=("Prévia revisada visualmente • não aplicada." if p.get("visual_review") else "Prévia OCR coerente • não aplicada."),match_id=mid,round=ctx["round"],date=ctx["date"])
            seen.update(hashes.values());prev=ctx["date"]
        except (ValueError,OSError,TypeError,KeyError,AttributeError) as e:
            row.update(status="blocked",message=str(e));halted=True
    out["status"]="blocked" if any(r["status"] in ("blocked","review") for r in out["batches"]) else "awaiting" if halted else "ready" if out["matches"] else "awaiting"
    out["next_batch"]=f"{len(out['matches'])+1:03d}"
    return out
