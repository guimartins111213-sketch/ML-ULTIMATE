"""Import one new real evidence batch using the frozen OCR. Never touches R16.
Only creates the separate batch folder and diagnostic JSON; no official writes.
"""
import argparse, datetime, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
import central as C
import continuity as Q
import partial_view
import career_cycle
from capture_inbox import lock_file

ADAPTER_SHA="c6dcb26fe17d96ed1d81de95e2071198bab4b8d782691bdf7d02db1911eafeb0"

def protected_paths(base):
    root=base.parent; remote=root/"mlu_remote"
    return {"official":root/"career_state.json","sandbox":root/"sandbox_studio_v2"/"r15"/"career_state.json",
            "engine":root/"state_engine.py","schema":root.parent/"MLU_LAB_ETAPA_2_3_v1_5_1"/"MLU_CanonicalMatch_v1.schema.json",
            "studio":remote/"vendor"/"studio_v2.py","ocr":remote/"vendor"/"ocr_extract.py"}

def pinned(paths):
    return {k:C.read_pinned(p,C.REMOTE_PINS[k]) for k,p in paths.items()}

def create_folder(path):
    if not path.exists() and not path.is_symlink():
        C.safe_directory(path.parent);path.mkdir()
    C.safe_directory(path)

def run_frozen(base, files, protected):
    adapter=C.read_pinned(base/"frozen_partial_adapter.py",ADAPTER_SHA)
    with tempfile.TemporaryDirectory(prefix="mlu_carreira_ocr_",dir=base.parent/Q.FOLDER) as t:
        work=Path(t).absolute(); studio=work/"studio";studio.mkdir()
        sb=work/"sandbox_studio_v2"/"review";sb.mkdir(parents=True);prints=work/"prints";prints.mkdir()
        temp=work/"temp";temp.mkdir()
        targets={"studio":studio/"studio_v2.py","ocr":studio/"ocr_extract.py",
                 "sandbox":sb/"career_state.json","engine":work/"state_engine.py","schema":work/"schema.json"}
        for k,p in targets.items():p.write_bytes(protected[k])
        (studio/"partial_ocr.py").write_bytes(adapter)
        for name in ("numeric_recovery.py","recovery_reader.py"):
            (studio/name).write_bytes(C.read_pinned(base/name,C.manifest_files(base)[name]))
        (sb/"sandbox_manifest.json").write_text('{"sandbox_only":true}',encoding="utf-8")
        for name,b in files.items():(prints/name).write_bytes(b)
        output=work/"report.json"
        # Same independent-read function as MLU_REMOTE 1.1; no new OCR algorithm.
        # Explicit inventory supports all six screens without calling build/prepare.
        code="""import json,sys
from pathlib import Path
from partial_ocr import Studio,init,isolated_reads,STEMS
sb,engine,schema,prints,out=map(Path,sys.argv[1:])
s=Studio(sb,engine,schema);s.verify()
paths={STEMS.index(p.stem):p for p in prints.iterdir()}
from recovery_reader import enrich
runtime=init()
r=isolated_reads(s,paths,runtime)
if not any(e.get("fatal") for e in r["issues"]):enrich(runtime,paths,r)
out.write_text(json.dumps(r,ensure_ascii=False,allow_nan=False),encoding='utf-8')
sys.exit(2 if any(e.get('fatal') for e in r['issues']) else 3 if r['issues'] else 0)
"""
        env={k:v for k,v in os.environ.items() if not k.upper().startswith(("OLLAMA","PYTHONPATH","PYTHONHOME"))}
        env.update(PYTHONUTF8="1",PYTHONDONTWRITEBYTECODE="1",TEMP=str(temp),TMP=str(temp),TMPDIR=str(temp))
        proc=subprocess.run([sys.executable,"-B","-c",code,str(sb),str(targets["engine"]),str(targets["schema"]),str(prints),str(output)],
                            cwd=studio,env=env,timeout=600,check=False)
        for k,p in targets.items():C.read_pinned(p,C.REMOTE_PINS[k])
        C.read_pinned(studio/"partial_ocr.py",ADAPTER_SHA)
        for name,b in files.items():C.require(C.sha(C.safe_read(prints/name,16_000_000))==C.sha(b),"Captura temporária alterada.")
        if proc.returncode not in (0,3) or not output.exists():raise ValueError("OCR bloqueado; diagnóstico não publicado.")
        return proc.returncode,C.unpack(C.safe_read(output,30_000_000))

def run_import(args):
    base=C.BASE
    C.manifest_files(base); v=C.project_reference(base)
    C.require(v["integrity"]["mode"]=="lab_verified","Instale dentro da raiz do laboratório real.")
    C.require(Q.ready_r16(v["flow"]["ocr"],v["factual"]["next_match"]),"R16 deve continuar disponível antes da importação.")
    q=v["flow"]["continuous"]
    name=q["next_batch"]
    C.require(int(name)<=Q.MAX_BATCHES,"Limite de lotes atingido.")
    parent=base.parent/Q.FOLDER;create_folder(parent);root=parent/Q.BATCHES;create_folder(root)
    folder=root/name
    if not folder.exists():
        with lock_file(parent/".capturas.lock"):create_folder(folder)
    files=Q.inventory(folder,C)
    if not Q.CORE<=set(f["role"] for f in files):
        print("AGUARDANDO CAPTURAS:",folder)
        print("Obrigatorias: 01_central, 04_estatisticas, 05_notas (PNG/JPG/WEBP, nomes minusculos).")
        print("Opcionais: 02_escalacao, 03_plano, 06_classificacao. Execute novamente apos copiar os prints reais.")
        return 0
    # Never scan known earlier images, even if renamed.
    forbidden={e["sha256"] for e in v["factual"]["pending_match"]["evidence"]}|{f["sha256"] for f in v["flow"]["ocr"]["files"]}
    forbidden.update(f["sha256"] for m in q["matches"] for f in m["files"])
    C.require(not forbidden.intersection(f["sha256"] for f in files),"Captura já usada em partida anterior.")
    target=folder/Q.REPORT
    if target.exists() or target.is_symlink():
        C.safe_read(target,30_000_000)
        C.require(args.retry,"Já existe diagnóstico pendente. Veja o motivo na Central; use IMPORTAR_PARTIDA.cmd --retry apenas se corrigiu as capturas.")
    else:
        C.require(not args.retry,"Não existe diagnóstico pendente para reler.")
    # Freeze current batch prior to running. Check official + protected paths before and after.
    paths=protected_paths(base); original=pinned(paths)
    images={f["name"]:C.safe_read(folder/f["name"],16_000_000) for f in files}
    C.require(all(C.sha(images[f["name"]])==f["sha256"] for f in files),"Captura alterada antes do OCR.")
    print("OCR DO LOTE",name,"|",len(images),"/6 | sem commit",flush=True)
    rc,d=run_frozen(base,images,original)
    after=pinned(paths);C.require(after==original,"Integridade protegida alterada.")
    C.local_protections(base);C.require(Q.inventory(folder,C)==files,"Capturas alteradas durante OCR.")
    report={"version":"1.1","remote_version":"1.1","command":"ocr","partial":True,
            "career_batch":name,"time":datetime.datetime.now().astimezone().isoformat(),
            "studio":"4.4.1 RC (diagnóstico, não 4.4.2)","revision":4,"applied_matches":2,
            "hashes_before":C.REMOTE_PINS,"hashes_after":C.REMOTE_PINS,"integrity_ok":True,
            "prints":{f["name"]:f["sha256"] for f in files},"capture_count":len(files),
            "missing_screen_roles":[s for s in C.PRINT_STEMS if s not in {f["role"] for f in files}],
            "canonical_validated":False,"state_committed":False,"exit_code":rc,
            "status":"OCR_PARCIAL_CANDIDATOS_NAO_VALIDADOS" if rc==0 else "OCR_PARCIAL_REVISAO_VISUAL_NECESSARIA",
            "partial_diagnostic":d}
    # Validate structure before publishing. Any ambiguity stays visible and cannot advance.
    blob=json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False).encode("utf-8")
    partial_view.project(report,report["prints"],C.REMOTE_PINS,C.sha(blob),allow_full=True)
    now=C.project_reference(base)
    C.require(now["flow"]["continuous"]["next_batch"]==name,"Outro processo avançou o lote; não sobrescrever.")
    # Preserve existing report if no explicitly requested retry. No overwrite of accepted report.
    if target.exists():
        C.require(args.retry,"Diagnóstico apareceu durante OCR; não sobrescrever.")
        old=C.safe_read(target,30_000_000)
        archive=folder/("tentativa_"+C.sha(old)+".json")
        if not archive.exists():
            with archive.open("xb") as f:f.write(old)
    fd,path=tempfile.mkstemp(prefix=".diagnostico_",suffix=".tmp",dir=folder)
    try:
        with os.fdopen(fd,"wb") as f:f.write(blob);f.flush();os.fsync(f.fileno())
        if target.exists():
            C.require(args.retry,"Diagnóstico concorrente; não sobrescrever.");os.replace(path,target)
        else:
            # hardlink publishes a complete file without replacing an existing file;
            # supported on NTFS. Fall back to no overwrite only by failing.
            os.link(path,target)
    finally:
        if os.path.exists(path):os.unlink(path)
    v=C.project_reference(base); q=v["flow"]["continuous"]
    row=next((r for r in q["batches"] if r["id"]==name),{})
    print("LOTE",name,"|",row.get("status"),"|",row.get("message"))
    if row.get("status")=="preview":
        career_cycle.process_pending(base,C,getattr(args,"qwen",False))
    print("REVISAO 4 | 2 JOGOS | 0 GRAVACOES OFICIAIS")
    print("Atualize a Central. Nenhum resultado foi aplicado ao motor.")
    return 0 if row.get("status")=="preview" else 3

def run_queue(args):
    # Process only complete, pending head lots, in their existing order.
    # Never retries a diagnostic or runs OCR for an already accepted match.
    if args is not None:
        career_cycle.process_pending(C.BASE,C,getattr(args,"qwen",False))
    for _ in range(Q.MAX_BATCHES):
        v=C.project_reference(C.BASE);q=v["flow"]["continuous"]
        row=next((r for r in q["batches"] if r["id"]==q["next_batch"]),None)
        if not row or row["status"]!="waiting" or not Q.CORE<={f["role"] for f in row["files"]}:
            print("FILA PAUSADA:",row["message"] if row else "todos os lotes disponíveis foram processados",flush=True)
            return 0
        before=q["next_batch"]
        rc=run_import(args)
        if rc!=0:return rc
        if C.project_reference(C.BASE)["flow"]["continuous"]["next_batch"]==before:return 3
    return 0

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--retry",action="store_true",help="reler somente lote ainda não aceito; não altera prévias anteriores")
    parser.add_argument("--queue",action="store_true",help="processar lotes completos na ordem, sem retry")
    parser.add_argument("--qwen",action="store_true",help="uma tentativa por prévia coerente; fallback local sem retry")
    parser.add_argument("--editorial-only",action="store_true",help="finalizar editoriais pendentes sem OCR")
    args=parser.parse_args()
    C.require(sum((args.retry,args.queue,args.editorial_only))<=1,"Escolha uma única operação.")
    # Serialize explicit import commands. Do not silently recover a stale lock.
    C.manifest_files(C.BASE);C.require(C.local_protections(C.BASE)["mode"]=="lab_verified","Laboratório real necessário.")
    parent=C.BASE.parent/Q.FOLDER;create_folder(parent)
    lock=parent/".importacao.lock"
    with lock_file(parent/".capturas.lock"):
        try:fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY)
        except FileExistsError:raise ValueError("Importação em andamento ou interrompida. Encerre o processo anterior antes de remover .importacao.lock.")
    try:
        os.close(fd)
        if args.editorial_only:
            career_cycle.process_pending(C.BASE,C,args.qwen)
            return 0
        return run_queue(args) if args.queue else run_import(args)
    finally:
        lock.unlink()

if __name__=="__main__":
    try:sys.exit(main())
    except (ValueError,OSError,KeyError,TypeError,subprocess.TimeoutExpired) as e:
        print("BLOQUEADO:",e,file=sys.stderr);sys.exit(2)
