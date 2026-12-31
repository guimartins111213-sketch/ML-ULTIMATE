"""Isolated diagnostics/launcher tests. No OCR, server or Ollama subprocess."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

APP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP))
sys.path.insert(0, str(APP.parent / "tools"))
import windows_readiness as W
try:
    import iniciar_windows as L
except ModuleNotFoundError:
    L = None  # Installed laboratory has no repository updater.

class ReadinessTests(unittest.TestCase):
    def test_startup_does_not_contact_model(self):
        state = {"python":"3.11", "executable":"ficticio", "node":False, "ocr_missing":["cv2"]}
        with patch.object(W,"discover",return_value=state), patch.object(W,"model_status") as model, patch.object(W,"ocr_import_check") as ocr, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(len(W.report()),2)
            model.assert_not_called()
            ocr.assert_not_called()

    def test_metadata_only(self):
        with patch.object(W,"HTTPConnection") as factory:
            conn=factory.return_value
            response=conn.getresponse.return_value
            response.status=200
            response.read.return_value=json.dumps({"models":[{"name":"qwen3:8b"}]}).encode()
            self.assertEqual(W.model_status(),"present")
            factory.assert_called_once_with("127.0.0.1",11434,timeout=3)
            conn.request.assert_called_once_with("GET","/api/tags")
            conn.close.assert_called_once()
            response.read.return_value=b'{"models":[]}'
            self.assertEqual(W.model_status(),"missing")
            response.status=302
            self.assertEqual(W.model_status(),"unavailable")
            conn.request.side_effect=OSError("offline")
            self.assertEqual(W.model_status(),"unavailable")

    def test_native_import_failure_and_optional_model(self):
        state={"python":"3.11","executable":"ficticio","node":True,"ocr_missing":[]}
        with patch.object(W,"discover",return_value=state), patch.object(W,"ocr_import_check",return_value=False), patch.object(W,"model_status",return_value="missing"), contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(len(W.report(detailed=True)),1)
            self.assertIn("QWEN OPCIONAL",out.getvalue())

    @unittest.skipIf(L is None, "Teste do lançador disponível no clone Git.")
    def test_launcher_update_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"mlu_central_fluxo").mkdir()
            (root/"mlu_central_fluxo"/"central.py").touch()
            (root/"career_state.json").write_text("ficticio")
            with patch.object(L.subprocess,"run",return_value=Mock(returncode=3)) as run, contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(L.iniciar(root),3)
                self.assertEqual(run.call_count,1)
            with patch.object(L.subprocess,"run",side_effect=[Mock(returncode=0),Mock(returncode=0)]) as run:
                self.assertEqual(L.iniciar(root),0)
                self.assertEqual(run.call_args_list[1].args[0][-1],"--open")
            with patch.object(L.subprocess,"run",side_effect=OSError("missing")) as run, contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(L.iniciar(root),2)
                self.assertEqual(run.call_count,1)
            self.assertEqual((root/"career_state.json").read_text(),"ficticio")

if __name__=="__main__":
    unittest.main()
