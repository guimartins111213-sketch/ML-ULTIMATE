"""End-to-end narrative extension. All new match evidence is synthetic; no AI calls."""
import json, shutil, tempfile, threading, unittest, urllib.request, urllib.error, subprocess
from pathlib import Path
from test_continuity import ROOT,C,base_view,fixture
import continuity as Q
import dialogue_layer as D, career_handoff as H
from datetime import date, timedelta
from unittest.mock import patch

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
                self.assertEqual(first["audience"],"Imprensa");self.assertEqual(first["actor"]["origin"],"fiction");self.assertEqual(h,get()) # deterministic on refresh
                self.assertEqual(choose(first["id"],"free","",False),400)
                h=choose(first["id"],"commit","Vamos trabalhar para conseguir uma vitória.")
                self.assertEqual(next(c for c in h["cases"] if c["id"]==first["id"])["progress"],"0/1 vitória · 0/2 resultados")
                h=match(18,"2027-07-06",0,1);self.assertFalse(opened(h));self.assertEqual(h["delta"]["board"],0)
                h=match(19,"2027-07-10",1,1);self.assertLess(h["delta"]["board"],0);self.assertEqual(len(opened(h)),1)
                self.assertEqual(h["reputation"]["evaluated"],1);self.assertEqual(h["reputation"]["fulfilled"],0)
                self.assertLess(next(x["score"] for x in h["relationships"] if x["id"]==first["actor"]["id"]),0)
                follow=opened(h)[0];self.assertEqual(follow["parent"],first["id"]);self.assertEqual(follow["actor"],first["actor"]);self.assertNotIn("commit",follow["choices"])
                self.assertEqual(choose(follow["id"],"commit","",False),400)
                # Browser-like UI responds freely, then reloads (separate context).
                subprocess.run(["node",str(ROOT/"tests/test_dialogue_ui.cjs"),url],check=True)
                h=get();self.assertFalse(opened(h));self.assertTrue(any("Sem prometer" in x["text"] for x in h["feed"]))
                self.assertEqual(len([x for x in h["feed"] if x["id"]==first["id"]+":evaluation"]),1)
                h=match(20,"2027-07-14",2,1);second=opened(h)[0];self.assertNotEqual(second["id"],first["id"]);self.assertEqual(second["actor"],first["actor"]);self.assertIn("Sem prometer",second["context"])
                choose(second["id"],"commit")
                match(21,"2027-07-18",3,0)
                h=match(22,"2027-07-22",0,0);self.assertGreater(h["delta"]["board"],0);self.assertEqual(h["reputation"]["fulfilled"],1)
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
                self.assertTrue(all(abs(x["score"])<=2 for x in h["relationships"]))
                self.assertEqual(h,get())
            finally:C.ocr_status=original;server.shutdown();server.server_close();thread.join()
    def test_personas_rare_and_reputation(self):
        # Immutable synthetic matches, no server, no state writes.
        start=date(2027,7,1)
        games=[{"id":f"f{i}","date":str(start+timedelta(days=i*4)),"round":17+i,
                "gf":1,"ga":0,"opponent":f"Fictício {i}","source":f"test:{i}","result":"V"} for i in range(18)]
        with patch.object(D,"results",return_value=games):
            _,catalog=D.dialogue_candidates({},H.key)
            cases=list(catalog.values())
            self.assertEqual(cases[0]["actor"],cases[1]["actor"])
            self.assertNotEqual(cases[1]["actor"],cases[2]["actor"])
            self.assertEqual(cases[0]["actor"]["origin"],"fiction")
            rare=[c for c in cases if c["rare"]]
            self.assertTrue(rare)
            for a,b in zip(rare,rare[1:]):
                self.assertGreaterEqual(D.age(b["anchor"],a["anchor"]),24)
                self.assertGreaterEqual(int(b["anchor_match"][1:])-int(a["anchor_match"][1:]),6)
            self.assertEqual(len(cases),6) # rare scenes replace, never increase cadence
            no_replies=D.project({},[],H.key)
            self.assertEqual(no_replies["signals"],[])
            self.assertEqual(no_replies["evaluations"],[])
            # Complete one explicit commitment; subsequent evidence only.
            first=cases[0];row={"case":first["id"],"kind":"dialogue","choice":"commit","date":first["anchor"],"title":"Teste"}
            p=D.project({},[row],H.key)
            self.assertEqual(len(p["evaluations"]),1)
            self.assertTrue(p["evaluations"][0][1])
            self.assertGreater(D.relationship_score(p["signals"],games[2]["date"],first["actor"]["id"]),0)
            self.assertEqual(D.relationship_score(p["signals"],games[0]["date"],first["actor"]["id"]),0)
            self.assertLess(D.relationship_score(p["signals"],games[-1]["date"],first["actor"]["id"]),.65)
            self.assertGreater(D.reputation(games,p["evaluations"],games[-1]["date"])["score"],0)
            self.assertEqual(p,D.project({},[row],H.key))
        with patch.object(D,"results",return_value=games[:8]):
            prefix=list(D.dialogue_candidates({},H.key)[1].values())
            self.assertEqual(prefix,cases[:len(prefix)])
        failures=[dict(g,result=("V" if i==0 else "D"),gf=(1 if i==0 else 0),ga=(0 if i==0 else 1)) for i,g in enumerate(games[:8])]
        with patch.object(D,"results",return_value=failures[:3]):
            first=next(iter(D.dialogue_candidates({},H.key)[1].values()))
            row={"case":first["id"],"kind":"dialogue","choice":"commit","date":first["anchor"],"title":"Teste"}
            p=D.project({},[row],H.key);follow=next(c for c in p["cases"].values() if c.get("parent"))
            self.assertEqual(follow["actor"],first["actor"])
            saved=[row,{"case":follow["id"],"kind":"dialogue","choice":"free","date":follow["anchor"],"title":"Retomada","answer":"Prometo vencer uma das próximas duas partidas."}]
        with patch.object(D,"results",return_value=failures):
            p=D.project({},saved,H.key)
            self.assertEqual(len(p["evaluations"]),1)
            self.assertFalse(any(c.get("parent")==follow["id"] for c in p["cases"].values()))
        self.assertEqual(D.actor("Comissão técnica",player="Jogador A")["id"],D.actor("Comissão técnica",player="JOGADOR A")["id"])
        self.assertNotEqual(D.actor("Comissão técnica",player="Jogador A")["id"],D.actor("Comissão técnica",player="Jogador B")["id"])
if __name__=="__main__":unittest.main()
