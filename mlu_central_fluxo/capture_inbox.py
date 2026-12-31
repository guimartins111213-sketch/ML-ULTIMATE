"""Local capture inbox. All writes are confined to mlu_carreira_sandbox.
The browser sends bounded raw images; no path from the client is used.
"""
import os, json, re, struct, tempfile, shutil, threading, subprocess, sys
from pathlib import Path
from contextlib import contextmanager
import continuity as Q
import partial_view
import review_core as V
import career_cycle

MAX_IMAGE=16_000_000
MAX_BODY=6*MAX_IMAGE+16_384
LOCK=threading.RLock()

def require(ok,msg):
    if not ok:raise ValueError(msg)

def ensure(path,C):
    if not path.exists() and not path.is_symlink():path.mkdir()
    C.safe_directory(path);return path

@contextmanager
def lock_file(path):
    try:fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY)
    except FileExistsError:raise ValueError("Outra operação está em andamento. Tente novamente quando terminar.")
    try:
        os.close(fd)
        yield
    finally:path.unlink()

def root_path(base,C):
    C.require(C.local_protections(base)["mode"]=="lab_verified","A captura só pode ser gravada no laboratório real.")
    C.safe_directory(base.parent)
    parent=ensure(base.parent/Q.FOLDER,C)
    return parent,ensure(parent/Q.BATCHES,C)

def filetype(b):
    if b.startswith(b"\x89PNG\r\n\x1a\n"):return ".png"
    if b.startswith(b"\xff\xd8\xff"):return ".jpg"
    if b[:4]==b"RIFF" and b[8:12]==b"WEBP":return ".webp"
    raise ValueError("Use uma captura PNG, JPEG ou WEBP real.")

def read_frame(stream,n,C):
    require(type(n) is int and 4<n<=MAX_BODY,"Tamanho do envio inválido.")
    def take(count):
        b=stream.read(count);require(len(b)==count,"Envio incompleto; nenhum lote gravado.");return b
    h=struct.unpack(">I",take(4))[0];require(0<h<=16_000 and 4+h<n,"Cabeçalho inválido.")
    meta=C.unpack(take(h))
    require(type(meta) is dict and set(meta)=={"target","files"} and isinstance(meta["files"],list) and 1<=len(meta["files"])<=6,"Cabeçalho de capturas inválido.")
    target=meta["target"]
    require(target is None or isinstance(target,str) and re.fullmatch(Q.BATCH_PATTERN,target),"Lote inválido.")
    seen=set();files={}
    remaining=n-4-h
    for f in meta["files"]:
        require(type(f) is dict and set(f)=={"role","size"} and f["role"] in C.PRINT_STEMS and f["role"] not in seen and
                type(f["size"]) is int and 12<=f["size"]<=MAX_IMAGE and f["size"]<=remaining,"Captura/tamanho inválido.")
        role=f["role"];seen.add(role);b=take(f["size"]);remaining-=len(b);files[role+filetype(b)]=b
    require(remaining==0,"Bytes excedentes no envio.")
    return target,files

def current_dirs(root,C):
    names=Q.batch_names(root)
    require(names==[f"{i:03d}" for i in range(1,len(names)+1)],"Numeração dos lotes não está contínua.")
    return {name:Q.inventory(root/name,C) for name in names}

def ingest(base,C,target,files):
    require(isinstance(files,dict) and 1<=len(files)<=6,"Selecione pelo menos uma captura.")
    with LOCK:
        parent,root=root_path(base,C)
        with lock_file(parent/".capturas.lock"):
            view=C.project_reference(base)
            old=current_dirs(root,C)
            new={Path(name).stem:C.sha(b) for name,b in files.items()}
            require(len(new)==len(files) and len(set(new.values()))==len(new),"Capturas duplicadas no envio.")
            for name,b in files.items():
                require(Path(name).stem in C.PRINT_STEMS and name==Path(name).stem+filetype(b) and 12<=len(b)<=MAX_IMAGE,"Nome ou arquivo inválido.")
            prior={e["sha256"] for e in view["factual"]["pending_match"]["evidence"]}|{f["sha256"] for f in view["flow"]["ocr"]["files"]}
            require(not prior.intersection(new.values()),"Captura da R15/R16 já conhecida. Não copie partidas anteriores novamente.")
            # An identical re-submission is idempotent, not another match.
            for name,entries in old.items():
                by_role={f["role"]:f["sha256"] for f in entries}
                if new and all(by_role.get(r)==h for r,h in new.items()) and (target is None or target==name):
                    return {"batch":name,"already":True,"count":len(entries)}
            prior.update(f["sha256"] for entries in old.values() for f in entries)
            require(not prior.intersection(new.values()),"Uma captura já pertence a outro lote. Confira a seleção.")
            if target is None and old:
                last=next(reversed(old))
                # An empty placeholder from IMPORTAR_PARTIDA.cmd is safe to fill.
                if not old[last] and not any((root/last).iterdir()):target=last
            if target is not None:
                require(target in old,"Lote não encontrado.")
                folder=root/target
                require(not (folder/Q.REPORT).exists() and not (folder/Q.REPORT).is_symlink(),"Lote já diagnosticado; as capturas originais ficam congeladas.")
                require(not (parent/".importacao.lock").exists(),"Aguarde o processamento para completar um lote existente.")
                require(not {f["role"] for f in old[target]}.intersection(new),"Não substitua uma captura existente. Acrescente apenas tipos faltantes.")
                stage=Path(tempfile.mkdtemp(prefix=".recebendo_",dir=root))
                published=[]
                try:
                    for name,b in files.items():
                        dest=stage/name
                        with dest.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
                    Q.inventory(stage,C)
                    for name in files:
                        dest=folder/name
                        os.link(stage/name,dest);published.append(dest)
                except Exception:
                    for dest in published:dest.unlink()
                    raise
                finally:shutil.rmtree(stage)
                name=target
            else:
                name=f"{len(old)+1:03d}";folder=root/name
                stage=Path(tempfile.mkdtemp(prefix=".recebendo_",dir=root))
                try:
                    for fname,b in files.items():
                        with (stage/fname).open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
                    Q.inventory(stage,C)
                    require(not folder.exists() and not folder.is_symlink(),"Outro lote foi criado.")
                    os.rename(stage,folder)
                finally:
                    if stage.exists():shutil.rmtree(stage)
            C.local_protections(base)
            return {"batch":name,"already":False,"count":len(Q.inventory(root/name,C))}

def confirm_review(base,C,body):
    require(type(body) is dict and set(body)=={"batch","report_sha256","confirmed","values"} and body["confirmed"] is True
            and isinstance(body["batch"],str) and re.fullmatch(Q.BATCH_PATTERN,body["batch"]),"Confirmação inválida.")
    with LOCK:
        parent,root=root_path(base,C)
        with lock_file(parent/".capturas.lock"):
            # Must be the currently blocked head, no modification of accepted matches.
            require(not (parent/".importacao.lock").exists(),"Aguarde a leitura atual terminar.")
            view=C.project_reference(base);flow=view["flow"]["continuous"];name=body["batch"]
            row=next((x for x in flow["batches"] if x["id"]==name),None)
            require(row is not None and name==flow["next_batch"] and row["status"]=="review","Não há revisão crítica pendente nesse lote.")
            require(row["review_source_sha256"]==body["report_sha256"],"Diagnóstico mudou; recarregue a tela.")
            folder=root/name;files=Q.inventory(folder,C);hashes={f["name"]:f["sha256"] for f in files}
            raw=C.safe_read(folder/Q.REPORT,30_000_000)
            require(C.sha(raw)==body["report_sha256"],"Diagnóstico mudou.")
            p=partial_view.project(C.unpack(raw),hashes,C.REMOTE_PINS,C.sha(raw),allow_full=True)
            previous=flow["matches"][-1]["date"] if flow["matches"] else view["factual"]["next_match"]["date"]
            V.resolve(p,previous,body["values"])
            record={"schema":"MLU_VISUAL_REVIEW_V1","batch":name,"report_sha256":C.sha(raw),"prints":hashes,"confirmed":True,"values":body["values"]}
            blob=json.dumps(record,ensure_ascii=False,allow_nan=False,indent=2).encode("utf8")
            require(len(blob)<=100_000,"Revisão acima do limite.")
            dest=folder/V.FILE
            fd,tmp=tempfile.mkstemp(prefix=".revisao_",dir=folder)
            try:
                with os.fdopen(fd,"wb") as f:f.write(blob);f.flush();os.fsync(f.fileno())
                os.link(tmp,dest)
            finally:os.unlink(tmp)
            C.local_protections(base)
            return {"batch":name,"saved":True}

class Worker:
    """Only starts the fixed local import command; keeps log in the sandbox."""
    def __init__(self,base,C):
        self.base=base;self.C=C;self.process=None;self.log=None;self.mutex=threading.RLock()
    def status(self):
        with self.mutex:
            running=self.process is not None and self.process.poll() is None
            parent=self.base.parent/Q.FOLDER
            # If previous server exited while the importer continued, report lock.
            external=not running and (parent/".importacao.lock").exists()
            code=None if self.process is None else self.process.poll()
            tail=""
            if self.log is not None:
                try:
                    self.C.safe_directory(self.log.parent)
                    self.C.require(self.log.is_file() and not self.log.is_symlink() and not getattr(self.log.lstat(),"st_file_attributes",0)&0x400,"Log inválido.")
                    with self.log.open("rb") as f:
                        f.seek(0,2);f.seek(max(0,f.tell()-6000));tail=f.read().decode("utf8","replace")
                except (OSError,ValueError):pass
            return {"running":running or external,"owned":running,"external_lock":external,"exit_code":code,"tail":tail}
    def start(self,allow_qwen=False,finish_editorial=False,editorial_only=False):
        with self.mutex:
            if self.status()["running"]:return self.status()
            C=self.C
            C.manifest_files(self.base);parent,_=root_path(self.base,C)
            view=C.project_reference(self.base)
            q=view["flow"]["continuous"];row=next((r for r in q["batches"] if r["id"]==q["next_batch"]),None)
            ready=bool(row is not None and row["status"]=="waiting" and Q.CORE<={f["role"] for f in row["files"]})
            pending=bool(finish_editorial and career_cycle.pending(self.base,view))
            require(pending or (ready and not editorial_only),"Nenhum lote pronto para OCR ou editorial. Capturas ficam salvas; confira a primeira pendência.")
            cmd=[sys.executable,"-B",str(self.base/"importar.py"),"--editorial-only" if editorial_only or not ready else "--queue"]
            if ready and not editorial_only:
                import windows_readiness
                missing=windows_readiness.discover()["ocr_missing"]
                require(not missing,"OCR indisponível neste Python. Execute VALIDAR_CENTRAL.cmd e repare a .venv; as capturas continuam guardadas.")
            if allow_qwen:cmd.append("--qwen")
            logdir=ensure(parent/"logs",C)
            fd,filename=tempfile.mkstemp(prefix="fila_",suffix=".txt",dir=logdir);self.log=Path(filename)
            env={k:v for k,v in os.environ.items() if not k.upper().startswith(("OLLAMA","PYTHONPATH","PYTHONHOME"))}
            env.update(PYTHONUTF8="1",PYTHONDONTWRITEBYTECODE="1")
            with os.fdopen(fd,"wb") as out:
                self.process=subprocess.Popen(cmd,cwd=self.base,
                                              env=env,stdout=out,stderr=subprocess.STDOUT)
            return self.status()
