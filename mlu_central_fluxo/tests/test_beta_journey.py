"""Single disposable lab: upload -> synthetic OCR receipt -> local editorial -> reply
-> next preparation, with real HTTP/storage and DOM harness. No model or PES run."""
import json, shutil, tempfile, threading, subprocess, unittest
from pathlib import Path
from unittest.mock import patch
from test_continuity import ROOT,C,Q,base_view,fixture
import career_cycle, capture_inbox, narrative_store

class BetaJourney(unittest.TestCase):
    def test_integrated(self):
        with tempfile.TemporaryDirectory() as tmp:
            lab=Path(tmp)/"MLU_LAB_ETAPA_3_2_OCR";base=lab/"central"
            shutil.copytree(ROOT,base,ignore=shutil.ignore_patterns("__pycache__"))
            sb=lab/"sandbox_studio_v2/r15";sb.mkdir(parents=True)
            pins=[lab/"career_state.json",sb/"career_state.json",sb/"r15_studio_v2_draft.json",base/"data/reference_state.json"]
            for p,n in zip(pins,("reference_state.json","reference_state.json","r15_draft.json","reference_state.json")):
                if p!=base/"data"/n:shutil.copyfile(base/"data"/n,p)
            before=[p.read_bytes() for p in pins]
            v,_=base_view()
            raw=subprocess.check_output(["node","-e","""const S=require('./web/storylets.js'),M=require('./web/narrative_memory.js'),fs=require('fs');const d=JSON.parse(fs.readFileSync(0,'utf8')),m=S.snapshots(d),j=S.fresh(m),e=S.replay(m,j,'Internacional:2027').active[0],chosen=S.decide(m,j,e.id,'review_cover','Internacional:2027');console.log(M.encode(M.context(d,m),chosen,{...M.empty(),response16:{match:m.at(-1).id,text:'TESTE: precisamos melhorar.'}},m,S,'Internacional:2027'))"""],input=json.dumps(v),text=True,cwd=ROOT).strip()
            diary=lab/narrative_store.FOLDER/narrative_store.FILE;diary.parent.mkdir();diary.write_text(json.dumps({"raw":raw}),encoding="utf8")
            staged=Path(tmp)/"staging/001";fixture(staged,17,"2027-07-02","Internacional","Clube fictício",2,0)
            # Only the OCR worker is replaced. Verify exactly the PNGs uploaded by UI;
            # then supply the fixture report, and run the real deterministic editorial.
            calls=[]
            def finish(worker,allow_qwen=False,finish_editorial=False,editorial_only=False):
                self.assertFalse(allow_qwen);self.assertTrue(finish_editorial);calls.append(1)
                target=lab/Q.FOLDER/Q.BATCHES/"001"
                self.assertEqual({p.name:p.read_bytes() for p in target.glob("*.png")},{p.name:p.read_bytes() for p in staged.glob("*.png")})
                shutil.copyfile(staged/Q.REPORT,target/Q.REPORT)
                records=career_cycle.process_pending(base,C,False)
                self.assertEqual(len(records),1);self.assertEqual(records[0]["status"],"deterministic")
                return {"running":False,"owned":False,"exit_code":0,"tail":"TESTE: recibo sintetico"}
            with patch.object(C,"ocr_status",return_value=v["flow"]["ocr"]),patch.object(capture_inbox.Worker,"start",finish),patch.object(career_cycle.E,"local_call",side_effect=AssertionError("Ollama prohibited")) as model:
                server=C.create_server(base,0);port=server.server_address[1];server.server_close();server=C.create_server(base,port)
                th=threading.Thread(target=server.serve_forever,daemon=True);th.start()
                try:
                    subprocess.run(["node",str(ROOT/"tests/test_beta_journey.cjs"),f"http://127.0.0.1:{port}",str(staged)],check=True,timeout=40)
                    saved=json.loads(json.loads(diary.read_text())["raw"]);old=json.loads(raw)
                    self.assertEqual(saved["refs"][:4],old["refs"]);self.assertEqual(saved["entries"]["response16"],old["entries"]["response16"])
                    self.assertEqual(saved["journal"]["decisions"],old["journal"]["decisions"])
                    self.assertEqual(len(saved["entries"]["responsesNext"]),1);self.assertEqual(len(calls),1);model.assert_not_called()
                    self.assertEqual([p.read_bytes() for p in pins],before)
                finally:server.shutdown();server.server_close();th.join()
if __name__=="__main__":unittest.main()
