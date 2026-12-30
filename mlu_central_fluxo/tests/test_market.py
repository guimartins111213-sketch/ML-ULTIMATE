import hashlib, json, shutil, tempfile, threading, unittest, urllib.request, urllib.error, subprocess
from pathlib import Path
from test_continuity import ROOT,C,base_view
import market_store as M

class Market(unittest.TestCase):
    def test_lifecycle_http(self):
        with tempfile.TemporaryDirectory() as t:
            lab=Path(t)/"MLU_LAB_ETAPA_3_2_OCR";base=lab/"central"
            shutil.copytree(ROOT,base,ignore=shutil.ignore_patterns("__pycache__"))
            sb=lab/"sandbox_studio_v2/r15";sb.mkdir(parents=True)
            protected=[lab/"career_state.json",sb/"career_state.json",sb/"r15_studio_v2_draft.json"]
            for a,b in zip(("reference_state.json","reference_state.json","r15_draft.json"),protected):shutil.copyfile(base/"data"/a,b)
            diary=lab/"mlu_sandbox_narrativa/diario_c_v2.json";diary.parent.mkdir();diary.write_text('{"raw":null}')
            protected.append(diary)
            before={p:hashlib.sha256(p.read_bytes()).hexdigest() for p in protected}
            v,_=base_view();original=C.ocr_status;C.ocr_status=lambda *a,**k:v["flow"]["ocr"]
            server=C.create_server(base,0);port=server.server_address[1];server.server_close();server=C.create_server(base,port)
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            url=f"http://127.0.0.1:{port}"
            def get():return json.load(urllib.request.urlopen(url+"/api/career"))["market"]
            def post(row,rev=None,deal=None,valid=True,header=True):
                req=urllib.request.Request(url+"/api/market",json.dumps({"expected":rev,"deal":deal,"row":row}).encode(),{"Content-Type":"application/json","Origin":url,"X-MLU-Market":"1" if header else "0"})
                try:result=json.load(urllib.request.urlopen(req));self.assertTrue(valid);return result
                except urllib.error.HTTPError as e:self.assertFalse(valid);return e.code
            try:
                self.assertEqual(get()["rows"],[])
                row={"player":"Teste A","club":"Clube Teste","direction":"in","type":"loan","status":"inquiry","date":"2027-06-26","window":"closed","source":"print-teste.png","importance":"key","need":"Cobertura defensiva","fee":None,"budget":None}
                self.assertEqual(post(row,valid=False,header=False),400)
                a=post(row);ref=a["latest"][0]["deal"]
                self.assertEqual(len(post(row,a["revision"])["rows"]),1)
                self.assertEqual(post({**row,"status":"confirmed"},valid=False),409)
                self.assertEqual(post({**row,"status":"proposal"},a["revision"],valid=False),400)
                b=post({**row,"status":"confirmed"},a["revision"],ref)
                self.assertIn("ainda não comprovadas",next(x["text"] for x in b["feed"] if x.get("marketLatest")))
                self.assertEqual(post({**row,"status":"effective"},b["revision"],ref,False),400)
                c=post({**row,"status":"effective","window":"open","date":"2027-07-02"},b["revision"],ref)
                self.assertFalse(c["pending"]);self.assertEqual(len(get()["rows"]),3)
                self.assertEqual(len({x["id"] for x in c["feed"]}),len(c["feed"]))
                self.assertTrue(any(x.get("origin")=="fiction" for x in c["feed"]))
                self.assertEqual(get(),c)
                subprocess.run(["node",str(ROOT/"tests/test_market_ui.cjs"),url],check=True)
                self.assertEqual({p:hashlib.sha256(p.read_bytes()).hexdigest() for p in protected},before)
            finally:C.ocr_status=original;server.shutdown();server.server_close();thread.join()
    def test_projection(self):
        row={"player":"Teste B","club":"Clube Teste","direction":"out","type":"transfer","status":"proposal","date":"2027-06-01","window":"unknown","source":"print","importance":"key","need":"","fee":500,"budget":None,"id":"a"*32,"deal":"b"*32}
        before=M.project({"rows":[row],"revision":"test"},"2027-06-02")
        after=M.project({"rows":[row],"revision":"test"},"2027-06-10")
        self.assertFalse(any(x.get("phase")=="board_market" for x in before["feed"]))
        self.assertTrue(any(x.get("phase")=="board_market" for x in after["feed"]))
        self.assertEqual(after["pending"][0]["age"],9)
        refused={**row,"status":"refused","date":"2027-06-11","id":"c"*32}
        result=M.project({"rows":[row,refused],"revision":"test"},"2027-06-11")
        self.assertFalse(result["pending"])
        self.assertFalse(next(x["marketLatest"] for x in result["feed"] if x["id"]=="market:"+row["id"]))
        with self.assertRaises(ValueError):M.validate([row,{**refused,"status":"effective","window":"open"}])
if __name__=="__main__":unittest.main()
