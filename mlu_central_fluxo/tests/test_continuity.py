"""Contract tests only: synthetic future dates/teams/scores, never shipped as evidence.
Optional MLU_REAL_DIARY points at user diary (read-only, not bundled).
"""
import sys, json, hashlib, os, tempfile, unittest, zlib, struct, shutil, subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import central as C, continuity as Q, narrative_store, partial_view

def png(tag):
    def chunk(k,b):return struct.pack(">I",len(b))+k+b+struct.pack(">I",zlib.crc32(k+b))
    return b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",1,1,8,2,0,0,0))+chunk(b"tEXt",b"Comment\0TEST ONLY "+tag.encode())+chunk(b"IDAT",zlib.compress(b"\0\0\0\0"))+chunk(b"IEND",b"")

def fixture(folder,round_,date,home,away,gf,ga,*,ambiguous=False,all_screens=False):
    folder.mkdir(parents=True,exist_ok=True)
    roles=C.PRINT_STEMS if all_screens else ("01_central","04_estatisticas","05_notas")
    prints={};screens={};issues=[]
    def row(k,v,kind):
        return {"k":k,"label":k,"raw":str(v),"normalized":v,"kind":kind,"critical":True,"confidence":.99,
                "attempts":[{"normalized":v,"confidence":.99,"normalization":[]}],"box":[0,0,10,10]}
    for role in roles:
        name=role+".png";data=png(folder.name+role);(folder/name).write_bytes(data);prints[name]=C.sha(data)
        if role=="01_central":
            rows=[row("home",home,"team"),row("away",away,"team"),row("date",date,"date"),row("round",round_,"int"),
                  row("venue","home" if home=="Internacional" else "away","venue"),row("kickoff","21:00","time")]
        else:
            rows=[row("home.team",home,"team"),row("away.team",away,"team")]
            if role in ("04_estatisticas","05_notas"):
                rows.extend([row("home.score",gf if home=="Internacional" else ga,"int"),
                             row("away.score",ga if home=="Internacional" else gf,"int")])
                if role=="05_notas" and ambiguous:rows[-1]["normalized"]=99
        screens[role]={"role":C.PRINT_STEMS.index(role),"filename":name,"sha256":prints[name],"rows":rows,"ocr_calls":len(rows),"seconds":.1}
    missing=[s for s in C.PRINT_STEMS if s not in roles]
    nulls={k:None for k in ("goals","goal_minutes","assists","substitutions","expected_points","lineups","captains","starting_eleven","formations","tactical_plan","standings_after")}
    report={"version":"1.1","remote_version":"1.1","command":"ocr","partial":True,"career_batch":folder.name,
          "revision":4,"applied_matches":2,"integrity_ok":True,"hashes_before":C.REMOTE_PINS,"hashes_after":C.REMOTE_PINS,
          "prints":prints,"capture_count":len(roles),"missing_screen_roles":missing,"canonical_validated":False,"state_committed":False,
          "status":"OCR_PARCIAL_CANDIDATOS_NAO_VALIDADOS","exit_code":0,
          "partial_diagnostic":{"kind":"partial_ocr_diagnostic","backend":"RapidOCR local (OCR 4.4.1 congelado)","capture_count":len(roles),
          "present_screen_roles":list(roles),"missing_screen_roles":missing,"missing_fields":nulls,"canonical_validated":False,
          "state_committed":False,"canonical_preview":None,"state_writes":0,"ollama_calls":0,"screens":screens,"issues":issues,
          "ocr_calls":sum(s["ocr_calls"] for s in screens.values()),"ocr_count_complete":True}}
    (folder/Q.REPORT).write_text(json.dumps(report),encoding="utf8")

def base_view():
    view=C.project_reference();view["integrity"]["mode"]="lab_verified"
    n=view["factual"]["next_match"]
    raw_path=os.environ.get("MLU_REAL_DIARY")
    raw=None
    if raw_path:
        b=Path(raw_path).read_bytes();raw=json.loads(b)["raw"]
        report_hash=json.loads(raw)["refs"][-1][1].split(":")[1]
    else:report_hash=hashlib.sha256(b"TEST R16 CONTRACT ONLY").hexdigest()
    p={"kind":"partial_review","report_sha256":report_hash,"identity_ok":True,"canonical_validated":False,"state_committed":False,"state_writes":0,"ollama_calls":0,
       "context":{**{k:n[k] for k in ("round","date","venue")},"home":"BOTAFOGO","away":"INTERNACIONAL","kickoff":"21:00"},
       "score":{"home":2,"away":2},"mvp":{"side":"away","name":"Alerrandro","rating":7.7},
       "review_fields":[],"recovered_fields":[],"issues":[],"standings":[{"side":"home","team":"BOTAFOGO","position":1,"points":37,"played":15,"gd":15},{"side":"away","team":"INTERNACIONAL","position":3,"points":28,"played":15,"gd":None}]}
    view["flow"]["ocr"].update(status="partial_review",partial=p,files=[]);return view,raw

class Contracts(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.base=self.root/"central";self.base.mkdir()
        self.lots=self.root/Q.FOLDER/Q.BATCHES
        self.view,self.raw=base_view()
    def tearDown(self):self.tmp.cleanup()
    def project(self):
        v=self.view
        v["flow"]["continuous"]=Q.load(self.base,C,v["integrity"],v["flow"]["ocr"],v["factual"]["next_match"],set())
        return v["flow"]["continuous"]
    def test_awaiting(self):
        self.assertEqual(self.project()["matches"],[])
        self.assertEqual(self.project()["next_batch"],"001")
    def test_away_and_postponed_round_order(self):
        # Synthetic test values, deliberately nonconsecutive round numbers.
        fixture(self.lots/"001",19,"2027-06-29","Clube Teste A","Internacional",2,1)
        fixture(self.lots/"002",17,"2027-07-05","Internacional","Clube Teste B",1,3,all_screens=True)
        p=self.project();self.assertEqual([m["round"] for m in p["matches"]],[19,17])
        self.assertEqual(p["matches"][0]["result"]["final_score"],{"home":1,"away":2})
        self.assertEqual(p["matches"][1]["capture_count"],6);self.assertEqual(p["next_batch"],"003")
    def test_hole_and_preceding_block(self):
        fixture(self.lots/"002",18,"2027-07-05","Clube Teste A","Internacional",2,1)
        self.assertEqual(self.project()["matches"],[])
        fixture(self.lots/"001",17,"2027-06-29","Clube Teste B","Internacional",2,1,ambiguous=True)
        p=self.project();self.assertEqual(p["matches"],[]);self.assertEqual([b["status"] for b in p["batches"]],["review","queued"])
    def test_changed_capture(self):
        fixture(self.lots/"001",17,"2027-06-29","Clube Teste A","Internacional",2,1)
        self.assertEqual(len(self.project()["matches"]),1)
        (self.lots/"001"/"05_notas.png").write_bytes(png("changed"))
        self.assertEqual(self.project()["matches"],[])
    def test_date_reject_and_duplicate(self):
        fixture(self.lots/"001",17,"2027-06-26","Clube Teste A","Internacional",2,1)
        self.assertEqual(self.project()["matches"],[])
        fixture(self.lots/"001",17,"2027-06-29","Clube Teste A","Internacional",2,1)
        fixture(self.lots/"002",18,"2027-07-05","Clube Teste A","Internacional",2,1)
        shutil.copyfile(self.lots/"001"/"01_central.png",self.lots/"002"/"01_central.png")
        self.assertEqual(len(self.project()["matches"]),1)
    def test_replay_two_branches_and_diary(self):
        for ga in (0,1,2,3):
            fixture(self.lots/"001",17,"2027-06-29","Clube Teste A","Internacional",2,ga)
            self.assertEqual(len(self.project()["matches"]),1)
            payload={"data":self.view,"raw":self.raw,"ga":ga}
            result=subprocess.run(["node",str(ROOT/"tests/test_continuity.cjs")],input=json.dumps(payload),text=True,capture_output=True)
            self.assertEqual(result.returncode,0,result.stderr[:1000])
            raw=json.loads(result.stdout)["raw"];narrative_store.validate(raw,self.view)
    def test_hash_original_diary(self):
        path=os.environ.get("MLU_REAL_DIARY")
        if not path:self.skipTest("Diário real opcional não fornecido")
        b=Path(path).read_bytes();self.assertEqual(self.raw,json.loads(b)["raw"])
        self.assertEqual(Path(path).read_bytes(),b)

if __name__=="__main__":unittest.main(verbosity=2)
