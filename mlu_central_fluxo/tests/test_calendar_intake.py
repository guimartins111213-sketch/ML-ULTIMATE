"""Tests of sandbox calendar, real existing R15 evidence, mocked OCR adapter."""
import hashlib,json,shutil,tempfile,threading,unittest,urllib.request,urllib.error,subprocess
from pathlib import Path
from test_continuity import ROOT,C,base_view
import calendar_store as A,evidence_intake as I,evidence_projection as E

def fixture(**kw):
    return {"kind":"fixture","code":"R17-teste","competition":"Liga de teste","opponent":"Clube fictício","venue":"home","status":"scheduled","date":"2027-07-03","end":None,"observed":"2027-06-28","source":"CAPTURA FICTÍCIA - TESTE","match_ref":None,**kw}

class CalendarIntake(unittest.TestCase):
    def test_calendar(self):
        v,_=base_view()
        with tempfile.TemporaryDirectory() as t:
            base=Path(t)/"central";base.mkdir();k=A.known_matches(v)
            a=A.append(base,v,None,fixture());self.assertEqual(a,A.append(base,v,a["revision"],fixture()))
            b=A.append(base,v,a["revision"],fixture(status="postponed",date=None,observed="2027-06-29"));p=A.project(b,k)
            self.assertIsNone(p["next"]);self.assertIn("Adiado",p["fixtures"][-1]["display_status"])
            c=A.append(base,v,b["revision"],fixture(date="2027-07-08",observed="2027-06-30"));self.assertEqual(A.project(c,k)["next"]["date"],"2027-07-08")
            with self.assertRaises(A.Conflict):A.append(base,v,b["revision"],fixture())
            with self.assertRaises(ValueError):A.append(base,v,c["revision"],fixture(opponent="Outro"))
            d=A.append(base,v,c["revision"],fixture(kind="window",code="Janela teste",competition="",opponent="",venue="unknown",status="window",date="2027-07-01",end="2027-07-31"));self.assertEqual(len(A.project(d,k)["windows"]),1)
            self.assertEqual(A.project(d,k)["last_result"],"2027-06-26")
            linked=next(x for x in k.values() if x["round"]==15)
            e=A.append(base,v,d["revision"],fixture(code="R15",competition="Brasileirão Série B",opponent=linked["opponent"],date="2027-06-20",match_ref=linked["id"]))
            self.assertIn("data divergente",next(x for x in A.project(e,k)["fixtures"] if x["code"]=="R15")["display_status"])
    def test_real_evidence_and_mock_ocr(self):
        v=C.project_reference();o=E.project(v)["observations"]
        self.assertEqual(len(o),11);self.assertTrue(any(x["player"]=="Alerrandro" and x["rating"]==7.8 for x in o));self.assertTrue(all(x["kind"]=="transcricao_visual" for x in o))
        raw=(ROOT/"web/evidencias/notas.webp").read_bytes();calls=[]
        def fake(base,C,raw):
            calls.append(1);return [{"text":"03/07/2027","confidence":.99,"box":[[0,0],[1,0],[1,1],[0,1]]}]
        with tempfile.TemporaryDirectory() as t:
            base=Path(t)/"central";base.mkdir()
            sb=base.parent/"sandbox_studio_v2/r15";sb.mkdir(parents=True)
            for a,b in zip(("reference_state.json","reference_state.json","r15_draft.json"),(base.parent/"career_state.json",sb/"career_state.json",sb/"r15_studio_v2_draft.json")):shutil.copyfile(ROOT/"data"/a,b)
            x=I.inspect(base,C,raw,fake);y=I.inspect(base,C,raw,fake)
            self.assertEqual(x["sha256"],hashlib.sha256(raw).hexdigest());self.assertEqual(x["candidates"]["date"],"2027-07-03");self.assertTrue(y["cached"]);self.assertEqual(len(calls),1)
            self.assertFalse((base.parent/"mlu_sandbox_narrativa").exists())
        self.assertIsNone(I.candidates([{"text":"03/07/2027 04/07/2027","confidence":.99}])["date"])
    def test_http(self):
        with tempfile.TemporaryDirectory() as t:
            lab=Path(t)/"MLU_LAB_ETAPA_3_2_OCR";base=lab/"central";shutil.copytree(ROOT,base,ignore=shutil.ignore_patterns("__pycache__"))
            sb=lab/"sandbox_studio_v2/r15";sb.mkdir(parents=True)
            protected=[lab/"career_state.json",sb/"career_state.json",sb/"r15_studio_v2_draft.json"]
            for a,b in zip(("reference_state.json","reference_state.json","r15_draft.json"),protected):shutil.copyfile(base/"data"/a,b)
            before=[p.read_bytes() for p in protected]
            v,_=base_view();original=C.ocr_status;C.ocr_status=lambda *a,**k:v["flow"]["ocr"]
            server=C.create_server(base,0);port=server.server_address[1];server.server_close();server=C.create_server(base,port)
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();url=f"http://127.0.0.1:{port}"
            try:
                def get():return json.load(urllib.request.urlopen(url+"/api/career"))
                self.assertEqual(len(get()["observations"]["observations"]),11)
                req=urllib.request.Request(url+"/api/calendar",json.dumps({"expected":None,"row":fixture()}).encode(),{"Content-Type":"application/json","Origin":url,"X-MLU-Calendar":"1"})
                a=json.load(urllib.request.urlopen(req));self.assertEqual(a,get()["calendar"])
                subprocess.run(["node",str(ROOT/"tests/test_calendar_ui.cjs"),url],check=True)
                self.assertEqual(before,[p.read_bytes() for p in protected])
            finally:C.ocr_status=original;server.shutdown();server.server_close();thread.join()
if __name__=="__main__":unittest.main()
