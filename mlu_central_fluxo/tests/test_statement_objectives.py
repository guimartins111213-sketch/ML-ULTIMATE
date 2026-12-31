"""Narrative intent, board assessment and Qwen input; isolated synthetic data only."""
import json, tempfile, unittest, subprocess
from datetime import date,timedelta
from unittest.mock import patch
from pathlib import Path
from test_continuity import ROOT,C,base_view,fixture
import continuity as Q, statement_intent as I, dialogue_layer as D, season_objectives as O
import career_handoff as H, career_cycle as F

class Intelligence(unittest.TestCase):
    def test_intents_and_ambiguity(self):
        for text,kind in [
            ("Acho que a equipe pode evoluir.","opinion"),("Critico nossa organização.","critique"),
            ("Parabéns pelo esforço.","praise"),("Mudamos porque havia necessidade.","justification"),
            ("Prometo trabalhar mais.","promise"),("Me comprometo a ouvir o grupo.","commitment"),
            ("Vamos tentar melhorar.","intention")]:
            self.assertIn(kind,I.interpret(text)["types"])
        exact="Me comprometo a vencer pelo menos uma das próximas duas partidas."
        self.assertEqual(I.interpret(exact)["goal"],"win_one_next_two")
        for text in ("Não "+exact,"Se possível, "+exact,"Ele disse: "+exact,'"'+exact+'"',exact+" Talvez.",exact+" Mas não garanto.", "Prometo vencer uma das próximas duas partidas?"):
            self.assertIsNone(I.interpret(text)["goal"],text)
        self.assertNotIn("promise",I.interpret("Não prometo uma vitória.")["types"])
        self.assertNotIn("commitment",I.interpret("Se vencer, me comprometo com a meta.")["types"])
        self.assertIsNone(I.interpret("Vamos trabalhar para vencer.")["goal"])
    def test_context_and_campaign_diversity(self):
        a=I.interpret("Vou manter o esquema. A defesa merece atenção.")
        b=I.interpret("Vou mudar o esquema. Precisamos melhorar a defesa.")
        self.assertEqual(I.compare(b,a),"possible_revision")
        self.assertIsNone(b["goal"])
        for phrase in ("Não vou mudar o esquema.", "Talvez vou mudar o esquema.", "Ele disse: vou mudar o esquema."):
            self.assertNotEqual(I.compare(I.interpret(phrase),a),"possible_revision")
        actors=[D.actor("Imprensa"),D.actor("Imprensa",2),D.actor("Diretoria",club="Internacional"),D.actor("Torcida"),D.actor("Comissão técnica",player="Jogador fictício")]
        self.assertEqual(len(set(I.followup(b,x,"Adversário fictício") for x in actors)),5)
        self.assertIsNone(I.followup("Se possível, prometo melhorar a defesa."))
        for outcomes in ("V"*36,"D"*36,"E"*36,"VEDDVVEED"*4):
            games=[{"id":f"g{i}","source":f"test:{i}","round":i+1,"date":str(date(2030,1,1)+timedelta(days=i*4)),
                    "result":r,"gf":int(r=="V"),"ga":int(r=="D"),"opponent":f"Fictício {i}"} for i,r in enumerate(outcomes)]
            with patch.object(D,"results",return_value=games):
                catalog=D.dialogue_candidates({},H.key)[1]
                projected=D.project({},[],H.key)
                self.assertEqual(projected["delta"],dict.fromkeys(D.KEYS,0))
                self.assertFalse(projected["evaluations"])
                self.assertEqual(len(catalog),12)
                ids=[r["id"] for r in projected["feed"]]
                self.assertEqual(len(ids),len(set(ids)))
                self.assertGreater(len(set(r["title"] for r in projected["feed"])),1)
                if outcomes[0] in "VE" and len(set(outcomes))==1:
                    quiet=next(c for c in catalog.values() if c["quiet"])
                    self.assertFalse(any(x.startswith(quiet["id"]+":") for x in ids))
                    saved={"case":quiet["id"],"kind":"dialogue","choice":"free","date":quiet["anchor"],"title":"Conversa anterior","answer":"Vou manter o esquema."}
                    self.assertTrue(any(r["id"]==quiet["id"]+":answer" for r in D.project({},[saved],H.key)["feed"]))
                if len(set(outcomes))==1 and outcomes[0]=="D":
                    self.assertFalse(any(c["quiet"] for c in catalog.values()))
                self.assertEqual(projected,D.project({},[],H.key))

    def test_continuity_context_and_objectives(self):
        with tempfile.TemporaryDirectory() as td:
            base=Path(td)/"central";base.mkdir();v,_=base_view()
            # Replay with real shared JS rules; a valid older prefix diary.
            script="""const S=require('./web/storylets.js'),M=require('./web/narrative_memory.js'),fs=require('fs');const v=JSON.parse(fs.readFileSync(0,'utf8')),ms=S.snapshots(v);console.log(M.encode(M.context(v,ms),S.fresh(ms),{...M.empty(),response16:{match:ms.at(-1).id,text:'Critico a organização porque precisamos melhorar.'}},ms,S,'Internacional:2027'));"""
            raw=subprocess.check_output(["node","-e",script],input=json.dumps(v),text=True,cwd=ROOT).strip()
            folder=base.parent/"mlu_sandbox_narrativa";folder.mkdir();diary=folder/"diario_c_v2.json";diary.write_text(json.dumps({"raw":raw}))
            # Replay subprocess reads UI rule files at base.
            (base/"replay_server.cjs").write_bytes((ROOT/"replay_server.cjs").read_bytes())
            import shutil;shutil.copytree(ROOT/"web",base/"web")
            def add(r,date,gf,ga):
                fixture(base.parent/Q.FOLDER/Q.BATCHES/f"{r-16:03}",r,date,"Internacional","Clube fictício "+str(r),gf,ga)
                v["flow"]["continuous"]=Q.load(base,C,v["integrity"],v["flow"]["ocr"],v["factual"]["next_match"],set())
            add(17,"2027-07-02",1,0)
            first=next(iter(D.dialogue_candidates(v,H.key)[1]))
            rows=[{"case":first,"kind":"dialogue","choice":"free","title":"Teste","date":"2027-07-02","answer":"Prometo vencer uma das próximas duas partidas."}]
            self.assertIn("0/1",D.project(v,rows,H.key)["cases"][first]["progress"])
            add(18,"2027-07-06",0,1);add(19,"2027-07-10",0,1)
            h=D.project(v,rows,H.key)
            self.assertLess(h["delta"]["board"],0)
            self.assertEqual(sum(x["id"]==first+":evaluation" for x in h["feed"]),1)
            self.assertEqual(len([x for x in h["cases"].values() if x.get("parent")==first]),1)
            v["market"]={"latest":[{"status":"proposal","direction":"in","date":"2027-07-10","fee":200,"budget":100}]}
            o=O.project(v,rows,h)
            self.assertIn("Não há objetivos oficiais",o["official"]);self.assertIn("1/1",o["goals"][2]["detail"])
            self.assertIn("1 não cumprido",o["goals"][3]["detail"])
            self.assertLessEqual(abs(o["confidence"]),.30)
            add(20,"2027-07-14",0,1)
            board=[c for c in D.dialogue_candidates(v,H.key)[1].values() if c["audience"]=="Diretoria"][0]
            rows.append({"case":board["id"],"kind":"dialogue","choice":"free","title":"Teste interno","date":"2027-07-14","answer":"Parabéns. Informação privada."})
            (folder/H.FILE).write_text(json.dumps({"scope":H.scope(v),"rows":rows}))
            m=F.accepted_matches(v)[-1]
            context=I.editorial_context(base,v,m)
            self.assertEqual(context,[{"source":"collective","types":["critique","justification"]},{"source":"dialogue","types":["promise"]}])
            brief=I.editorial_brief(base,v,m);self.assertEqual(sum(brief["form"].values()),5);packet=F.payload(m,context,brief);data=json.loads(packet["messages"][1]["content"])
            self.assertEqual(packet["format"],F.enriched_contract(m))
            self.assertEqual(data["prior_statement_categories"],context)
            self.assertNotIn("Informação privada",json.dumps(packet,ensure_ascii=False))
            self.assertEqual(json.loads(diary.read_text())["raw"],raw)
            # Future board reply remains private even with a later target.
            self.assertEqual(I.editorial_context(base,v,{**m,"date":"2027-07-20"}),context)
            # Divergent source diary never contributes context.
            bad=json.loads(raw);bad["refs"][-1][1]="ocr:"+"b"*64;diary.write_text(json.dumps({"raw":json.dumps(bad)}))
            self.assertEqual(I.public_collectives(base,v),[])
    def test_career_trajectory(self):
        # Artificial competition labels, calendar year rollover, crisis and recovery.
        v={"career":{"club":"Internacional","manager":"Fábio Matias","season":2027}}
        start=date(2027,12,1)
        outcomes="VVVVVDDDDDDD VVVVV".replace(" ","")
        games=[{"id":f"t{i}","source":f"test:{i}","round":i+1,
                "date":str(start+timedelta(days=i*4)),"result":r,"gf":1 if r=="V" else 0,
                "ga":1 if r=="D" else 0,"opponent":"Clube fictício","competition":"Liga fictícia" if i!=6 else None}
               for i,r in enumerate(outcomes)]
        positive=O.trajectory(v,games[:5],H.key)
        self.assertEqual(positive["board"],"Confiança em crescimento")
        self.assertTrue(any("Cinco vitórias" in x["title"] for x in positive["archive"]))
        crisis=O.trajectory(v,games[:12],H.key)
        self.assertEqual(crisis["board"],"Risco narrativo de demissão")
        self.assertEqual(crisis["year"],"2028")
        self.assertEqual(crisis["unknown"],1)
        self.assertTrue(crisis["pressure"]["risk"])
        recovered=O.trajectory(v,games,H.key)
        self.assertIsNone(recovered["pressure"])
        self.assertEqual(recovered["fans"],"Expectativa de continuidade")
        self.assertTrue(any("recuperação" in x["title"] for x in recovered["archive"]))
        self.assertEqual(recovered["archive"][:len(crisis["archive"])],crisis["archive"])
        self.assertEqual(recovered["archive"],O.trajectory(v,games,H.key)["archive"])
        self.assertEqual([a["name"] for a in recovered["institution"]["leaders"]],["Roberto Melo","Abel Braga"])
        self.assertTrue(1<=recovered["target"]<=4)
        self.assertTrue(all(x["historical"] and x["origin"]=="fiction" for x in recovered["archive"]))
        # Established people are distinct from invented interlocutors; old
        # un-attributed decisions do not become individual statements retroactively.
        a=D.actor("Diretoria",club="Internacional")
        self.assertTrue(a["established"])
        self.assertNotEqual(D.recorded_actor(a,{})["id"],a["id"])
        self.assertEqual(D.recorded_actor(a,{"actor_id":a["id"]}),a)
        self.assertFalse(D.actor("Diretoria",club="Clube fictício").get("established",False))
        with patch.object(D,"results",return_value=games):
            v["factual"]={"next_match":{"match_id":games[0]["id"]}}
            cases=D.dialogue_candidates(v,H.key)[1]
            self.assertTrue(any(c["anchor"][:4]=="2028" for c in cases.values()))
        unknown=[{**g,"competition":None} for g in games]
        self.assertIsNone(O.trajectory(v,unknown,H.key)["target"])
        mixed=[*games[:-1],{**games[-1],"competition":"Copa fictícia"}]
        cup=O.trajectory(v,mixed,H.key)
        self.assertEqual(cup["competition"],"Copa fictícia")
        self.assertIsNone(cup["target"]) # league sample never fills a new cup
        self.assertEqual(next(x["games"] for x in cup["samples"] if x["competition"]=="Copa fictícia"),1)
        sample,_=base_view()
        match={"match_id":"synthetic:next","date":"2027-07-01","round":1,"venue":"home","home":"Internacional","away":"Clube fictício","result":{"final_score":{"home":1,"away":0}},"report_sha256":"a"*64}
        sample["flow"]["continuous"]["matches"]=[match]
        sample["calendar"]={"fixtures":[{"date":match["date"],"competition":"Copa fictícia","match":{"id":match["match_id"],"date":match["date"]}}]}
        self.assertEqual(D.results(sample)[-1]["competition"],"Copa fictícia")
        sample["calendar"]["fixtures"][0]["date"]="2027-07-02"
        self.assertIsNone(D.results(sample)[-1]["competition"])

if __name__=="__main__":unittest.main()
