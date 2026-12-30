"""Sandbox-only HTTP and queue integration; no real future games or OCR models."""
import io,json,os,struct,sys,tempfile,threading,shutil,unittest,base64,subprocess
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from unittest.mock import patch
from test_continuity import ROOT,C,Q,base_view,fixture,png
import capture_inbox as I
import review_core as V
import importar
def frame(files,target=None):
    h=json.dumps({"target":target,"files":[{"role":r,"size":len(b)} for r,b in files.items()]}).encode()
    return struct.pack(">I",len(h))+h+b"".join(files.values())
class Inbox(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.lab=Path(self.t.name)/"MLU_LAB_ETAPA_3_2_OCR";self.base=self.lab/"central"
        shutil.copytree(ROOT,self.base,ignore=shutil.ignore_patterns("__pycache__"))
        sb=self.lab/"sandbox_studio_v2/r15";sb.mkdir(parents=True)
        self.protected=[self.lab/"career_state.json",sb/"career_state.json",sb/"r15_studio_v2_draft.json"]
        for dest,src in zip(self.protected,["reference_state.json","reference_state.json","r15_draft.json"]):shutil.copyfile(self.base/"data"/src,dest)
        self.pin=[p.read_bytes() for p in self.protected]
        view,_=base_view();self.mock=patch.object(C,"ocr_status",return_value=view["flow"]["ocr"]);self.mock.start()
        self.lots=self.lab/Q.FOLDER/Q.BATCHES
        self.server=C.create_server(self.base,0);port=self.server.server_address[1];self.server.server_close();self.server=C.create_server(self.base,port)
        self.url=f"http://127.0.0.1:{port}";self.th=threading.Thread(target=self.server.serve_forever,daemon=True);self.th.start()
    def tearDown(self):
        try:self.assertEqual([p.read_bytes() for p in self.protected],self.pin)
        finally:self.server.shutdown();self.server.server_close();self.th.join();self.mock.stop();self.t.cleanup()
    def post(self,path,b,mime="application/json",same_origin=True):
        return urlopen(Request(self.url+"/api/importacao/"+path,data=b,headers={"Origin":self.url if same_origin else "http://example.com","X-MLU-Import":"1","Content-Type":mime}),timeout=5)
    def upload(self,files,target=None):
        with self.post("capturas",frame(files,target),"application/octet-stream") as r:return json.load(r)
    def view(self):return C.project_reference(self.base)["flow"]["continuous"]
    def test_upload_backlog_and_append(self):
        one={"01_central":png("upload FIRST")}
        self.assertEqual(self.upload(one)["batch"],"001")
        self.assertTrue(self.upload(one)["already"])
        self.assertEqual(self.upload({"01_central":png("upload SECOND")})["batch"],"002")
        self.assertEqual([b["status"] for b in self.view()["batches"]],["blocked","queued"])
        self.assertEqual(self.upload({"04_estatisticas":png("upload STATS"),"05_notas":png("upload NOTES")},"001")["count"],3)
        self.assertEqual([b["status"] for b in self.view()["batches"]],["waiting","queued"])
        with self.assertRaises(HTTPError):self.upload({"05_notas":png("upload replacement")},"001")
        with self.assertRaises(HTTPError):self.upload({"05_notas":one["01_central"]},"002")
        with self.assertRaises(HTTPError):self.post("capturas",frame({"06_classificacao":png("cross site")}),"application/octet-stream",False)
        self.assertEqual(len(list(self.lots.iterdir())),2)
        self.assertFalse((self.lots/"001"/Q.REPORT).exists())
    def test_review_and_following_lot(self):
        fixture(self.lots/"001",17,"2027-06-29","Clube Teste A","Internacional",2,1,ambiguous=True)
        fixture(self.lots/"002",18,"2027-07-05","Internacional","Clube Teste B",1,0)
        report=self.lots/"001"/Q.REPORT;original=report.read_bytes()
        row=self.view()["batches"][0];self.assertEqual(row["status"],"review")
        values={f["id"]:1 if f["id"].endswith("home.score") else 2 for f in row["required_review"]}
        b={"batch":"001","report_sha256":row["review_source_sha256"],"confirmed":True,"values":values}
        wrong={**b,"values":{**values,"05_notas:away.score":99}}
        with self.assertRaises(HTTPError):self.post("revisao",json.dumps(wrong).encode())
        with self.post("revisao",json.dumps(b).encode()) as r:self.assertTrue(json.load(r)["saved"])
        self.assertEqual(report.read_bytes(),original)
        self.assertTrue((self.lots/"001"/V.FILE).exists())
        p=self.view();self.assertEqual([m["round"] for m in p["matches"]],[17,18])
        self.assertNotEqual(p["matches"][0]["report_sha256"],C.sha(original))
        self.assertEqual(p["matches"][0]["diagnostic"]["missing_fields"]["goals"],None)
        with self.assertRaises(HTTPError):self.post("revisao",json.dumps(b).encode())
        with self.assertRaises(HTTPError):self.post("processar",b"{}") # no available head
    def test_year_transition_requires_evidence(self):
        before=C.project_reference(self.base)
        script="""const S=require('./web/storylets.js'),M=require('./web/narrative_memory.js'),fs=require('fs');const v=JSON.parse(fs.readFileSync(0,'utf8')),ms=S.snapshots(v);console.log(M.encode(M.context(v,ms),S.fresh(ms),{...M.empty(),response16:{match:ms.at(-1).id,text:'Teste de memória anterior'}},ms,S,'Internacional:2027'));"""
        raw=subprocess.check_output(["node","-e",script],input=json.dumps(before),text=True,cwd=self.base).strip()
        diary=self.lab/"mlu_sandbox_narrativa/diario_c_v2.json";diary.parent.mkdir()
        diary.write_text(json.dumps({"raw":raw}));pin=diary.read_bytes()
        fixture(self.lots/"001",35,"2027-12-23","Internacional","Clube fictício A",1,0)
        fixture(self.lots/"002",1,"2028-01-04","Internacional","Clube fictício B",1,0)
        fixture(self.lots/"003",2,"2028-01-08","Internacional","Clube fictício C",0,0)
        v=self.view();self.assertEqual(len(v["matches"]),1)
        row=v["batches"][1];self.assertEqual(row["status"],"review")
        self.assertEqual([f["id"] for f in row["required_review"]],["01_central:date"])
        b={"batch":"002","report_sha256":row["review_source_sha256"],"confirmed":True,"values":{"01_central:date":"2029-01-04"}}
        with self.assertRaises(HTTPError):self.post("revisao",json.dumps(b).encode())
        b["values"]["01_central:date"]="2028-01-04"
        with self.post("revisao",json.dumps(b).encode()) as r:self.assertTrue(json.load(r)["saved"])
        v=self.view();self.assertEqual([m["round"] for m in v["matches"]],[35,1,2])
        self.assertEqual([m["status"] for m in v["matches"]],["ocr_partial"]*3)
        self.assertEqual([m["date"] for m in v["matches"]],["2027-12-23","2028-01-04","2028-01-08"])
        import server_replay
        after=C.project_reference(self.base)
        self.assertEqual(after["career"]["season"],before["career"]["season"])
        self.assertEqual(after["integrity"]["revision"],4)
        server_replay.verify(raw,after,self.base)
        self.assertEqual(diary.read_bytes(),pin)
        with urlopen(self.url+"/api/career") as r:hub=json.load(r)
        self.assertEqual(hub["handoff"]["trajectory"]["year"],"2028")
        self.assertTrue(any(x["title"]=="Novo ano de carreira: 2028" for x in hub["handoff"]["trajectory"]["archive"]))
    def test_queue_stops_no_retries(self):
        rows=[{"id":"001","status":"waiting","files":[{"role":s} for s in Q.CORE]}, {"id":"002","status":"review","files":[],"message":"review"}]
        with patch.object(importar.C,"project_reference",side_effect=[{"flow":{"continuous":{"next_batch":"001","batches":rows}}},{"flow":{"continuous":{"next_batch":"002","batches":rows}}},{"flow":{"continuous":{"next_batch":"002","batches":rows}}}]),patch.object(importar,"run_import",return_value=0) as run:
            self.assertEqual(importar.run_queue(None),0);run.assert_called_once()
    def test_browser_transport(self):
        subprocess.run(["node",str(ROOT/"tests/test_inbox_ui.cjs"),self.url],input=json.dumps(base64.b64encode(png("UI upload test only")).decode()),text=True,check=True)
    def test_malformed_upload(self):
        blob=frame({"01_central":png("invalid")})
        for n in [len(blob)-1,len(blob)+1,4]:
            with self.assertRaises(ValueError):I.read_frame(io.BytesIO(blob),n,C)
if __name__=="__main__":unittest.main(verbosity=2)
