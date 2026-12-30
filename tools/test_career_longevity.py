"""Disposable integration: real updater, projection, HTTP diary and 340 synthetic lots.
Usage: python -B tools/test_career_longevity.py /path/to/previous/mlu_central_fluxo
"""
import datetime as dt
import hashlib, json, shutil, subprocess, sys, tempfile, threading
from pathlib import Path
from urllib.request import Request, urlopen
ROOT=Path(__file__).resolve().parents[1]
APP=ROOT/"mlu_central_fluxo"
sys.path[:0]=[str(APP),str(APP/"tests")]
from test_continuity import C,Q,fixture
from test_inbox import frame
import narrative_store,server_replay,review_core
from test_atualizacao_incremental import files_match

def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def pins(lab):
    return {p.relative_to(lab).as_posix():digest(p) for root in ("mlu_carreira_sandbox","mlu_remote","mlu_sandbox_narrativa","sandbox_studio_v2") if (lab/root).exists() for p in (lab/root).rglob("*") if p.is_file()} | {"career_state.json":digest(lab/"career_state.json")}
def run(previous):
    with tempfile.TemporaryDirectory(prefix="mlu_longevity_") as temp:
        lab=Path(temp)/"MLU_LAB_ETAPA_3_2_OCR";base=lab/"mlu_central_fluxo"
        shutil.copytree(previous,base,ignore=shutil.ignore_patterns("__pycache__"))
        sandbox=lab/"sandbox_studio_v2/r15";sandbox.mkdir(parents=True)
        for src,dst in (("reference_state.json",lab/"career_state.json"),("reference_state.json",sandbox/"career_state.json"),("r15_draft.json",sandbox/"r15_studio_v2_draft.json")):shutil.copyfile(base/"data"/src,dst)
        n=C.project_reference(base)["factual"]["next_match"]
        r16=lab/"mlu_remote/prints_r16";fixture(r16,n["round"],n["date"],n["home"],n["away"],2,2)
        reports=r16.parent/"reports";reports.mkdir();(r16/Q.REPORT).rename(reports/"20270101_010101_000000_ocr.json")
        lots=lab/Q.FOLDER/Q.BATCHES
        def add(begin,end):
            last=dt.date(2027,6,26)+dt.timedelta(days=(begin-1)*2)
            for i in range(begin,end+1):
                date=dt.date(2027,6,26)+dt.timedelta(days=i*2)
                folder=lots/f"{i:03d}"
                fixture(folder,(i-1)%38+1,date.isoformat(),"Internacional","Clube Fictício "+str(i%20),i%4,i%3)
                if date.year!=last.year:
                    report=folder/Q.REPORT;b=report.read_bytes()
                    review={"schema":"MLU_VISUAL_REVIEW_V1","batch":folder.name,"report_sha256":C.sha(b),"prints":json.loads(b)["prints"],"confirmed":True,"values":{"01_central:date":date.isoformat()}}
                    (folder/review_core.FILE).write_text(json.dumps(review),encoding="utf8")
                last=date
        add(1,64)
        def view():return C.project_reference(base)
        def encode(v,prior=None):
            script="""const S=require('./web/storylets.js'),M=require('./web/narrative_memory.js'),fs=require('fs');const {v,prior}=JSON.parse(fs.readFileSync(0,'utf8')),ms=S.snapshots(v),ctx=M.context(v,ms),c=v.career.club+':'+v.career.season;const old=prior?M.decode(prior,ctx,ms,S,c):null;if(prior&&old.status!=='ok')throw Error(old.status);const entries={...(old?old.entries:M.empty()),responsesNext:ctx.nextIds.map(match=>({match,text:'Resposta exclusivamente fictícia '+match+' '+ 'contexto de teste '.repeat(35).trim()}))};console.log(M.encode(ctx,old?old.journal:S.fresh(ms),entries,ms,S,c));"""
            return subprocess.check_output(["node","-e",script],input=json.dumps({"v":v,"prior":prior}),text=True,cwd=base).strip()
        v=view();assert len(v["flow"]["continuous"]["matches"])==64
        raw=encode(v);diary=lab/narrative_store.FOLDER/narrative_store.FILE;diary.parent.mkdir()
        diary.write_text(json.dumps({"raw":raw}),encoding="utf8")
        old=json.loads((base/"MANIFEST.json").read_text());new=json.loads((APP/"MANIFEST.json").read_text())
        def upgrade(*args,expected=0):
            before=pins(lab)
            proc=subprocess.run([sys.executable,"-B",str(ROOT/"tools/atualizar_lab.py"),str(lab),*args],capture_output=True,text=True,timeout=90)
            assert proc.returncode==expected,proc.stdout+proc.stderr
            assert pins(lab)==before,"Dados alterados pelo atualizador"
            return proc.stdout
        assert "CICLO OK" in upgrade();files_match(base,new)
        assert "ROLLBACK OK" in upgrade("--rollback");files_match(base,old)
        assert "CICLO OK" in upgrade();files_match(base,new)
        print("64 lotes: atualização, rollback e reinstalação; todos os dados preservados.",flush=True)
        add(65,340)
        v=view();q=v["flow"]["continuous"]
        assert len(q["matches"])==340,(len(q["matches"]),q["status"],next((r for r in q["batches"] if r["status"]!="preview"),None))
        assert q["next_batch"]=="341"
        old_receipt=narrative_store.read(base);assert old_receipt["raw"]==raw
        assert server_replay.verify(raw,v,base)["pending_refs"]==276
        full=encode(v,raw);assert len(full)>120_000
        server=C.create_server(base,0);port=server.server_address[1];server.server_close();server=C.create_server(base,port)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();url=f"http://127.0.0.1:{port}"
        try:
            def get(path):
                with urlopen(url+path,timeout=30) as r:return r.read()
            req=Request(url+"/api/narrative-memory",data=json.dumps({"expected":old_receipt["revision"],"raw":full}).encode(),headers={"Origin":url,"X-MLU-Memory":"1","Content-Type":"application/json"})
            with urlopen(req,timeout=30) as r:saved=json.load(r)
            assert saved["raw"]==full and json.loads(get("/api/narrative-memory"))==saved
            assert json.loads(get("/api/continuity/audit"))["match_count"]==344
            assert get("/carreira-evidencias/340/05_notas")== (lots/"340/05_notas.png").read_bytes()
            # Sending an existing capture is idempotent even beyond the old limit.
            req=Request(url+"/api/importacao/capturas",data=frame({"05_notas":(lots/"340/05_notas.png").read_bytes()}),headers={"Origin":url,"X-MLU-Import":"1","Content-Type":"application/octet-stream"})
            with urlopen(req,timeout=30) as r:assert json.load(r)=={"batch":"340","already":True,"count":3}
            hub=json.loads(get("/api/career"));assert len(hub["flow"]["continuous"]["matches"])==340
            assert hub["integrity"]["revision"]==4 and hub["integrity"]["applied_matches"]==2
            subprocess.run(["node",str(ROOT/"tools/test_longevity_ui.cjs"),url],check=True,timeout=75)
        finally:server.shutdown();server.server_close();thread.join()
        assert "não consegue ler o volume" in upgrade("--rollback",expected=2);files_match(base,new)
        assert "CICLO JA ATUALIZADO" in upgrade()
        # Numeric path ordering beyond three digits.
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            for name in ("999","1000","099","1001"): (p/name).mkdir()
            assert Q.batch_names(p)==["099","999","1000","1001"]
        print("340 lotes / 340 coletivas: continuidade, HTTP, releitura, evidência, deduplicação, proteção de downgrade e ordem numérica OK.")
if __name__=="__main__":run(Path(sys.argv[1]).resolve())
