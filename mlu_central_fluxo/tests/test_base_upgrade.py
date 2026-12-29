"""Real audit input + controlled report mutation; strict replay and mocked Ollama."""
import json,unittest,hashlib,os,tempfile,shutil
from pathlib import Path
from unittest.mock import patch
from test_continuity import ROOT,C,Q,base_view,fixture
import numeric_recovery as N
import partial_view,server_replay,narrative_store,qwen_editorial as E
AUDIT=json.loads((ROOT/"data/r16_auditoria_independente.json").read_text())
class Numeric(unittest.TestCase):
    def test_real_audit_values(self):
        v=N.independent_audit(AUDIT,AUDIT["files"],"Botafogo","Internacional")
        self.assertEqual(len(v),36)
        exp=[[47,[9,8],[0,0],1,0,[33,24],2,11,0,0],[53,[6,4],[0,0],1,0,[68,55],0,6,3,6]]
        for s,expected in zip(("home","away"),exp):
            self.assertEqual([v["04_estatisticas:"+s+"."+k]["value"] for k in N.STAT_KEYS],expected)
        self.assertEqual([v["06_classificacao:away."+k]["value"] for k in N.TABLE_KEYS],[28,15,8,4,3,21,13,8])
        self.assertEqual(N.independent_audit(AUDIT,{},"Botafogo","Internacional"),{})
    def test_independent_foul_and_offside_counts(self):
        self.assertTrue(partial_view.value_is_valid("pair",[0,2],"fouls"))
        self.assertFalse(partial_view.value_is_valid("pair",[0,2],"shots"))
        attempts=[{"variant":v,"confidence":.99,"box":[1,2,3,4],"raw":"0 (2)"} for v in ("wide_gray","wide_binary")]
        self.assertEqual(N.from_recrops(attempts,"pair","fouls")["value"],[0,2])
        self.assertIsNone(N.from_recrops(attempts,"pair","shots"))
        attempts[1]["box"]=[2,3,4,5]
        self.assertIsNone(N.from_recrops(attempts,"pair","fouls"))

    def test_adjacent_numbers_and_namesakes(self):
        self.assertIsNone(N.parse("int","1 1"))
        self.assertEqual(N.parse("signed","− 4"),-4)
        audit={"files":{"screen":"pinned"},"regions":{"06_classificacao":{
            "row":{"exit_code":0,"raw":"12 BOTAFOGO-SP 19 16 6 1 9 15 18 -3","box":[0,0,20,20]}}}}
        self.assertEqual(N.independent_audit(audit,audit["files"],"Botafogo","Internacional"),{})

    def test_recrop_guard(self):
        a=[{"variant":x,"raw":"0","confidence":.94,"box":[1,2,3,4]} for x in ("wide_gray","wide_binary")]
        self.assertEqual(N.from_recrops(a,"int")["value"],0)
        b=[a[0],{**a[1],"raw":"1"}];self.assertIsNone(N.from_recrops(b,"int"))
        self.assertIsNone(N.from_recrops([a[0],{**a[1],"confidence":.5}],"int"))
        self.assertFalse(N.consistent_existing({"normalized":1,"options":[1]},0))
        self.assertFalse(N.eligible("04_estatisticas","home.score","int"))
    def test_projection_on_controlled_missing_fields(self):
        # Synthetic report with hashes of the real screens, not actual PC OCR report.
        with tempfile.TemporaryDirectory() as t:
            f=Path(t)/"001";fixture(f,16,"2027-06-26","Botafogo","Internacional",2,2)
            r=json.loads((f/Q.REPORT).read_text());h=AUDIT["files"]
            r["prints"]=h;r["capture_count"]=4;r["missing_screen_roles"]=["02_escalacao","03_plano"];d=r["partial_diagnostic"]
            d["capture_count"]=4;d["present_screen_roles"]=["01_central","04_estatisticas","05_notas","06_classificacao"];d["missing_screen_roles"]=r["missing_screen_roles"]
            d["missing_fields"].pop("standings_after",None)
            def row(k,kind,v=None):return {"k":k,"label":k,"kind":kind,"raw":"","normalized":v,"attempts":[],"confidence":.99}
            for role,s in d["screens"].items():
                name=role+".webp";s["filename"]=name;s["sha256"]=h[name]
            d["screens"]["04_estatisticas"]["rows"] += [row(s+"."+k,kind) for s in ("home","away") for k,kind in zip(N.STAT_KEYS,N.STAT_KINDS)]
            d["screens"]["06_classificacao"]={"role":5,"filename":"06_classificacao.webp","sha256":h["06_classificacao.webp"],"ocr_calls":18,"seconds":0,"rows":[row("home.team","team","Botafogo"),row("away.team","team","Internacional")]+[row(s+"."+k,"signed" if k=="gd" else "int") for s in ("home","away") for k in N.TABLE_KEYS]}
            d["ocr_calls"]=sum(s["ocr_calls"] for s in d["screens"].values())
            sha="a"*64
            before=partial_view.project(r,h,C.REMOTE_PINS,sha)
            after=partial_view.project(r,h,C.REMOTE_PINS,sha,independent_audit=AUDIT)
            self.assertEqual(len(before["review_fields"])-len(after["review_fields"]),36)
            self.assertEqual(after["score"],before["score"]);self.assertEqual(after["report_sha256"],sha)
            self.assertEqual(after["missing_fields"]["goals"],None)
            self.assertEqual(after["standings"][1]["gd"],8)
            corners=next(row for row in d["screens"]["04_estatisticas"]["rows"] if row["k"]=="home.corners")
            corners["numeric_recrops"]=[{"variant":v,"confidence":.99,"box":[1,2,3,4],"raw":"3"} for v in ("wide_gray","wide_binary")]
            conflicting=partial_view.project(r,h,C.REMOTE_PINS,sha,independent_audit=AUDIT)
            pending=next(f for f in conflicting["review_fields"] if f["id"]=="04_estatisticas:home.corners")
            self.assertIn("divergem",pending["reason"])
            self.assertEqual(conflicting["score"],after["score"])
class ReplayAndEditorial(unittest.TestCase):
    def setUp(self):
        self.view,raw=base_view()
        self.raw=raw
    def test_actual_diary_and_invalid_decision(self):
        if self.raw is None:self.skipTest("Real diary missing")
        a=server_replay.verify(self.raw,self.view)
        self.assertEqual(a["decisions"],1)
        b=json.loads(self.raw);b["journal"]["decisions"][0]["choice"]="fake_choice"
        with self.assertRaises(ValueError):narrative_store.validate(json.dumps(b),self.view)
    def test_one_call_strict_result(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);base=root/"central";base.mkdir()
            m=E.matches(self.view)[0];calls=[]
            def valid(payload):
                calls.append(payload)
                v={"schema":E.SCHEMA,"match_id":m["match_id"],"source_sha256":m["report_sha256"],"focus":"defesa"}
                return E.json_bytes({"done":True,"model":E.MODEL,"message":{"content":json.dumps(v)}})
            with patch.object(C,"local_protections",return_value={"mode":"lab_verified"}):
                self.assertEqual(E.run_once(base,self.view,C,m,valid)["status"],"accepted")
                with self.assertRaises(ValueError):E.run_once(base,self.view,C,m,valid)
            self.assertEqual(len(calls),1);self.assertEqual(E.public_items(base,self.view,C)[0]["class"],"qwen_editorial")
            self.assertFalse(calls[0]["stream"])
    def test_failure_no_retry_or_publish(self):
        with tempfile.TemporaryDirectory() as t:
            base=Path(t)/"central";base.mkdir();m=E.matches(self.view)[0];calls=[]
            def fail(p):calls.append(p);raise TimeoutError
            self.assertEqual(E.run_once(base,self.view,C,m,fail)["status"],"rejected")
            with self.assertRaises(ValueError):E.run_once(base,self.view,C,m,fail)
            self.assertEqual(len(calls),1);self.assertEqual(E.public_items(base,self.view,C),[])
            with self.assertRaises(ValueError):E.validate({"schema":E.SCHEMA,"match_id":m["match_id"],"source_sha256":m["report_sha256"],"focus":"defesa","headline":"inventado"},m)
if __name__=="__main__":unittest.main(verbosity=2)
