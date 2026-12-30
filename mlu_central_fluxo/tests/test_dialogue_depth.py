"""End-to-end narrative extension. All new match evidence is synthetic; no AI calls."""
import json, shutil, tempfile, threading, unittest, urllib.request, urllib.error, subprocess
from pathlib import Path
from test_continuity import ROOT,C,base_view,fixture
import continuity as Q

class DialogueDepth(unittest.TestCase):
    def test_multi_match(self):
        with tempfile.TemporaryDirectory() as t:
            lab=Path(t)/"MLU_LAB_ETAPA_3_2_OCR";base=lab/"central";shutil.copytree(ROOT,base,ignore=shutil.ignore_patterns("__pycache__"))
            sb=lab/"sandbox_studio_v2/r15";sb.mkdir(parents=True)
            protected=[lab/"career_state.json",sb/"career_state.json",sb/"r15_studio_v2_draft.json"]
            for a,b in zip(("reference_state.json","reference_state.json","r15_draft.json"),protected):shutil.copyfile(base/"data"/a,b)
            diary=lab/"mlu_sandbox_narrativa/diario_c_v2.json";diary.parent.mkdir();diary.write_text('{"raw":null}');protected.append(diary)
            before=[p.read_bytes() for p in protected]
            v,_=base_view();original=C.ocr_status;C.ocr_status=lambda *a,**k:v["flow"]["ocr"]
            server=C.create_server(base,0);port=server.server_address[1];server.server_close();server=C.create_server(base,port)
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();url=f"http://127.0.0.1:{port}"
            def get():return json.load(urllib.request.urlopen(url+"/api/career"))["handoff"]
            def match(round_,date,gf,ga):
                fixture(lab/Q.FOLDER/Q.BATCHES/f"{round_-16:03d}",round_,date,"Internacional","Clube fictício "+str(round_),gf,ga)
                h=get();self.assertNotIn("error",h);return h
            def choose(case,choice,answer="",ok=True):
                h=get();req=urllib.request.Request(url+"/api/handoff",json.dumps({"expected":h["revision"],"case":case,"choice":choice,"answer":answer}).encode(),{"Content-Type":"application/json","Origin":url,"X-MLU-Handoff":"1"})
                try:r=json.load(urllib.request.urlopen(req));self.assertTrue(ok);return r
                except urllib.error.HTTPError as e:self.assertFalse(ok,e.read());return e.code
            def opened(h):return [c for c in h["cases"] if c["kind"]=="dialogue" and c["status"]=="open"]
            try:
                self.assertFalse(opened(get()))
                h=match(17,"2027-07-02",2,0);first=opened(h)[0]
                self.assertEqual(first["audience"],"Imprensa");self.assertEqual(h,get()) # deterministic on refresh
                self.assertEqual(choose(first["id"],"free","",False),400)
                h=choose(first["id"],"commit","Vamos trabalhar para conseguir uma vitória.")
                self.assertEqual(next(c for c in h["cases"] if c["id"]==first["id"])["progress"],"0/1 vitória · 0/2 resultados")
                h=match(18,"2027-07-06",0,1);self.assertFalse(opened(h));self.assertEqual(h["delta"]["board"],0)
                h=match(19,"2027-07-10",1,1);self.assertLess(h["delta"]["board"],0);self.assertEqual(len(opened(h)),1)
                follow=opened(h)[0];self.assertEqual(follow["parent"],first["id"]);self.assertNotIn("commit",follow["choices"])
                self.assertEqual(choose(follow["id"],"commit","",False),400)
                # Browser-like UI responds freely, then reloads (separate context).
                subprocess.run(["node",str(ROOT/"tests/test_dialogue_ui.cjs"),url],check=True)
                h=get();self.assertFalse(opened(h));self.assertTrue(any("Sem prometer" in x["text"] for x in h["feed"]))
                self.assertEqual(len([x for x in h["feed"] if x["id"]==first["id"]+":evaluation"]),1)
                h=match(20,"2027-07-14",2,1);second=opened(h)[0];self.assertNotEqual(second["id"],first["id"]);self.assertIn("Sem prometer",second["context"])
                choose(second["id"],"commit")
                match(21,"2027-07-18",3,0)
                h=match(22,"2027-07-22",0,0);self.assertGreater(h["delta"]["board"],0)
                self.assertTrue(any(x["id"]==second["id"]+":evaluation" and x["title"]=="Compromisso cumprido" for x in h["feed"]))
                self.assertTrue(all(abs(v)<=.30 for v in h["delta"].values()))
                h=match(23,"2027-07-26",0,2);third=opened(h)[0];self.assertEqual(third["audience"],"Torcida")
                match(24,"2027-08-02",0,1);h=match(25,"2027-08-10",1,1)
                self.assertFalse(any(c["id"]==third["id"] for c in opened(h)))
                self.assertTrue(any(x["id"]==third["id"]+":expired" for x in h["feed"]))
                self.assertLess(abs(h["delta"]["board"]),abs(.12))
                ids=[x["id"] for x in h["feed"]];self.assertEqual(len(ids),len(set(ids)))
                h=match(26,"2027-08-14",0,1);board=opened(h)[0]
                self.assertEqual(board["audience"],"Diretoria")
                self.assertEqual(board["public"],False)
                h=choose(board["id"],"free","Resposta interna de teste")
                self.assertTrue(next(x for x in h["feed"] if x["id"]==board["id"]+":answer")["private"])
                subprocess.run(["node",str(ROOT/"tests/test_dialogue_ui.cjs"),url,"private"],check=True)
                self.assertEqual(before,[p.read_bytes() for p in protected])
                self.assertEqual(h,get())
            finally:C.ocr_status=original;server.shutdown();server.server_close();thread.join()
if __name__=="__main__":unittest.main()
