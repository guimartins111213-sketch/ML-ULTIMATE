"""HTTP in a disposable lab, minimal DOM harness. R16 context is transcribed,
later result is synthetic test-only. Optional actual diary is copied, never edited.
"""
import json, os, hashlib, shutil, sys, tempfile, threading, subprocess
from pathlib import Path

from test_continuity import ROOT,C,Q,base_view,fixture
import narrative_store

def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    view,raw=base_view()
    source=Path(os.environ["MLU_REAL_DIARY"]) if os.environ.get("MLU_REAL_DIARY") else None
    oldhash=digest(source) if source else None
    with tempfile.TemporaryDirectory() as t:
        lab=Path(t)/"MLU_LAB_ETAPA_3_2_OCR";base=lab/"central"
        shutil.copytree(ROOT,base,ignore=shutil.ignore_patterns("__pycache__"))
        sb=lab/"sandbox_studio_v2"/"r15";sb.mkdir(parents=True)
        for a,b in ((base/"data/reference_state.json",lab/"career_state.json"),(base/"data/reference_state.json",sb/"career_state.json"),(base/"data/r15_draft.json",sb/"r15_studio_v2_draft.json")):shutil.copyfile(a,b)
        orig_ocr=C.ocr_status
        C.ocr_status=lambda *args,**kwargs:view["flow"]["ocr"]
        memory=lab/narrative_store.FOLDER;memory.mkdir();diary=memory/narrative_store.FILE
        if raw is None:
            script="""const S=require('./web/storylets.js'),M=require('./web/narrative_memory.js'),fs=require('fs');const d=JSON.parse(fs.readFileSync(0,'utf8')),m=S.snapshots(d),j=S.fresh(m),e=S.replay(m,j,'Internacional:2027').active[0],chosen=S.decide(m,j,e.id,'review_cover','Internacional:2027');console.log(M.encode(M.context(d,m),chosen,{...M.empty(),response16:{match:m.at(-1).id,text:'TESTE - declaração R16'}},m,S,'Internacional:2027'))"""
            raw=subprocess.check_output(["node","-e",script],input=json.dumps(view),text=True,cwd=ROOT).strip()
        diary.write_text(json.dumps({"raw":raw}),encoding="utf8")
        before={p:digest(p) for p in [lab/"career_state.json",sb/"career_state.json",sb/"r15_studio_v2_draft.json",base/"data/reference_state.json"]}
        old=diary.read_bytes()
        server=C.create_server(base,0);port=server.server_address[1];server.server_close();server=C.create_server(base,port)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        url=f"http://127.0.0.1:{port}"
        try:
            # Synthetic future test case, isolated in this temporary lab only.
            fixture(lab/Q.FOLDER/Q.BATCHES/"001",19,"2027-06-29","Clube Teste A","Internacional",2,2)
            subprocess.run(["node",str(ROOT/"tests/test_continuity_http.cjs"),url],check=True)
            stored=json.loads(json.loads(diary.read_text())["raw"])
            assert stored["refs"][:4]==json.loads(raw)["refs"]
            assert stored["entries"]["response16"]==json.loads(raw)["entries"]["response16"]
            assert all(digest(p)==h for p,h in before.items())
            if source:assert digest(source)==oldhash
            print("HTTP_CONTINUIDADE_OK | HTTP real + duas inicializações JS (DOM mínimo) + diálogo anterior + nova coletiva + 0 escrita oficial")
        finally:
            C.ocr_status=orig_ocr;server.shutdown();server.server_close();thread.join()
if __name__=="__main__":main()
