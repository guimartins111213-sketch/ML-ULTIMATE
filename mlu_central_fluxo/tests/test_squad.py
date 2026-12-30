import hashlib,json,shutil,tempfile,threading,unittest,urllib.request,urllib.error,subprocess
from pathlib import Path
from test_continuity import ROOT,C,base_view
import squad_store as S

def row(action,date="2027-06-12",**kw):
    return {"player":"Teste Elenco","action":action,"date":date,"source":"evidencia-teste.png","position":"","importance":"unknown","match":None,"participation":None,"rating":None,**kw}

class Squad(unittest.TestCase):
    def test_rules(self):
        refs={f"m{i}":{"id":f"m{i}","date":f"2027-06-{i+10:02d}"} for i in range(1,6)}
        rows=[{**row("profile","2027-06-10",position="ZC",importance="key"),"id":"0"*32}]
        for i in range(1,5):
            rows.append({**row("participation",refs[f"m{i}"]["date"],match=f"m{i}",participation="not_played" if i<4 else "starter",rating=7 if i==4 else None),"id":str(i)*32})
        def proj(rs,m=[]):return S.project({"rows":rs,"revision":None},{"rows":m},refs)
        p=proj(rows[:4]);self.assertEqual(len(p["pending"]),1);self.assertTrue(any(x["class"]=="editorial_proposal" for x in p["feed"]))
        p=proj(rows);self.assertFalse(p["pending"]);self.assertEqual(p["players"][0]["starts"],1)
        self.assertTrue(any(x["id"].endswith(":resolved") for x in p["feed"]))
        injured={**row("injury","2027-06-10"),"id":"a"*32};p=proj([rows[0],injured,*rows[1:4]])
        self.assertFalse(p["pending"]);self.assertFalse(any(x["id"].endswith(":opened") for x in p["feed"]))
        moved={"id":"f"*32,"player":"Teste Elenco","date":"2027-06-20","status":"effective","direction":"out","source":"print"}
        p=proj(rows,[moved]);self.assertEqual(p["players"][0]["membership"],"departed");self.assertTrue(any(x["title"]=="Reavaliar reposição" for x in p["pending"]))
        self.assertTrue(any(x["id"].endswith(":resolved") for x in p["feed"]))
        self.assertTrue(any(x["id"].endswith(":moved") for x in proj(rows[:4],[moved])["feed"]))
        pending={**moved,"player":"Outro","direction":"in","status":"confirmed"}
        self.assertEqual(next(x for x in proj(rows,[pending])["players"] if x["player"]=="Outro")["availability"],"Aguardando chegada efetiva")
        with self.assertRaises(ValueError):S.validate([rows[0],rows[1],{**rows[1],"id":"a"*32,"participation":"starter"}],refs)

    def test_http(self):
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
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();url=f"http://127.0.0.1:{port}"
            def get():return json.load(urllib.request.urlopen(url+"/api/career"))["squad"]
            def post(r,rev=None,valid=True,header=True):
                req=urllib.request.Request(url+"/api/squad",json.dumps({"expected":rev,"row":r}).encode(),{"Content-Type":"application/json","Origin":url,"X-MLU-Squad":"1" if header else "0"})
                try:b=json.load(urllib.request.urlopen(req));self.assertTrue(valid);return b
                except urllib.error.HTTPError as e:self.assertFalse(valid);return e.code
            try:
                self.assertEqual(get()["players"],[])
                profile=row("profile",position="ZC",importance="key")
                self.assertEqual(post(profile,valid=False,header=False),400)
                a=post(profile);self.assertEqual(len(post(profile,a["revision"])["rows"]),1)
                self.assertEqual(post(row("injury"),valid=False),409)
                b=post(row("injury"),a["revision"]);self.assertIn("Lesão",b["players"][0]["availability"])
                c=post(row("suspension","2027-06-13"),b["revision"]);self.assertIn("Suspensão",c["players"][0]["availability"])
                d=post(row("recovered","2027-06-14"),c["revision"]);self.assertEqual(d["players"][0]["availability"],"Suspensão registrada")
                e=post(row("cleared","2027-06-15"),d["revision"]);self.assertEqual(e["players"][0]["availability"],"Condição de jogo não confirmada")
                self.assertEqual(post(row("participation",match="fake",participation="starter"),e["revision"],False),400)
                m=e["matches"][1];f=post(row("participation",m["date"],match=m["id"],participation="starter",rating=7),e["revision"])
                self.assertEqual(f["players"][0]["starts"],1);self.assertEqual(get(),f)
                subprocess.run(["node",str(ROOT/"tests/test_squad_ui.cjs"),url],check=True)
                self.assertEqual(before,{p:hashlib.sha256(p.read_bytes()).hexdigest() for p in protected})
                self.assertFalse((diary.parent/"mercado_v1.json").exists())
            finally:C.ocr_status=original;server.shutdown();server.server_close();thread.join()
if __name__=="__main__":unittest.main()
