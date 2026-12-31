"""Season checkpoint replay using artificial results, never a career file."""
from datetime import date,timedelta
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import season_objectives as O

def key(*parts):
    return ":".join(parts)
def fixture(outcomes,start=date(2030,1,1),competition="Liga fictícia"):
    return [{"id":f"g{i}","source":f"synthetic:{i}","date":str(start+timedelta(days=4*i)),
             "result":r,"competition":competition} for i,r in enumerate(outcomes)]
V={"career":{"club":"Internacional","manager":"Treinador fictício"}}

class Checkpoints(unittest.TestCase):
    def test_locked_expectation_and_positive_negative_campaigns(self):
        positive=fixture("V"*13)
        negative=[*positive[:3],*[{**g,"result":"D"} for g in positive[3:8]]]
        first=O.expectation_cycles(positive[:4],key)["current"]
        self.assertEqual(first["basis"],3)
        self.assertEqual(first["played"],1)
        self.assertEqual(first["board_target"],4)
        p=O.expectation_cycles(positive,key)
        completed=p["history"][0]
        n=O.expectation_cycles(negative,key)["history"][0]
        for c in (completed,n):
            self.assertEqual(c["id"],first["id"])
            self.assertEqual(c["board_target"],first["board_target"])
            self.assertEqual(c["fan_target"],first["fan_target"])
            self.assertEqual(c["sourceRefs"],first["sourceRefs"])
            self.assertEqual(c["played"],5)
        self.assertEqual(completed["board_outcome"],1)
        self.assertEqual(n["board_outcome"],-4)
        self.assertEqual(O.expectation_cycles(positive[:8],key)["history"][0],completed)
        self.assertEqual(len(p["history"]),2)

    def test_interleaved_and_unknown_competitions(self):
        games=fixture("VVVVVVVVVV")
        games[4]["competition"]="Copa fictícia"
        games[6]["competition"]=None
        games[8]["competition"]="Copa fictícia"
        result=O.expectation_cycles(games,key)
        league=result["current"]
        self.assertEqual(league["played"],4)
        self.assertEqual(league["wins"],4)
        self.assertEqual(league["resultRefs"],["synthetic:3","synthetic:5","synthetic:7","synthetic:9"])
        self.assertEqual(result["history"],[])
        self.assertEqual(len(result["open"]),1)
        self.assertIsNone(O.expectation_cycles([*games,{"id":"unknown","source":"unknown","date":"2030-03-05","result":"E","competition":None}],key)["current"])

    def test_year_change_keeps_partial_not_failure(self):
        games=fixture("VVVVDVDDDD",date(2030,12,10))
        result=O.expectation_cycles(games,key)
        old=result["history"][0]
        self.assertEqual(old["year"],"2030")
        self.assertEqual(old["status"],"previous_year_partial")
        self.assertIsNone(old["board_outcome"])
        self.assertIsNone(old["end"])
        current=result["current"]
        self.assertEqual(current["year"],"2031")
        self.assertGreater(current["prior_year_basis"],0)
        self.assertNotEqual(old["id"],current["id"])

    def test_long_replay_and_archived_crisis(self):
        games=fixture("VVVVVDDDDDDDVVVVV"+"VEDDVE"*65)
        p=O.trajectory(V,games,key)
        prefix=O.trajectory(V,games[:17],key)
        self.assertEqual(p["archive"][:len(prefix["archive"])],prefix["archive"])
        self.assertEqual(p["expectation_cycles"],O.trajectory(V,games,key)["expectation_cycles"])
        self.assertTrue(any("recuperação" in x["title"] for x in p["archive"]))
        self.assertEqual([x["name"] for x in p["institution"]["leaders"]],["Roberto Melo","Abel Braga"])
        history=p["expectation_cycles"]["history"]
        self.assertGreater(len(history),70)
        self.assertEqual(len({x["id"] for x in history}),len(history))
        self.assertTrue(all(x["origin"]=="fiction" for x in history))

if __name__=="__main__":
    unittest.main()
