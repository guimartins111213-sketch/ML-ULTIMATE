"""MLU Central C — visualização local, exclusivamente leitura.

Não importa motor, não chama Ollama, não aplica partidas. Capturas e OCR sob comando explícito no sandbox, diário opt-in separado.
A cópia de referência é idêntica ao estado congelado. Se instalado na raiz do
laboratório, os hashes reais do oficial e sandbox também são exigidos.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import mimetypes
import os
import re
from pathlib import Path
import stat
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import threading
from urllib.parse import urlsplit
import webbrowser
import partial_view
import narrative_store
import market_store
import squad_store
import career_handoff
import statement_intent
import calendar_store
import evidence_intake
import evidence_projection
import continuity
import capture_inbox
import server_replay
import qwen_editorial
import career_cycle

BASE = Path(__file__).absolute().parent
STATE_SHA = "69236c2ac01985e508ed1f7c08022427c7aff8f5c47ba22106f46858ea0cff58"
DRAFT_SHA = "5386bb5235013c730b113ddefd7a96fdc7707b49cd34029ed1c15dfee7719861"
LAB = "mlu_lab_etapa_3_2_ocr"
HISTORY = ["2027-06-12_r13_internacional_sao_bernardo", "2027-06-16_r14_maringa_internacional"]
REMOTE_PINS = {
    "official": STATE_SHA, "sandbox": STATE_SHA,
    "engine": "1e711d85ecfadb2112b65211a9de1c5540164c2c58e28e0b611ba8a6bf4c50da",
    "schema": "d2a8c397697969bc8af366fa53d19b6c4fa4c88ca8a5bd607ce4380a0be1bb9e",
    "studio": "feb4f68e036d0c7f7ed112f75ced1f30be43932d44ca7f25d73d28371e996051",
    "ocr": "5c01bbcf3a902f34df89f748f0a49e526ebe3186fd9d2510aaff7951e85baa64",
}
PRINT_STEMS = ("01_central","02_escalacao","03_plano","04_estatisticas","05_notas","06_classificacao")
PRINT_EXTS = {".png",".jpg",".jpeg",".webp"}
INDICATORS = {"board":"Diretoria","squad":"Elenco","dressing_room":"Vestiário","fans":"Torcida","press":"Imprensa"}
VERSION = "CARREIRA_CICLO"
PORT = 8769

def require(cond, msg):
    if not cond: raise ValueError(msg)

def safe_read(p, limit=8_000_000):
    for x in reversed((p,*p.parents)):
        z=x.lstat()
        require(not stat.S_ISLNK(z.st_mode) and not getattr(z,"st_file_attributes",0)&0x400,
                "Link ou junction recusado: "+x.name)
    require(stat.S_ISREG(p.lstat().st_mode),"Não é arquivo regular: "+p.name)
    with p.open("rb") as f: b=f.read(limit+1)
    require(len(b)<=limit,"Arquivo acima do limite: "+p.name)
    return b

def sha(b): return hashlib.sha256(b).hexdigest()
def unpack(b):
    def pairs(items):
        out={}
        for k,v in items:
            require(k not in out,"Chave JSON duplicada.")
            out[k]=v
        return out
    return json.loads(b.decode("utf-8-sig"),object_pairs_hook=pairs,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError("Número inválido.")))

def read_pinned(path, digest):
    b=safe_read(path); require(sha(b)==digest,"SHA-256 divergente: "+path.name); return b

def local_protections(base):
    root=base.parent
    official=root/"career_state.json"
    # No silent fallback if installed at the lab root or near an official state.
    if root.name.casefold()==LAB or official.exists() or official.is_symlink():
        sb=root/"sandbox_studio_v2"/"r15"/"career_state.json"
        db=root/"sandbox_studio_v2"/"r15"/"r15_studio_v2_draft.json"
        read_pinned(official,STATE_SHA);read_pinned(sb,STATE_SHA);read_pinned(db,DRAFT_SHA)
        return {"mode":"lab_verified","official_sha256":STATE_SHA,
                "label":"Estado local e cópia conferidos","checked":["career_state.json oficial","sandbox R15","rascunho R15"]}
    return {"mode":"reference_copy","official_sha256":None,"label":"Cópia de referência (não verifica o PC oficial)","checked":["cópia incluída","rascunho incluído"]}

def manifest_files(base):
    manifest=unpack(safe_read(base/"MANIFEST.json"))
    require(manifest.get("version")==VERSION,"Manifesto de outra versão.")
    data=manifest["files"]
    require(isinstance(data,dict),"Manifesto inválido.")
    for name,digest in data.items():
        path=Path(name)
        require(not path.is_absolute() and all(x not in (".","..") for x in path.parts)
                and "\\" not in name and ":" not in name,"Caminho inválido no manifesto.")
        read_pinned(base/path,digest)
    return data

def safe_directory(p):
    for x in reversed((p,*p.parents)):
        z=x.lstat()
        require(not stat.S_ISLNK(z.st_mode) and not getattr(z,"st_file_attributes",0)&0x400,
                "Link ou junction recusado: "+x.name)
    require(stat.S_ISDIR(p.lstat().st_mode),"Pasta inválida: "+p.name)
    return p

def verify_diagnostic(report, actual_prints):
    """Valida metadados do diagnóstico, nunca os candidatos como resultado."""
    require(isinstance(report,dict),"Relatório inválido.")
    require(report.get("version")=="1.0" and report.get("command")=="ocr"
            and report.get("studio")=="4.4.1 RC (diagnóstico, não 4.4.2)","Origem do relatório incompatível.")
    require(report.get("revision")==4 and report.get("applied_matches")==2
            and report.get("integrity_ok") is True
            and report.get("hashes_before")==REMOTE_PINS and report.get("hashes_after")==REMOTE_PINS,
            "Relatório sem integridade comprovada.")
    require(report.get("prints")==actual_prints,"Relatório não corresponde às seis capturas atuais.")
    status=report.get("status")
    if status=="OCR_CANDIDATOS_NAO_VALIDADOS":
        require(report.get("exit_code")==0,"Código de saída incompatível.")
        return "candidates","OCR concluído • candidatos ainda não validados."
    if status=="REVISAO_VISUAL_NECESSARIA":
        require(report.get("exit_code")==3,"Código de saída incompatível.")
        return "visual_review","OCR pede revisão visual. Nenhum placar foi assumido."
    if status=="OCR_BLOQUEADO":
        return "blocked","OCR bloqueado. Corrija a causa no Studio antes de gerar uma prévia."
    raise ValueError("Relatório sem diagnóstico utilizável.")

def ocr_status(base, protections, forbidden_hashes, expected=None):
    # Estado externo somente para leitura; a ausência de OCR não bloqueia a carreira.
    out={"status":"unavailable","label":"Aguardando capturas da R16","files":[],
         "report":None,"can_generate_result":False,"ocr_started_by_central":False,
         "source":"MLU_OCR (diagnóstico externo)","message":"O modo de referência não acessa o PC oficial."}
    if protections["mode"]!="lab_verified":return out
    remote=base.parent/"mlu_remote"
    folder=remote/"prints_r16"
    out.update(status="awaiting",message="Coloque as seis capturas originais em mlu_remote/prints_r16.")
    if not folder.exists() and not folder.is_symlink():return out
    try:
        safe_directory(folder)
        paths=sorted(p for p in folder.iterdir() if p.suffix.lower() in PRINT_EXTS)
        if not paths:return out
        require(len(paths)<=6,"Há mais de seis arquivos de imagem na pasta.")
        hashes={}
        for p in paths:
            require(p.stem.casefold() in PRINT_STEMS,"Nome de captura não reconhecido: "+p.name)
            require(not any(Path(k).stem==p.stem.casefold() for k in hashes),"Captura duplicada por tipo.")
            digest=sha(safe_read(p,16_000_000))
            require(digest not in forbidden_hashes,"Captura conhecida da R15 recusada.")
            require(digest not in hashes.values(),"Duas capturas têm o mesmo conteúdo.")
            hashes[p.name.lower()]=digest
        out["files"]=[{"name":k,"role":Path(k).stem,"sha256":v} for k,v in sorted(hashes.items())]
        if len(hashes)!=6:
            out.update(status="incomplete",label="Lote parcial",message=f"{len(hashes)}/6 arquivos presentes. Execute MLU_OCR para ler as capturas disponíveis.")
        else:
            out.update(status="ready",label="Seis arquivos presentes",message="Execute MLU_OCR. Os arquivos não foram interpretados pela Central.")
        reports=remote/"reports"
        if not reports.exists() and not reports.is_symlink():return out
        safe_directory(reports)
        candidates=sorted((p for p in reports.iterdir() if re.fullmatch(r"\d{8}_\d{6}_\d{6}_ocr\.json",p.name)),reverse=True)
        if not candidates:return out
        latest=candidates[0]
        report_bytes=safe_read(latest,30_000_000)
        report=unpack(report_bytes)
        if not isinstance(report,dict) or report.get("prints")!=hashes:
            out.update(status="stale",label="Diagnóstico desatualizado",message="O relatório mais recente não pertence a este lote. Execute MLU_OCR novamente.")
            return out
        if len(hashes)<6:
            audit=unpack(safe_read(base/"data/r16_auditoria_independente.json"))
            projected=partial_view.project(report,hashes,REMOTE_PINS,sha(report_bytes),expected,independent_audit=audit)
            out.update(status="partial_review",label="Diagnóstico parcial disponível",
                       message="Candidatos vinculados às capturas originais. Confira apenas as divergências; nenhum registro oficial será gerado.",
                       partial=projected)
        else:
            status,label=verify_diagnostic(report,hashes)
            out.update(status=status,label=label,message="Diagnóstico vinculado aos SHA-256 das capturas atuais. Ainda precisa de revisão/aceite real da 4.4.2.")
        out["report"]={"filename":latest.name,"status":report["status"],"time":str(report.get("time",""))[:64],
                       "exit_code":report.get("exit_code"),"integrity_ok":True,"sha256":sha(report_bytes)}
        return out
    except (OSError,ValueError,KeyError,TypeError) as exc:
        out.update(status="blocked",label="Diagnóstico bloqueado",message=str(exc),report=None)
        return out

def project_reference(base=BASE):
    protections=local_protections(base)
    s=unpack(read_pinned(base/"data/reference_state.json",STATE_SHA))
    d=unpack(read_pinned(base/"data/r15_draft.json",DRAFT_SHA))
    src=unpack(safe_read(base/"data/r15_sources.json"))
    require(s["state_revision"]==4 and s["history"]==HISTORY and set(s["processed_matches"])==set(HISTORY),"Base diferente da revisão 4.")
    require(set(s["indicators"])==set(INDICATORS),"Indicadores oficiais divergentes.")
    require(all(type(v) in (int,float) and -5<=v<=5 for v in s["indicators"].values()),"Valor oficial inválido.")
    require(d["sandbox_only"] is True and d["goals"] is None and d["match_id"] not in s["history"],"R15 não deve ser aplicada.")
    require(src["match_id"]==d["match_id"],"Evidência não pertence à R15.")
    next_match=src["next_match"]
    require(next_match["result"] is None and next_match["expected_points"] is None and next_match["frozen_pre_match"] is False,"R16 não pode ter resultado/expectativa inventados.")
    evidence=src["evidence"]
    require(len(evidence)==6 and len({e["sha256"] for e in evidence})==6,"Exige seis evidências distintas.")
    for e in evidence:
        require(e["role"] in {"central","escalacao","plano","estatisticas","notas","classificacao"} and e["url"]==f"/evidencias/{e['role']}.webp","Evidência inválida.")
        read_pinned(base/"web"/e["url"][1:],e["sha256"])
    official=[]
    for mid in s["history"]:
        m=s["processed_matches"][mid]; c=m["canonical"]
        # No new match calculation or mutation: read existing values.
        official.append({"match_id":mid,"date":c["date"],"round":int(c["round"]),"home":c["home"]["name"],
            "away":c["away"]["name"],"home_id":c["home"]["id"],"away_id":c["away"]["id"],
            "venue":"home" if c["home"]["id"]==s["club_id"] else "away","competition":"Brasileirão Série B" if c.get("competition_id")=="brasileirao_b" else c.get("competition_id"),
            "mode":c["mode"],"result":c["result"],"goals":c["goals"],"stats":c["stats"],
            "player_count":None if c["players"] is None else len(c["players"]),
            "status":"applied","official_revision":m["revision"],"sources":c["sources"],
            "expectation":{"points":m["expectation"]["expected_points"],"origin":m["expectation"]["origin"]}})
    r15={"match_id":d["match_id"],"round":d["round"],"date":d["date"],"home":d["home_team"],"away":d["away_team"],
         "venue":d["venue"],"competition":d["competition"],"mode":d["mode"],"status":"review","result":d["result"],"goals":d["goals"],"mvp":d["mvp"],
         "formations":d["formations"],"stats":d["stats"],
         "standings":d["standings_after"]["internacional"],"expectation":d["expectation_recovery"],
         "pre_match":src["pre_match"],"captains":src["captains"],"players":src["players"],
         "extra_stats":src["extra_stats"],"standings_detail":src["standings"],"evidence":evidence}
    # Explicit IDs and provenance; editorial question is proposal, not a claim.
    items=[
      {"id":"fact:"+r15["match_id"]+":mvp","class":"fact","title":"Alerrandro é o destaque do empate",
       "text":f"Nota {str(d['mvp']['rating']).replace('.',',')} e MVP no {d['result']['final_score']['home']} a {d['result']['final_score']['away']} diante da {d['away_team']}. O Inter tem {r15['standings']['points']} pontos na tabela do save.",
       "match_id":d["match_id"],"source_refs":["evidence:r15:notas","evidence:r15:classificacao"],"date":d["date"]},
      {"id":"question:"+r15["match_id"]+":defense","class":"editorial_proposal","title":"O que precisa melhorar depois dos três gols sofridos?",
       "text":"Pergunta proposta para a coletiva. Nenhuma resposta oficial registrada.",
       "match_id":d["match_id"],"source_refs":["evidence:r15:estatisticas"],"date":d["date"]},
    ]
    analysis={"id":"analysis:"+r15["match_id"]+":finishing",
       "class":"analysis","title":"Eficiência ofensiva, alerta defensivo",
       "text":f"O Inter marcou {r15['result']['final_score']['home']} gols em {r15['stats']['shots']['home']} finalizações; a Ferroviária teve {r15['stats']['shots']['away']} finalizações. A leitura editorial é que vale revisar a proteção defensiva, sem inferir lances não registrados.",
       "match_id":r15["match_id"],"source_refs":["evidence:r15:estatisticas"],"date":r15["date"]}
    flow={"phase":"post_match_review","review_match_id":r15["match_id"],"next_match_id":next_match["match_id"],
          "question_id":items[1]["id"],"response_id":"response:"+r15["match_id"]+":defense",
          "plan_id":"plan:"+next_match["match_id"],"analysis":analysis,
          "available_focus":[{"id":"defense","label":"Proteger a defesa"},{"id":"transition","label":"Transições rápidas pelas pontas"},{"id":"possession","label":"Controlar a posse"}],
          "ocr":ocr_status(base,protections,{e["sha256"] for e in evidence},next_match)}
    flow["continuous"]=continuity.load(base,sys.modules[__name__],protections,flow["ocr"],next_match,{e["sha256"] for e in evidence})
    view={"version":VERSION,"flow":flow,"career":{"club":"Internacional","manager":"Fábio Matias","season":s["season_id"]},
            "integrity":{**protections,"revision":4,"applied_matches":len(official),"reference_sha256":STATE_SHA,
                         "state_write_enabled":False,"ollama_enabled":False,"ocr_enabled":False},
            "factual":{"indicators":[{"id":k,"label":INDICATORS[k],"value":s["indicators"][k]} for k in INDICATORS],
                       "history":official,"pending_match":r15,"next_match":next_match},
            "editorial":{"items":items,"active_storylets":[],"writes_enabled":False,
                         "scope":"Propostas e respostas de sessão não alteram indicadores oficiais."}}
    # R16 legacy publication is preserved; later records are exposed once by the cycle.
    view["editorial"]["qwen_items"]=[x for x in qwen_editorial.public_items(base,view,sys.modules[__name__]) if x["batch"] is None] if protections["mode"]=="lab_verified" else []
    view["editorial"]["cycle"]=career_cycle.project(base,sys.modules[__name__],view)
    view["integrity"]["ollama_policy"]="explicit_import_once"
    view["integrity"]["editorial_attempts"]=view["editorial"]["cycle"]["attempts"]
    return view

def check(base=BASE):
    files=manifest_files(base)
    view=project_reference(base)
    print("MLU CARREIRA CICLO | estado oficial somente leitura")
    print(f"MANIFESTO: {len(files)} arquivos verificados")
    print(f"FONTE: {view['integrity']['label']}")
    print("REVISAO 4 | JOGOS APLICADOS 2 | R15/R16 NAO APLICADAS")
    print("0 chamadas OCR/Ollama | nenhuma operacao de escrita de estado")
    print("DIAGNOSTICO R16:",view["flow"]["ocr"]["status"],"|",view["flow"]["ocr"]["label"])
    p=view["flow"]["ocr"].get("partial")
    if p:
        print("RELATORIO:",view["flow"]["ocr"]["report"]["filename"])
        print("PARCIAL:",p["capture_count"],"capturas |",p["field_count"],"campos |",p["ocr_calls"],"leituras")
        for i in p["issues"]:
            print("RESSALVA",i["number"],i["role"],i["field"] or "",i["reason"],"|", "RECUPERADA" if i["recovered"] else "REVISAR")
        print("PENDENCIAS:",len(p["review_fields"]),"campos |",len(p["recovered_fields"]),"recuperados")
    print("LOTES CONTINUOS:",len(view["flow"]["continuous"]["matches"]),"previas |",view["flow"]["continuous"]["status"])
    print("RESULTADO: CENTRAL_CARREIRA_CICLO_OK")
    return view

MIMES={".html":"text/html; charset=utf-8",".js":"text/javascript; charset=utf-8",".css":"text/css; charset=utf-8",
       ".webp":"image/webp",".ttf":"font/ttf",".txt":"text/plain; charset=utf-8"}

def market_projection(base,view):
    dates=[m["date"] for m in [*view["factual"]["history"],view["factual"]["pending_match"],*view["flow"]["continuous"]["matches"]]]
    partial=view["flow"]["ocr"].get("partial")
    if partial and partial.get("identity_ok") and partial.get("score"):dates.append(partial["context"]["date"])
    journal=market_store.read(base,view)
    dates.extend(r["date"] for r in journal["rows"])
    return market_store.project(journal,max(dates))

def squad_projection(base,view):
    return squad_store.project(squad_store.read(base,view),market_store.read(base,view),squad_store.matches(view))

def handler_factory(base, port, file_manifest):
    worker=capture_inbox.Worker(base,sys.modules[__name__])
    routes={"/matchday.js":base/"web/matchday.js","/matchday.css":base/"web/matchday.css","/":base/"web/index.html","/index.html":base/"web/index.html","/app.css":base/"web/app.css","/app.js":base/"web/app.js","/storylets.js":base/"web/storylets.js","/narrative_memory.js":base/"web/narrative_memory.js"}
    for k in file_manifest:
        if k.startswith(("web/fonts/","web/evidencias/")) or k in {"web/editorial-"+name+".webp" for name in ("estadio","imprensa","torcida","vestiario")}:
            routes["/"+k[4:]]=base/k
    class Handler(BaseHTTPRequestHandler):
        server_version="MLU-Central-C-Memoria"
        def log_message(self,fmt,*args): pass
        def send_payload(self,status,body,mime,head=False):
            self.send_response(status)
            self.send_header("Content-Type",mime)
            self.send_header("Content-Length",str(len(body)))
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Referrer-Policy","no-referrer")
            self.send_header("X-Frame-Options","DENY")
            self.send_header("Content-Security-Policy","default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; img-src 'self'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
            self.end_headers()
            if not head:self.wfile.write(body)
        def respond(self,head=False):
            try:
                if self.headers.get("Host") not in (f"127.0.0.1:{port}",f"localhost:{port}"):
                    self.send_payload(403,b"Host recusado","text/plain",head); return
                if self.headers.get("Sec-Fetch-Site")=="cross-site":
                    self.send_payload(403,b"Origem recusada","text/plain",head);return
                path=urlsplit(self.path).path
                if path=="/api/career":
                    manifest_files(base)
                    r=project_reference(base)
                    try:r["market"]=market_projection(base,r)
                    except (ValueError,OSError,TypeError,KeyError) as exc:r["market"]={"error":str(exc),"rows":[],"latest":[],"feed":[],"pending":[]}
                    try:r["calendar"]=calendar_store.project(calendar_store.read(base,r),calendar_store.known_matches(r))
                    except (ValueError,OSError,TypeError,KeyError) as exc:r["calendar"]={"error":str(exc),"rows":[],"fixtures":[],"windows":[],"known":[]}
                    try:r["observations"]=evidence_projection.project(r)
                    except (ValueError,TypeError,KeyError,IndexError) as exc:r["observations"]={"observations":[],"review":[{"round":"—","reason":"Projeção indisponível: "+str(exc)}]}
                    try:r["squad"]=squad_projection(base,r)
                    except (ValueError,OSError,TypeError,KeyError) as exc:r["squad"]={"error":str(exc),"players":[],"matches":[],"feed":[],"pending":[]}
                    try:r["handoff"]=career_handoff.project(career_handoff.read(base,r),r)
                    except (ValueError,OSError,TypeError,KeyError) as exc:r["handoff"]={"error":str(exc),"cases":[],"feed":[],"availability":[],"windows":[]}
                    r["statement_memory"]=statement_intent.public_collectives(base,r)
                    self.send_payload(200,json.dumps(r,ensure_ascii=False,allow_nan=False).encode(),"application/json; charset=utf-8",head)
                elif path=="/api/importacao/status":
                    manifest_files(base)
                    r=worker.status()
                    self.send_payload(200,json.dumps(r,ensure_ascii=False).encode(),"application/json; charset=utf-8",head)
                elif path=="/api/continuity/audit":
                    manifest_files(base); v=project_reference(base)
                    raw=narrative_store.read(base)["raw"]
                    try:r=server_replay.verify(raw,v,base)
                    except ValueError as exc:r={"status":"blocked","reason":str(exc)}
                    self.send_payload(200,json.dumps(r,ensure_ascii=False).encode(),"application/json; charset=utf-8",head)
                elif path=="/api/narrative-memory":
                    manifest_files(base);project_reference(base)
                    r=narrative_store.read(base)
                    self.send_payload(200,json.dumps(r,ensure_ascii=False).encode(),"application/json; charset=utf-8",head)
                elif re.fullmatch(r"/r16-evidencias/(?:01_central|02_escalacao|03_plano|04_estatisticas|05_notas|06_classificacao)",path):
                    manifest_files(base)
                    v=project_reference(base); o=v["flow"]["ocr"]
                    role=path.rsplit("/",1)[1]
                    if o["status"]!="partial_review":
                        self.send_payload(404,b"Diagnostico parcial indisponivel","text/plain",head);return
                    entry=next((f for f in o["files"] if f["role"]==role),None)
                    if entry is None:
                        self.send_payload(404,b"Captura indisponivel","text/plain",head);return
                    f=base.parent/"mlu_remote"/"prints_r16"/entry["name"]
                    payload=safe_read(f,16_000_000)
                    require(sha(payload)==entry["sha256"],"Captura alterada.")
                    mime={".webp":"image/webp",".png":"image/png",".jpg":"image/jpeg",".jpeg":"image/jpeg"}[f.suffix.lower()]
                    self.send_payload(200,payload,mime,head)
                elif re.fullmatch(r"/carreira-evidencias/"+continuity.BATCH_PATTERN+r"/(?:01_central|02_escalacao|03_plano|04_estatisticas|05_notas|06_classificacao)",path):
                    manifest_files(base);v=project_reference(base);batch,role=path.split("/")[-2:]
                    row=next((r for r in v["flow"]["continuous"]["batches"] if r["id"]==batch),None)
                    entry=next((f for f in (row or {}).get("files",[]) if f["role"]==role),None)
                    if entry is None:
                        self.send_payload(404,b"Captura indisponivel","text/plain",head);return
                    f=base.parent/continuity.FOLDER/continuity.BATCHES/batch/entry["name"]
                    payload=safe_read(f,16_000_000)
                    require(sha(payload)==entry["sha256"],"Captura alterada.")
                    mime={".webp":"image/webp",".png":"image/png",".jpg":"image/jpeg",".jpeg":"image/jpeg"}[f.suffix.lower()]
                    self.send_payload(200,payload,mime,head)
                elif path in routes:
                    f=routes[path];name=f.relative_to(base).as_posix()
                    payload=read_pinned(f,file_manifest[name])
                    self.send_payload(200,payload,MIMES.get(f.suffix,"application/octet-stream"),head)
                else:self.send_payload(404,b"Nao encontrado","text/plain",head)
            except (ValueError,OSError,KeyError,TypeError) as exc:
                self.send_payload(409,json.dumps({"error":"Integridade bloqueada: "+str(exc)},ensure_ascii=False).encode(),"application/json; charset=utf-8",head)
        def do_GET(self):self.respond()
        def do_HEAD(self):self.respond(True)
        def blocked(self):self.send_payload(405,b"Somente leitura: metodo recusado","text/plain")
        def do_POST(self):
            if self.path in ("/api/importacao/capturas","/api/importacao/processar","/api/importacao/revisao"):
                return self.import_operation()
            if self.path=="/api/market":return self.market_operation()
            if self.path=="/api/squad":return self.squad_operation()
            if self.path=="/api/handoff":return self.handoff_operation()
            if self.path=="/api/calendar":return self.calendar_operation()
            if self.path=="/api/aux-ocr":return self.aux_operation()
            if self.path!="/api/narrative-memory":return self.blocked()
            try:
                host=self.headers.get("Host")
                require(host in (f"127.0.0.1:{port}",f"localhost:{port}") and self.headers.get("Origin")=="http://"+host and self.headers.get("Sec-Fetch-Site")!="cross-site" and self.headers.get("X-MLU-Memory")=="1","Origem de gravação recusada.")
                require(self.headers.get("Content-Type","").split(";")[0]=="application/json" and not self.headers.get("Transfer-Encoding"),"Formato de gravação recusado.")
                n=int(self.headers.get("Content-Length","0"));require(0<n<=narrative_store.ENVELOPE_LIMIT,"Tamanho de gravação inválido.")
                self.connection.settimeout(5)
                obj=unpack(self.rfile.read(n))
                require(type(obj) is dict and set(obj)=={"expected","raw"},"Operação narrativa inválida.")
                manifest_files(base);view=project_reference(base)
                r=narrative_store.write(base,obj["expected"],obj["raw"],view)
                local_protections(base)
                self.send_payload(200,json.dumps(r,ensure_ascii=False).encode(),"application/json; charset=utf-8")
            except narrative_store.Conflict as exc:
                self.send_payload(409,json.dumps({"error":str(exc),"conflict":True},ensure_ascii=False).encode(),"application/json; charset=utf-8")
            except (OSError,ValueError,TypeError,KeyError,OverflowError) as exc:
                self.send_payload(400,json.dumps({"error":str(exc)},ensure_ascii=False).encode(),"application/json; charset=utf-8")
        def market_operation(self):
            try:
                host=self.headers.get("Host")
                require(host in (f"127.0.0.1:{port}",f"localhost:{port}") and self.headers.get("Origin")=="http://"+host and self.headers.get("Sec-Fetch-Site")!="cross-site" and self.headers.get("X-MLU-Market")=="1","Origem recusada.")
                require(self.headers.get("Content-Type","").split(";")[0]=="application/json" and not self.headers.get("Transfer-Encoding"),"Formato recusado.")
                n=int(self.headers.get("Content-Length","0"));require(0<n<=12000,"Tamanho inválido.")
                self.connection.settimeout(5);raw=self.rfile.read(n);require(len(raw)==n,"Envio incompleto.")
                obj=unpack(raw);require(type(obj) is dict and set(obj)=={"expected","deal","row"},"Operação inválida.")
                manifest_files(base);view=project_reference(base)
                require(view["integrity"]["mode"]=="lab_verified","Registro permitido apenas no laboratório verificado.")
                market_store.append(base,view,obj["expected"],obj["deal"],obj["row"])
                local_protections(base)
                r=market_projection(base,view)
                self.send_payload(200,json.dumps(r,ensure_ascii=False).encode(),"application/json; charset=utf-8")
            except market_store.Conflict as exc:
                self.send_payload(409,json.dumps({"error":str(exc),"conflict":True},ensure_ascii=False).encode(),"application/json; charset=utf-8")
            except (ValueError,OSError,TypeError,KeyError,OverflowError) as exc:
                self.send_payload(400,json.dumps({"error":str(exc)},ensure_ascii=False).encode(),"application/json; charset=utf-8")
        def squad_operation(self):
            try:
                host=self.headers.get("Host")
                require(host in (f"127.0.0.1:{port}",f"localhost:{port}") and self.headers.get("Origin")=="http://"+host and self.headers.get("Sec-Fetch-Site")!="cross-site" and self.headers.get("X-MLU-Squad")=="1","Origem recusada.")
                require(self.headers.get("Content-Type","").split(";")[0]=="application/json" and not self.headers.get("Transfer-Encoding"),"Formato recusado.")
                n=int(self.headers.get("Content-Length","0"));require(0<n<=12000,"Tamanho inválido.")
                self.connection.settimeout(5);raw=self.rfile.read(n);require(len(raw)==n,"Envio incompleto.")
                obj=unpack(raw);require(type(obj) is dict and set(obj)=={"expected","row"},"Operação inválida.")
                manifest_files(base);view=project_reference(base)
                require(view["integrity"]["mode"]=="lab_verified","Registro permitido apenas no laboratório verificado.")
                market_store.read(base,view)
                squad_store.append(base,view,obj["expected"],obj["row"])
                local_protections(base)
                r=squad_projection(base,view)
                self.send_payload(200,json.dumps(r,ensure_ascii=False).encode(),"application/json; charset=utf-8")
            except squad_store.Conflict as exc:
                self.send_payload(409,json.dumps({"error":str(exc),"conflict":True},ensure_ascii=False).encode(),"application/json; charset=utf-8")
            except (ValueError,OSError,TypeError,KeyError,OverflowError) as exc:
                self.send_payload(400,json.dumps({"error":str(exc)},ensure_ascii=False).encode(),"application/json; charset=utf-8")
        def handoff_operation(self):
            try:
                host=self.headers.get("Host")
                require(host in (f"127.0.0.1:{port}",f"localhost:{port}") and self.headers.get("Origin")=="http://"+host and self.headers.get("Sec-Fetch-Site")!="cross-site" and self.headers.get("X-MLU-Handoff")=="1","Origem recusada.")
                require(self.headers.get("Content-Type","").split(";")[0]=="application/json" and not self.headers.get("Transfer-Encoding"),"Formato recusado.")
                n=int(self.headers.get("Content-Length","0"));require(0<n<=12000,"Tamanho inválido.")
                self.connection.settimeout(5);raw=self.rfile.read(n);require(len(raw)==n,"Envio incompleto.")
                obj=unpack(raw);require(type(obj) is dict and set(obj) in ({"expected","case","choice"},{"expected","case","choice","answer"}),"Operação inválida.")
                manifest_files(base);view=project_reference(base)
                require(view["integrity"]["mode"]=="lab_verified","Registro permitido apenas no laboratório verificado.")
                view["market"]=market_projection(base,view)
                view["squad"]=squad_projection(base,view)
                view["calendar"]=calendar_store.project(calendar_store.read(base,view),calendar_store.known_matches(view))
                career_handoff.append(base,view,obj["expected"],obj["case"],obj["choice"],obj.get("answer",""))
                local_protections(base)
                r=career_handoff.project(career_handoff.read(base,view),view)
                self.send_payload(200,json.dumps(r,ensure_ascii=False).encode(),"application/json; charset=utf-8")
            except career_handoff.Conflict as exc:
                self.send_payload(409,json.dumps({"error":str(exc),"conflict":True},ensure_ascii=False).encode(),"application/json; charset=utf-8")
            except (ValueError,OSError,TypeError,KeyError,OverflowError) as exc:
                self.send_payload(400,json.dumps({"error":str(exc)},ensure_ascii=False).encode(),"application/json; charset=utf-8")
        def calendar_operation(self):
            try:
                host=self.headers.get("Host")
                require(host in (f"127.0.0.1:{port}",f"localhost:{port}") and self.headers.get("Origin")=="http://"+host and self.headers.get("Sec-Fetch-Site")!="cross-site" and self.headers.get("X-MLU-Calendar")=="1","Origem recusada.")
                require(self.headers.get("Content-Type","").split(";")[0]=="application/json" and not self.headers.get("Transfer-Encoding"),"Formato recusado.")
                n=int(self.headers.get("Content-Length","0"));require(0<n<=12000,"Tamanho inválido.")
                self.connection.settimeout(5);raw=self.rfile.read(n);require(len(raw)==n,"Envio incompleto.")
                obj=unpack(raw);require(type(obj) is dict and set(obj)=={"expected","row"},"Operação inválida.")
                manifest_files(base);view=project_reference(base)
                require(view["integrity"]["mode"]=="lab_verified","Registro permitido apenas no laboratório verificado.")
                calendar_store.append(base,view,obj["expected"],obj["row"])
                local_protections(base)
                r=calendar_store.project(calendar_store.read(base,view),calendar_store.known_matches(view))
                self.send_payload(200,json.dumps(r,ensure_ascii=False).encode(),"application/json; charset=utf-8")
            except calendar_store.Conflict as exc:
                self.send_payload(409,json.dumps({"error":str(exc),"conflict":True},ensure_ascii=False).encode(),"application/json; charset=utf-8")
            except (ValueError,OSError,TypeError,KeyError,OverflowError) as exc:
                self.send_payload(400,json.dumps({"error":str(exc)},ensure_ascii=False).encode(),"application/json; charset=utf-8")
        def aux_operation(self):
            try:
                host=self.headers.get("Host")
                require(host in (f"127.0.0.1:{port}",f"localhost:{port}") and self.headers.get("Origin")=="http://"+host and self.headers.get("Sec-Fetch-Site")!="cross-site" and self.headers.get("X-MLU-Aux")=="1","Origem recusada.")
                require(self.headers.get("Content-Type","").split(";")[0]=="application/octet-stream" and not self.headers.get("Transfer-Encoding"),"Formato recusado.")
                n=int(self.headers.get("Content-Length","0"));require(12<=n<=capture_inbox.MAX_IMAGE,"Tamanho inválido.")
                self.connection.settimeout(30);raw=self.rfile.read(n);require(len(raw)==n,"Envio incompleto.")
                manifest_files(base);project_reference(base)
                r=evidence_intake.inspect(base,sys.modules[__name__],raw)
                local_protections(base)
                self.send_payload(200,json.dumps(r,ensure_ascii=False).encode(),"application/json; charset=utf-8")
            except (OSError,ValueError,TypeError,KeyError,OverflowError) as exc:
                self.send_payload(400,json.dumps({"error":str(exc)},ensure_ascii=False).encode(),"application/json; charset=utf-8")
        def import_operation(self):
            try:
                host=self.headers.get("Host")
                require(host in (f"127.0.0.1:{port}",f"localhost:{port}") and self.headers.get("Origin")=="http://"+host and self.headers.get("Sec-Fetch-Site")!="cross-site" and self.headers.get("X-MLU-Import")=="1","Origem de importação recusada.")
                require(not self.headers.get("Transfer-Encoding"),"Formato de envio recusado.")
                n=int(self.headers.get("Content-Length","0"))
                mime=self.headers.get("Content-Type","").split(";")[0]
                self.connection.settimeout(30)
                manifest_files(base);project_reference(base)
                if self.path.endswith("/capturas"):
                    require(mime=="application/octet-stream","Formato de capturas recusado.")
                    target,files=capture_inbox.read_frame(self.rfile,n,sys.modules[__name__])
                    r=capture_inbox.ingest(base,sys.modules[__name__],target,files)
                else:
                    require(mime=="application/json" and 0<n<=100_000,"Formato de operação recusado.")
                    raw=self.rfile.read(n);require(len(raw)==n,"Envio incompleto.")
                    body=unpack(raw)
                    if self.path.endswith("/processar"):
                        require(type(body) is dict and (body=={} or set(body)=={"qwen"} and type(body["qwen"]) is bool),"Operação inválida.")
                        r=worker.start(allow_qwen=body.get("qwen",False),finish_editorial="qwen" in body)
                    else:
                        require(type(body) is dict,"Revisão inválida.")
                        automatic="qwen" in body
                        if automatic:require(type(body["qwen"]) is bool,"Modo editorial inválido.")
                        allow=body.pop("qwen",False)
                        r=capture_inbox.confirm_review(base,sys.modules[__name__],body)
                        if automatic:
                            try:r["editorial"]=worker.start(allow_qwen=allow,finish_editorial=True,editorial_only=True)
                            except (ValueError,OSError,TypeError,KeyError):
                                r["editorial"]={"running":False,"pending":True}
                self.send_payload(200,json.dumps(r,ensure_ascii=False).encode(),"application/json; charset=utf-8")
            except (OSError,ValueError,TypeError,KeyError,OverflowError) as exc:
                self.send_payload(400,json.dumps({"error":str(exc)},ensure_ascii=False).encode(),"application/json; charset=utf-8")
        do_PUT=do_PATCH=do_DELETE=do_OPTIONS=blocked
    return Handler

def create_server(base=BASE,port=PORT):
    files=manifest_files(base)
    project_reference(base)
    return ThreadingHTTPServer(("127.0.0.1",port),handler_factory(base,port,files))

def beta_check(base=BASE):
    """Non-invasive checks; optional Ollama metadata only, never inference."""
    import windows_readiness
    v=check(base)
    mode=v["integrity"]["mode"]
    print("BETA | modo:",mode)
    issues=[]
    if mode!="lab_verified":issues.append("Copia de referencia: instalar na pasta do laboratorio verificado.")
    issues.extend(windows_readiness.report(detailed=True,check_ocr=mode=="lab_verified"))
    try:
        raw=narrative_store.read(base)["raw"]
        if raw is not None:
            audit=server_replay.verify(raw,v,base)
            print("DIARIO:",audit["status"],"| referencias verificadas")
        else:print("DIARIO: sem memoria de arquivo; ativacao opcional na Central")
    except (OSError,ValueError,TypeError,KeyError):
        issues.append("Diario existente indisponivel ou incompativel; nao apagar. Conferir as evidencias.")
    if mode=="lab_verified":
        partial=v["flow"]["ocr"].get("partial")
        if not partial or not partial.get("identity_ok") or not partial.get("score"):
            issues.append("R16: referencia coerente nao disponivel; restabelecer as capturas/relatorio ja existentes antes de importar novas partidas.")
        for label,reader in (("Agenda",calendar_store.read),("Mercado",market_store.read),("Elenco",squad_store.read),("Acompanhamento",career_handoff.read)):
            try:
                journal=reader(base,v);print(label.upper()+":",len(journal["rows"]),"registros conferidos")
            except (OSError,ValueError,TypeError,KeyError):
                issues.append(label+": diario existente indisponivel ou incompativel; preservar arquivo.")
        try:
            import importar
            importar.pinned(importar.protected_paths(base))
            print("OCR: hashes dos componentes congelados conferidos")
        except (OSError,ValueError,TypeError,KeyError):
            issues.append("OCR: arquivo congelado ausente ou hash divergente. Nao substituir o motor.")
    for item in issues:print("PENDENCIA:",item)
    print("BETA:", "PRE-CHECAGEM COM PENDENCIAS" if issues else "PRE-CHECAGEM OK | OCR/QWEN reais ainda nao validados")
    return not issues

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check",action="store_true",help="verifica arquivos e dados; não inicia servidor")
    p.add_argument("--open",action="store_true",help="abre navegador local após iniciar servidor")
    p.add_argument("--beta-check",action="store_true",help="pre-checagem local sem OCR nem inferência Qwen")
    args=p.parse_args()
    try:
        if args.beta_check:return 0 if beta_check() else 3
        view=check()
        if args.check:return 0
        import windows_readiness
        for issue in windows_readiness.report(check_ocr=view["integrity"]["mode"]=="lab_verified"):
            print("ATENÇÃO:",issue)
        try:
            server=create_server()
        except OSError as exc:
            if getattr(exc,"winerror",None)==10048 or exc.errno in (98,48,10048):
                print("A porta 8769 já está em uso. Se a Central já estiver aberta, volte ao navegador; caso contrário, encerre o processo anterior. Nenhum dado foi alterado.")
                return 2
            raise
        address=f"http://127.0.0.1:{PORT}/"
        print(f"Central disponível em {address} | Ctrl+C para encerrar",flush=True)
        if args.open:threading.Timer(.25,lambda:webbrowser.open(address)).start()
        try:server.serve_forever()
        except KeyboardInterrupt:pass
        finally:server.server_close()
        return 0
    except (OSError,ValueError,KeyError,TypeError) as exc:
        print("BLOQUEADO:",exc,file=sys.stderr);return 2
if __name__=="__main__":sys.exit(main())
