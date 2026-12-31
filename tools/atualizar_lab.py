"""Atualização do código versionado sobre versões reconhecidas da Central, sem enviar dados ao Git."""
import argparse,base64,hashlib,json,os,shutil,socket,stat,subprocess,sys,tempfile
from pathlib import Path
def sha(b):return hashlib.sha256(b).hexdigest()
def require(ok,msg):
    if not ok:raise ValueError(msg)
def safe(path,folder=False):
    for x in reversed((path,*path.parents)):
        m=x.lstat()
        require(not stat.S_ISLNK(m.st_mode) and not getattr(m,"st_file_attributes",0)&0x400,"Link/junction recusado: "+x.name)
    require(stat.S_ISDIR(path.lstat().st_mode) if folder else stat.S_ISREG(path.lstat().st_mode),"Caminho inválido: "+str(path))
    return path
def read(path):
    return safe(path).read_bytes()
def replace(path,b):
    safe(path.parent,True)
    if path.exists() or path.is_symlink():safe(path)
    fd,tmp=tempfile.mkstemp(prefix=".mlu_update_",dir=path.parent)
    try:
        with os.fdopen(fd,"wb") as f:f.write(b);f.flush();os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
def verify(target,manifest):
    require(json.loads(read(target/"MANIFEST.json"))==manifest,"Manifesto de outra base ou modificado.")
    for name,wanted in manifest["files"].items():
        require(sha(read(target/name))==wanted,"Arquivo divergente: "+name)
def state_hashes(lab):
    out={}
    for name in ("career_state.json","sandbox_studio_v2/r15/career_state.json","sandbox_studio_v2/r15/r15_studio_v2_draft.json","mlu_sandbox_narrativa/diario_c_v2.json","mlu_sandbox_narrativa/agenda_v1.json","mlu_sandbox_narrativa/mercado_v1.json","mlu_sandbox_narrativa/elenco_v1.json","mlu_sandbox_narrativa/acompanhamento_v1.json"):
        p=lab/name
        out[name]=sha(read(p)) if p.exists() or p.is_symlink() else None
    require(out["career_state.json"]=="69236c2ac01985e508ed1f7c08022427c7aff8f5c47ba22106f46858ea0cff58" and out["sandbox_studio_v2/r15/career_state.json"]==out["career_state.json"] and out["sandbox_studio_v2/r15/r15_studio_v2_draft.json"]=="5386bb5235013c730b113ddefd7a96fdc7707b49cd34029ed1c15dfee7719861","Estado protegido fora da Revisão 4; não modificar.")
    return out
def downgrade_compatible(lab):
    """Old builds reject >64 lots/collectives, or large diaries. Refuse *before* undo."""
    root=lab/"mlu_carreira_sandbox/lotes"
    message="Rollback para a versão anterior não consegue ler o volume atual. Nenhum arquivo foi alterado; mantenha a versão atual."
    if root.exists() or root.is_symlink():
        safe(root,True)
        require(sum(p.name.isascii() and p.name.isdecimal() for p in root.iterdir())<=64,message)
    folder=lab/"mlu_sandbox_narrativa"
    path=folder/"diario_c_v2.json"
    if path.exists() or path.is_symlink():
        blob=read(path);require(len(blob)<=1_000_000,message)
        raw=json.loads(blob).get("raw")
        if raw is not None:
            d=json.loads(raw)
            require(len(raw)<=120_000 and len(d["refs"])<=256 and len(d["journal"]["decisions"])<=256 and len(d["entries"].get("responsesNext",[]))<=64,message)
    path=folder/"acompanhamento_v1.json"
    if path.exists() or path.is_symlink():
        blob=read(path);require(len(blob)<=1_000_000 and len(json.loads(blob).get("rows",[]))<=256,message)
def snapshot(target):
    code="""import json,central as C
v=C.project_reference()
o=v["flow"]["ocr"];p=o.get("partial");c=v["flow"]["continuous"]
print(json.dumps({"revision":v["integrity"]["revision"],"applied":v["integrity"]["applied_matches"],"r16_status":o["status"],"r16_hash":p.get("report_sha256") if p else None,"r16_score":p.get("score") if p else None,"r16_context":p.get("context") if p else None,"accepted":[[m["match_id"],m["report_sha256"],m["result"]["final_score"]] for m in c["matches"]]}))
"""
    r=subprocess.run([sys.executable,"-B","-c",code],cwd=target,timeout=45,capture_output=True,text=True,encoding="utf-8",env={**os.environ,"PYTHONUTF8":"1","PYTHONPATH":"","PYTHONHOME":""})
    require(r.returncode==0,"Não foi possível ler a projeção existente.")
    return json.loads(r.stdout)
def stopped(lab):
    with socket.socket() as s:
        s.settimeout(.3);require(s.connect_ex(("127.0.0.1",8769))!=0,"Feche a Central (Ctrl+C) antes da atualização.")
    require(not any((lab/"mlu_carreira_sandbox"/x).exists() for x in (".importacao.lock",".capturas.lock")),"Importação em andamento ou com lock pendente.")
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("lab",type=Path,help="Raiz do laboratório existente, não a cópia Git")
    p.add_argument("--rollback",action="store_true")
    a=p.parse_args()
    lab=a.lab.absolute()
    target=safe(lab/"mlu_central_fluxo",True)
    repo=Path(__file__).resolve().parents[1]
    source=repo/"mlu_central_fluxo"
    origins=[json.loads(read(repo/"tools"/name)) for name in (
        "manifest_base.json","manifest_ciclo_712c.json","manifest_ciclo_f420.json","manifest_ciclo_2145.json","manifest_ciclo_bd47.json","manifest_ciclo_7d8d.json","manifest_ciclo_44e3.json","manifest_ciclo_5768.json","manifest_ciclo_e50a.json","manifest_ciclo_161f.json","manifest_ciclo_3fc3.json","manifest_ciclo_1a71.json","manifest_ciclo_dbf3.json","manifest_ciclo_8d45.json","manifest_ciclo_2244.json","manifest_ciclo_8331.json","manifest_ciclo_8093.json","manifest_ciclo_4393.json","manifest_ciclo_e8eb.json","manifest_ciclo_46d3.json","manifest_ciclo_fb7a.json","manifest_ciclo_a17a.json","manifest_ciclo_795d.json","manifest_ciclo_d032.json")]
    new=json.loads(read(source/"MANIFEST.json"))
    current=json.loads(read(target/"MANIFEST.json"))
    # Each destination has its own rollback, leaving older backups intact.
    fingerprint=sha(json.dumps(new,sort_keys=True,separators=(",",":")).encode())[:16]
    backup=target/(".ciclo_rollback_"+fingerprint+".json")
    stopped(lab);protected=state_hashes(lab)
    if not a.rollback and current==new:
        verify(target,new);print("CICLO JA ATUALIZADO");return 0
    if a.rollback:
        require(backup.exists(),"Backup deste ciclo inexistente.")
        saved=json.loads(read(backup))
        old=json.loads(base64.b64decode(saved["MANIFEST.json"],validate=True))
        require(current==new,"Rollback exige a versão instalada correspondente.")
        verify(target,new)
    else:
        old=current
    require(old in origins,"Manifesto de origem não reconhecido.")
    require(set(old["files"]) <= set(new["files"]),"Remoção de arquivos não autorizada.")
    patch={}
    for k,h in new["files"].items():
        if old["files"].get(k)==h:continue
        p=Path(k)
        require(not p.is_absolute() and ".." not in p.parts and "\\" not in k and ":" not in k,"Caminho inválido.")
        artwork=k in {"web/editorial-"+name+".webp" for name in ("estadio","imprensa","torcida","vestiario")}
        require(artwork or (p.parts[0]!="data" and p.parts[:2]!=("web","evidencias") and p.suffix in (".py",".cjs",".js",".css",".html",".cmd",".txt")),"Somente código/texto e ilustrações editoriais autorizadas: "+k)
        patch[k]=read(source/p)
    for k,b in patch.items():require(sha(b)==new["files"][k],"Payload corrompido.")
    lock=target/".base_update.lock"
    try:fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY)
    except FileExistsError:raise ValueError("Atualização em andamento ou interrompida. Não abra a Central até verificar.")
    os.close(fd)
    def undo(saved):
        original_manifest = base64.b64decode(saved["MANIFEST.json"], validate=True)
        require(json.loads(original_manifest) == old, "Manifesto de backup incompatível.")
        for name in patch.keys() & old["files"].keys():
            data = base64.b64decode(saved[name], validate=True)
            require(sha(data) == old["files"][name], "Backup inválido: " + name)
        # Verify all newly introduced paths before touching any file.
        for k in patch.keys()-old["files"].keys():
            f=target/k
            if f.exists() or f.is_symlink():
                require(sha(read(f))==new["files"][k],"Arquivo novo divergente: "+k)
        for k in patch:
            f=target/k
            if k in old["files"]:
                b=base64.b64decode(saved[k]);require(sha(b)==old["files"][k],"Backup inválido.")
                replace(f,b)
            elif f.exists():
                require(sha(read(f))==new["files"][k],"Arquivo novo divergente: "+k)
                f.unlink()
        replace(target/"MANIFEST.json",base64.b64decode(saved["MANIFEST.json"]))
        verify(target,old)
    try:
        if a.rollback:
            # Recheck under lock: no other updater may change the installed base.
            verify(target,new)
            require(json.loads(read(backup))==saved,"Backup alterado.")
            for k in patch:
                f=target/k
                if f.exists():require(sha(read(f)) in {old["files"].get(k),new["files"][k]},"Não sobrescrever versão desconhecida: "+k)
            if old not in [json.loads(read(repo/"tools"/name)) for name in ("manifest_ciclo_e8eb.json","manifest_ciclo_46d3.json","manifest_ciclo_fb7a.json","manifest_ciclo_a17a.json","manifest_ciclo_795d.json","manifest_ciclo_d032.json")]:
                downgrade_compatible(lab)
            undo(saved);require(state_hashes(lab)==protected,"Estado protegido mudou.")
            backup.unlink()
            print("ROLLBACK OK | base anterior restaurada | dados preservados")
            return 0
        verify(target,old)
        before=snapshot(target)
        require(shutil.which("node"),"Node.js não encontrado no PATH. A atualização não foi aplicada.")
        require(not backup.exists() and not backup.is_symlink(),"Já há backup de atualização. Use --rollback se necessário.")
        saved={"MANIFEST.json":base64.b64encode(read(target/"MANIFEST.json")).decode()}
        for k in patch:
            f=target/k;safe(f.parent,True)
            if k in old["files"]:saved[k]=base64.b64encode(read(f)).decode()
            else:require(not f.exists() and not f.is_symlink(),"Arquivo novo já existe: "+k)
        with backup.open("xb") as f:f.write(json.dumps(saved).encode());f.flush();os.fsync(f.fileno())
        try:
            for k,b in patch.items():replace(target/k,b)
            replace(target/"MANIFEST.json",json.dumps(new,indent=2).encode()+b"\n")
            verify(target,new)
            rc=subprocess.run([sys.executable,"-B",str(target/"central.py"),"--check"],cwd=target,timeout=45,check=False)
            require(rc.returncode==0,"Verificação central falhou.")
            require(snapshot(target)==before,"A projeção de resultados/referências mudou; rollback obrigatório.")
            require(state_hashes(lab)==protected,"Estado protegido mudou durante instalação.")
        except Exception:
            undo(saved);backup.unlink();raise
        print("CICLO OK | mesma pasta mlu_central_fluxo | diario e Revisao 4 preservados | 0 OCR | 0 Ollama")
        return 0
    finally:lock.unlink()
if __name__=="__main__":
    try:sys.exit(main())
    except (ValueError,OSError,KeyError,TypeError,subprocess.TimeoutExpired) as e:print("BLOQUEADO:",e);sys.exit(2)
