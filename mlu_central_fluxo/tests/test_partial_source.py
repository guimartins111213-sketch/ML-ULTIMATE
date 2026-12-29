"""Testes do parser sobre strings da saída real do MLU_REMOTE, 26/12/2026.
Não fabrica o JSON do R16, não roda OCR simulado e não gera partida.
"""
from pathlib import Path
import hashlib, json, sys, unittest, tempfile, shutil, os
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import central, partial_view as pv

class PartialSource(unittest.TestCase):
    def test_recuperacao_real(self):
        footer="FORA DE CASA ·26/06/2027 - FALTAM 3 DIAS"
        kickoff="SABAD0.21:00"
        actual=[
            ("date","2027.FALTA",footer,.827145541459322,"2027-06-26"),
            ("venue","SA·26/0",footer,.827145541459322,"away"),
            ("kickoff",". 21:00",kickoff,.880132794380188,"21:00"),
        ]
        for field,raw,wide,confidence,value in actual:
            with self.subTest(field=field):
                row={"k":field,"raw":raw,"normalized":None,"wide_crop_candidate":{"raw":wide,"confidence":confidence,"normalized":value}}
                before=json.dumps(row,ensure_ascii=False)
                self.assertEqual(pv.recovered_value(row),value)
                self.assertEqual(before,json.dumps(row,ensure_ascii=False))
                # Negatives only: conflict, confidence insufficient or altered candidate
                self.assertIsNone(pv.recovered_value({**row,"conflict":True}))
                self.assertIsNone(pv.recovered_value({**row,"wide_crop_candidate":{**row["wide_crop_candidate"],"confidence":.1}}))
                self.assertIsNone(pv.recovered_value({**row,"wide_crop_candidate":{**row["wide_crop_candidate"],"normalized":None}}))
    def test_mixed_values_not_resolved(self):
        self.assertIsNone(pv.from_raw_context("date","26/06/2027 27/06/2027"))
        self.assertIsNone(pv.from_raw_context("venue","EM CASA / FORA DE CASA"))
        self.assertIsNone(pv.from_raw_context("kickoff","21:00 20:00"))
    def test_partial_gate_rejects_missing_report(self):
        with self.assertRaises(ValueError):
            pv.project({}, {}, central.REMOTE_PINS,"")
    def test_real_captures_without_report(self):
        folder=os.environ.get("MLU_REAL_R16_PRINTS")
        if not folder:self.skipTest("defina MLU_REAL_R16_PRINTS para o lote real; não são criadas imagens substitutas")
        src=Path(folder)
        expected={"01_central.webp","04_estatisticas.webp","05_notas.webp","06_classificacao.webp"}
        self.assertTrue(all((src/n).is_file() for n in expected))
        with tempfile.TemporaryDirectory(prefix="mlu_r16_partial_") as tmp:
            root=Path(tmp);base=root/"mlu_central_b2_r16";dest=root/"mlu_remote"/"prints_r16"
            dest.mkdir(parents=True);base.mkdir()
            for n in expected:shutil.copyfile(src/n,dest/n)
            hashes={n:hashlib.sha256((dest/n).read_bytes()).hexdigest() for n in expected}
            result=central.ocr_status(base,{"mode":"lab_verified"},set())
            self.assertEqual(result["status"],"incomplete")
            self.assertEqual(len(result["files"]),4)
            self.assertFalse(result["can_generate_result"])
            self.assertNotIn("partial",result)
            self.assertEqual(hashes,{x["name"]:x["sha256"] for x in result["files"]})
            self.assertEqual(hashes,{n:hashlib.sha256((dest/n).read_bytes()).hexdigest() for n in expected})
    def test_actual_json_if_installed(self):
        # On the user's machine use the real report already installed, never a fixture.
        if ROOT.parent.name.casefold()!=central.LAB:self.skipTest("relatório real só está no PC")
        p=central.project_reference(ROOT)
        o=p["flow"]["ocr"]
        self.assertEqual(o["status"],"partial_review",o["message"])
        d=o["partial"]
        self.assertEqual(d["capture_count"],4)
        self.assertEqual(len(d["issues"]),3)
        self.assertEqual({x["key"]:x["value"] for x in d["recovered_fields"] if x["key"] in pv.CONTEXT},{"date":"2027-06-26","venue":"away","kickoff":"21:00"})
        self.assertFalse(d["canonical_validated"]);self.assertFalse(d["state_committed"])
        self.assertEqual(d["state_writes"],0);self.assertEqual(d["ollama_calls"],0)
        self.assertIsNone(d["missing_fields"]["goals"])
        self.assertEqual(p["integrity"]["applied_matches"],2)
        print("TERCEIRA RESSALVA REAL:",d["issues"][2])
if __name__=="__main__":unittest.main(verbosity=2)
