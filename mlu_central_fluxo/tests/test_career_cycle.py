"""Synthetic-only cycle tests. No actual career, network or Ollama needed."""
import json, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import career_cycle as F, qwen_editorial as E, central as C

class Cycle(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name)/'central';self.base.mkdir()
        (self.base.parent/'mlu_carreira_sandbox').mkdir()
        self.m={'match_id':'TEST ONLY fixture A','batch':'001','date':'2030-01-01','round':17,'home':'Clube Teste A','away':'Clube Teste B','venue':'away','result':{'final_score':{'home':2,'away':1}},'report_sha256':'a'*64}
        self.view={'integrity':{'mode':'lab_verified'}}
        self.calls=[]
        self.patches=[patch.object(C,'project_reference',return_value=self.view),patch.object(C,'local_protections',return_value=self.view['integrity']),patch.object(F,'accepted_matches',return_value=[self.m]),patch.object(F.server_replay,'verify',return_value={'status':'test'})]
        for p in self.patches:p.start();self.addCleanup(p.stop)
    def transport(self,p):
        self.calls.append(p)
        return E.json_bytes({'done':True,'model':E.MODEL,'message':{'content':json.dumps(F.fallback(self.m))}})
    def process(self,enabled=True,transport=None):return F.process_one(self.base,C,self.m,enabled,transport or self.transport)
    def test_once_and_projection(self):
        r=self.process();self.assertEqual(r['status'],'accepted')
        self.assertEqual(self.process(),r);self.assertEqual(len(self.calls),1)
        before=F.path_for(self.base,self.m).read_bytes();view=F.project(self.base,C,self.view)
        self.assertEqual(view['summary'],{'games':1,'wins':0,'draws':0,'losses':1,'points':0,'gf':1,'ga':2})
        self.assertEqual(len(view['items']),2);self.assertEqual(view['attempts'],1)
        for item in view['items']:
            self.assertEqual({k:item[k] for k in ('focus','tone','reaction')},{k:r['selection'][k] for k in ('focus','tone','reaction')})
        self.assertEqual(self.calls[0]['format'],F.contract(self.m))
        self.assertIn('public_context',json.loads(self.calls[0]['messages'][1]['content']))
        self.assertEqual(F.path_for(self.base,self.m).read_bytes(),before);self.assertEqual(len(self.calls),1)
    def test_disabled_does_not_call(self):
        self.assertEqual(self.process(False)['status'],'deterministic')
        self.assertEqual(self.process(True)['status'],'deterministic');self.assertEqual(self.calls,[])
    def test_transport_failure_fallback(self):
        def fail(p):self.calls.append(p);raise TimeoutError()
        r=self.process(transport=fail);self.assertEqual((r['status'],r['reason']),('rejected','transport'))
        self.assertEqual(r['selection'],F.fallback(self.m));self.assertEqual(self.process(),r);self.assertEqual(len(self.calls),1)
    def test_contract_extra_field_rejected(self):
        def invalid(p):
            self.calls.append(p);s={**F.fallback(self.m),'goal_scorers':['inventado']}
            return E.json_bytes({'done':True,'model':E.MODEL,'message':{'content':json.dumps(s)}})
        self.assertEqual(self.process(transport=invalid)['reason'],'contract')
        self.assertEqual(self.process()['status'],'rejected');self.assertEqual(len(self.calls),1)
    def test_competing_attempts(self):
        with ThreadPoolExecutor(max_workers=4) as pool:list(pool.map(lambda _:self.process(),range(4)))
        self.assertEqual(len(self.calls),1);self.assertEqual(F.read_record(self.base,C,self.m)['status'],'accepted')
    def test_source_changed_no_publication(self):
        def changed(p):
            raw=self.transport(p);self.patches[2].stop();self.patches[2]=patch.object(F,'accepted_matches',return_value=[]);self.patches[2].start();self.addCleanup(self.patches[2].stop);return raw
        r=self.process(transport=changed);self.assertEqual(r['reason'],'source_changed');self.assertEqual(F.project(self.base,C,self.view)['items'],[])
    def test_result_away_draw_win_and_unknown(self):
        for home,away,want in [(0,1,3),(2,2,1),(3,2,0)]:
            m={**self.m,'result':{'final_score':{'home':home,'away':away}}};self.assertEqual(F.sporting(m)['points'],want)
        with self.assertRaises(ValueError):F.sporting({**self.m,'result':{'final_score':{'home':None,'away':2}}})
if __name__=='__main__':unittest.main()
