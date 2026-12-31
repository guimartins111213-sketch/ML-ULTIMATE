"""Synthetic scenarios only: actual calendar journal; no OCR, network or official writes."""
import sys,tempfile,unittest
from datetime import date,timedelta
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import calendar_store as A,dialogue_layer as D

def match(**kw):
    return dict(id="ficticio-1",date="2030-07-01",round=1,opponent="Clube fictício",venue="home",
                status="ocr_partial",competition=None,source="TESTE",**kw)
def fixture(**kw):
    r=dict(kind="fixture",code="2030-R1",competition="Liga fictícia",opponent="Clube fictício",venue="home",
           status="scheduled",date="2030-07-01",end=None,observed="2030-06-29",source="TESTE",match_ref=None)
    return {**r,**kw}
def journal(*rows):
    return dict(revision=None,rows=[{**r,"id":format(i,"032x")} for i,r in enumerate(rows)])
def games(outcomes):
    return [dict(id=f"f{i}",date=str(date(2030,1,1)+timedelta(days=i*4)),round=i+1,opponent=f"Fictício {i}",
                 source=f"TESTE:{i}",result=r,gf=int(r=="V"),ga=int(r=="D")) for i,r in enumerate(outcomes)]
def key(*parts):return ":".join(parts)

class Calibration(unittest.TestCase):
    def test_calendar_confirmation_and_reload(self):
        m=match();known={m["id"]:m}
        view={"career":{"club":"Fictício","season":2030},"integrity":{"reference_sha256":"TESTE"}}
        with tempfile.TemporaryDirectory() as tmp,patch.object(A,"known_matches",return_value=known):
            base=Path(tmp)/"central";base.mkdir()
            original=A.append(base,view,None,fixture())
            path=base.parent/"mlu_sandbox_narrativa"/A.FILE;before=path.read_bytes()
            p=A.project(original,known)
            self.assertEqual(len(p["link_suggestions"]),1)
            proposal=p["link_suggestions"][0]["row"]
            self.assertEqual(proposal["match_ref"],m["id"])
            self.assertEqual(proposal["source"],fixture()["source"])
            self.assertEqual(path.read_bytes(),before)
            saved=A.append(base,view,original["revision"],proposal)
            p=A.project(A.read(base,view),known)
            self.assertEqual(p["link_suggestions"],[])
            self.assertIsNone(p["next"])
            self.assertEqual(p["fixtures"][0]["match"],m)
            self.assertEqual(saved,A.append(base,view,saved["revision"],proposal))
            with self.assertRaises(A.Conflict):A.append(base,view,original["revision"],proposal)

    def test_calendar_ambiguities(self):
        m=match();k={m["id"]:m}
        for alt in (fixture(venue="unknown"),fixture(date="2030-07-02"),fixture(status="postponed",date=None),fixture(opponent="Outro clube")):
            self.assertFalse(A.project(journal(alt),k)["link_suggestions"])
        self.assertFalse(A.project(journal(fixture(),fixture(code="2030-C1",competition="Copa fictícia")),k)["link_suggestions"])
        self.assertFalse(A.project(journal(fixture()),{**k,"second":{**m,"id":"second"}})["link_suggestions"])
        self.assertFalse(A.project(journal(fixture()),{m["id"]:{**m,"status":"scheduled_unconfirmed"}})["link_suggestions"])
        self.assertFalse(A.project(journal(fixture()),{m["id"]:{**m,"competition":"Outra competição"}})["link_suggestions"])
        self.assertFalse(A.project(journal(fixture(match_ref=m["id"]),fixture(code="2030-C1")),k)["link_suggestions"])

    def test_campaign_pacing_and_old_decisions(self):
        for outcomes in ("V"*36,"E"*36,"D"*36,"VVEDDE"*6,"V"*15+"D"*3+"V"*18):
            g=games(outcomes)
            with patch.object(D,"results",return_value=g):
                _,catalog=D.dialogue_candidates({},key)
                p=D.project({},[],key)
                self.assertEqual(p["delta"],dict.fromkeys(D.KEYS,0))
                self.assertEqual(p["evaluations"],[])
                self.assertEqual(len(catalog),12)
                self.assertEqual(p,D.project({},[],key))
                self.assertEqual(len(p["feed"]),len({x["id"] for x in p["feed"]}))
                if outcomes=="V"*36:
                    self.assertEqual(sum(c["rare"] for c in catalog.values()),1)
                    self.assertTrue(any(c["quiet"] for c in catalog.values()))
                    self.assertTrue(any(not c["quiet"] and not c["rare"] for c in list(catalog.values())[5:]))
                    old=next(c for c in catalog.values() if c["quiet"])
                    saved=dict(case=old["id"],kind="dialogue",date=old["anchor"],title="Pauta antiga",choice="free",answer="Vou manter o esquema.")
                    self.assertTrue(any(x["id"]==old["id"]+":answer" for x in D.project({},[saved],key)["feed"]))
                if outcomes.startswith("V"*15+"D"):
                    self.assertEqual(sum(c["rare"] for c in catalog.values()),2)
            with patch.object(D,"results",return_value=g[:18]):
                self.assertEqual(list(D.dialogue_candidates({},key)[1]),list(catalog)[:6])

if __name__=="__main__":unittest.main()
