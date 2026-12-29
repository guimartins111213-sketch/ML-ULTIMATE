"""Regressão da Central B.2, sem gerar resultados de partida.
Python 3.11+; --browser opcional exige Playwright e Chromium já disponíveis.
Usa a cópia real da revisão 4 e as seis capturas reais da R15.
"""
from __future__ import annotations
import argparse
import hashlib
import http.client
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import threading
import unittest

ROOT=Path(__file__).absolute().parents[1]
sys.path.insert(0,str(ROOT))
import central

def hash_tree(path):
    return {p.relative_to(path).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
            for p in path.rglob("*") if p.is_file() and "__pycache__" not in p.parts}

class Core(unittest.TestCase):
    def setUp(self):
        self.v=central.project_reference(ROOT)
    def test_revision_and_indicators(self):
        self.assertEqual(self.v["integrity"]["revision"],4)
        self.assertEqual(self.v["integrity"]["applied_matches"],2)
        self.assertEqual({i["id"]:i["value"] for i in self.v["factual"]["indicators"]},
           {"board":-.07,"squad":-.03,"dressing_room":-.03,"fans":-.08,"press":-.09})
    def test_r15_not_applied(self):
        f=self.v["factual"];r=f["pending_match"]
        self.assertEqual(r["result"]["final_score"],{"home":3,"away":3})
        self.assertEqual(r["status"],"review")
        self.assertIsNone(r["goals"])
        self.assertEqual(r["mvp"],{"name":"Alerrandro","rating":7.8})
        self.assertFalse(r["expectation"]["frozen_pre_match"])
        self.assertNotIn(r["match_id"],[m["match_id"] for m in f["history"]])
        self.assertEqual(r["standings"]["points"],27)
    def test_r16_not_simulated(self):
        n=self.v["factual"]["next_match"]
        self.assertEqual((n["home"],n["away"],n["venue"]),("Botafogo","Internacional","away"))
        self.assertIsNone(n["result"]);self.assertIsNone(n["expected_points"])
        self.assertFalse(n["frozen_pre_match"])
    def test_history_existing(self):
        h=self.v["factual"]["history"]
        self.assertEqual([m["match_id"] for m in h],central.HISTORY)
        self.assertEqual(h[1]["mode"],"simulated")
        self.assertIsNone(h[1]["stats"])
    def test_evidence_and_notes(self):
        r=self.v["factual"]["pending_match"]
        self.assertEqual(len(r["evidence"]),6)
        self.assertEqual(len(r["players"]["home"]),11)
        self.assertEqual(len(r["players"]["away"]),11)
        self.assertTrue(r["players"]["partial"])
        for v in r["standings_detail"]["clubs"]:
            self.assertEqual(v["points"],3*v["w"]+v["d"])
            self.assertEqual(v["played"],v["w"]+v["d"]+v["l"])
            self.assertEqual(v["gd"],v["gf"]-v["ga"])
    def test_editorial_separate(self):
        self.assertFalse(self.v["editorial"]["writes_enabled"])
        self.assertEqual(self.v["editorial"]["active_storylets"],[])
        self.assertEqual({i["class"] for i in self.v["editorial"]["items"]},{"fact","editorial_proposal"})
        self.assertFalse(self.v["integrity"]["ollama_enabled"])
        self.assertFalse(self.v["integrity"]["state_write_enabled"])
    def test_protected_paths(self):
        with tempfile.TemporaryDirectory(prefix="mlu_b2_guard_") as tmp:
            lab=Path(tmp)/"MLU_LAB_ETAPA_3_2_OCR";base=lab/"mlu_central_b2"
            shutil.copytree(ROOT,base,ignore=shutil.ignore_patterns("__pycache__"))
            sb=lab/"sandbox_studio_v2"/"r15";sb.mkdir(parents=True)
            shutil.copyfile(base/"data/reference_state.json",lab/"career_state.json")
            shutil.copyfile(base/"data/reference_state.json",sb/"career_state.json")
            shutil.copyfile(base/"data/r15_draft.json",sb/"r15_studio_v2_draft.json")
            before=hash_tree(lab)
            self.assertEqual(central.project_reference(base)["integrity"]["mode"],"lab_verified")
            self.assertEqual(hash_tree(lab),before)
            # Only disposable copy, not a new result: missing/corrupted source must block.
            (lab/"career_state.json").write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError,"SHA-256 divergente"):central.project_reference(base)
    def test_flow_identity_and_separation(self):
        f=self.v["flow"];r=self.v["factual"]["pending_match"];n=self.v["factual"]["next_match"]
        self.assertEqual(f["review_match_id"],r["match_id"])
        self.assertEqual(f["next_match_id"],n["match_id"])
        self.assertEqual(f["question_id"],self.v["editorial"]["items"][1]["id"])
        self.assertEqual(f["analysis"]["class"],"analysis")
        self.assertIn(r["match_id"],f["response_id"])
        self.assertIn(n["match_id"],f["plan_id"])
        self.assertEqual(len({f["response_id"],f["plan_id"],f["question_id"],f["analysis"]["id"]}),4)
        self.assertFalse(f["ocr"]["can_generate_result"])
        self.assertFalse(f["ocr"]["ocr_started_by_central"])
    def test_ocr_missing_and_rejected_r15(self):
        # Only existing R15 evidence copied to a disposable test folder. No synthetic R16.
        with tempfile.TemporaryDirectory(prefix="mlu_b2_ocr_") as tmp:
            root=Path(tmp);base=root/"mlu_central_b2";folder=root/"mlu_remote"/"prints_r16"
            folder.mkdir(parents=True);base.mkdir()
            forbidden={e["sha256"] for e in self.v["factual"]["pending_match"]["evidence"]}
            mode={"mode":"lab_verified"}
            self.assertEqual(central.ocr_status(base,mode,forbidden)["status"],"awaiting")
            shutil.copyfile(ROOT/"web/evidencias/central.webp",folder/"01_central.webp")
            before=hash_tree(root)
            r=central.ocr_status(base,mode,forbidden)
            self.assertEqual(r["status"],"blocked");self.assertIn("R15",r["message"])
            self.assertFalse(r["can_generate_result"]);self.assertEqual(hash_tree(root),before)
    def test_ocr_diagnostic_contract_without_match(self):
        # Metadata-only unit test of the existing remote protocol; no invented match values,
        # no generated screenshots, no OCR run. The live gate separately rejects R15 hashes.
        prints={stem+".webp":e["sha256"] for stem,e in zip(central.PRINT_STEMS,self.v["factual"]["pending_match"]["evidence"])}
        report={"version":"1.0","command":"ocr","studio":"4.4.1 RC (diagnóstico, não 4.4.2)",
                "revision":4,"applied_matches":2,"integrity_ok":True,"hashes_before":central.REMOTE_PINS,
                "hashes_after":central.REMOTE_PINS,"prints":prints,"status":"OCR_CANDIDATOS_NAO_VALIDADOS","exit_code":0}
        self.assertEqual(central.verify_diagnostic(report,prints)[0],"candidates")
        self.assertEqual(central.verify_diagnostic({**report,"status":"REVISAO_VISUAL_NECESSARIA","exit_code":3},prints)[0],"visual_review")
        for changed in ({"integrity_ok":False},{"revision":5},{"prints":{}},{"exit_code":3},{"studio":"4.4.2"},{"command":"validar"}):
            with self.assertRaises(ValueError):central.verify_diagnostic({**report,**changed},prints)
    def test_manifest(self):
        self.assertGreaterEqual(len(central.manifest_files(ROOT)),15)
        with tempfile.TemporaryDirectory(prefix="mlu_b2_file_") as tmp:
            dest=Path(tmp)/"copy";shutil.copytree(ROOT,dest,ignore=shutil.ignore_patterns("__pycache__"))
            p=dest/"web/app.css";p.write_bytes(p.read_bytes()+b"\n")
            with self.assertRaisesRegex(ValueError,"SHA-256 divergente"):central.manifest_files(dest)

class LocalHTTP(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Dedicated loopback port, never access a running official engine.
        from socket import socket
        with socket() as s:s.bind(("127.0.0.1",0));cls.port=s.getsockname()[1]
        cls.server=central.create_server(ROOT,cls.port)
        cls.t=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.t.start()
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close();cls.t.join()
    def req(self,method,path,headers=None):
        conn=http.client.HTTPConnection("127.0.0.1",self.port,timeout=5)
        conn.request(method,path,headers=headers or {})
        resp=conn.getresponse();body=resp.read();ret=(resp.status,body,dict(resp.getheaders()));conn.close();return ret
    def test_api_and_asset(self):
        code,b,h=self.req("GET","/api/career")
        self.assertEqual(code,200);self.assertFalse(json.loads(b)["integrity"]["state_write_enabled"])
        self.assertIn("default-src 'none'",h["Content-Security-Policy"])
        for url in ["/","/app.css","/app.js","/matchday.js","/matchday.css","/storylets.js","/narrative_memory.js","/fonts/Inter_400Regular.ttf","/evidencias/central.webp"]:self.assertEqual(self.req("GET",url)[0],200)
    def test_block_writes(self):
        before=hash_tree(ROOT)
        for m in ["POST","PUT","PATCH","DELETE","OPTIONS"]:self.assertEqual(self.req(m,"/api/career")[0],405)
        self.assertEqual(before,hash_tree(ROOT))
    def test_no_traversal_or_foreign_origin(self):
        for p in ["/data/reference_state.json","/../data/reference_state.json","/%2e%2e/data/reference_state.json","/central.py","/evidencias/"]:
            self.assertEqual(self.req("GET",p)[0],404)
        self.assertEqual(self.req("GET","/",{"Host":"other.test"})[0],403)
        self.assertEqual(self.req("GET","/api/career",{"Sec-Fetch-Site":"cross-site"})[0],403)
    def test_head(self):
        status,body,_=self.req("HEAD","/api/career");self.assertEqual(status,200);self.assertEqual(body,b"")

def browser_test(screenshot_dir=None):
    from playwright.sync_api import sync_playwright, expect
    LocalHTTP.setUpClass()
    url=f"http://127.0.0.1:{LocalHTTP.port}"
    before=hash_tree(ROOT)
    failures=[];requests=[]
    try:
      with sync_playwright() as pw:
        binary=os.environ.get("MLU_CHROMIUM") or shutil.which("chromium") or shutil.which("google-chrome")
        b=pw.chromium.launch(executable_path=binary,headless=True,args=["--no-sandbox"] if os.name!="nt" else [])
        context=b.new_context(viewport={"width":1440,"height":1040},locale="pt-BR")
        page=context.new_page()
        page.on("pageerror",lambda e:failures.append(str(e)))
        page.on("console",lambda msg:failures.append(msg.text) if msg.type=="error" else None)
        page.on("request",lambda r:requests.append((r.method,r.url)))
        page.goto(url)
        expect(page.get_by_role("heading",name="Central da carreira",exact=True)).to_be_visible()
        expect(page.locator("[data-indicator]")).to_have_count(5)
        expect(page.locator(".score")).to_have_text("3 – 3")
        expect(page.locator(".next-name")).to_have_text("Botafogo")
        page.evaluate("document.fonts.ready")
        if screenshot_dir:page.screenshot(path=str(screenshot_dir/"central_desktop.png"),full_page=True)
        page.get_by_role("link",name="Ver pré-jogo").click()
        expect(page.get_by_role("heading",name="Pré-jogo da Rodada 16",exact=True)).to_be_visible()
        expect(page.locator(".checklist li")).to_have_count(6)
        expect(page.get_by_text("Expectativa pré-jogo: não congelada.")).to_be_visible()
        if screenshot_dir:page.screenshot(path=str(screenshot_dir/"pre_desktop.png"),full_page=True)
        page.get_by_role("link",name="Voltar à Central",exact=True).click()
        page.get_by_role("link",name="Revisar partida").click()
        expect(page.get_by_role("heading",name="Revisão da Rodada 15")).to_be_visible()
        expect(page.locator(".evidence")).to_have_count(6)
        page.locator(".evidence").first.click()
        expect(page.locator("dialog")).to_be_visible()
        expect(page.locator(".modal-image")).to_be_visible()
        for j in range(5):
            page.get_by_role("button",name="Próxima").click()
            expect(page.locator(".modal-nav span")).to_have_text(f"{j+2} de 6")
        expect(page.get_by_role("button",name="Próxima")).to_be_disabled()
        page.keyboard.press("Escape")
        expect(page.locator("dialog")).not_to_be_visible()
        # Inspect all actual evidence resolutions in rendered gallery, not placeholder images.
        for img in page.locator(".evidence img").all():
            img.scroll_into_view_if_needed()
            assert img.evaluate("async e=>{await e.decode();return e.naturalWidth===Number(e.getAttribute('width'))&&e.naturalHeight===Number(e.getAttribute('height'))}")
        page.get_by_role("link",name="Abrir coletiva").click()
        expect(page.get_by_role("heading",name="Pós-jogo e coletiva")).to_be_visible()
        # Test the text-only draft without introducing any invented match result.
        draft="Resposta de teste da interface <b>texto literal</b>."
        page.locator("#answer").fill(draft)
        page.get_by_role("button",name="Pré-visualizar resposta").click()
        expect(page.locator("#draft-preview p")).to_have_text(draft)
        assert page.locator("#draft-preview b").count()==0
        page.get_by_role("button",name="Publicar no feed da sessão").click()
        expect(page.locator(".published p")).to_have_text(draft)
        page.get_by_role("link",name="Abrir imprensa").click()
        expect(page.locator(".feed-list article")).to_have_count(5)
        expect(page.locator(".feed-list [data-event-id^='response:']")).to_have_count(1)
        page.locator(".feed-list [data-event-id^='response:']").get_by_role("link",name="Rever coletiva").click()
        page.get_by_role("button",name="Atualizar no feed").click()
        expect(page.locator(".published")).to_have_count(1)
        if screenshot_dir:page.screenshot(path=str(screenshot_dir/"coletiva_desktop.png"),full_page=True)
        page.get_by_role("link",name="Preparar a R16").click()
        page.get_by_role("button",name="Proteger a defesa").click()
        page.locator("#plan-note").fill("Teste local de formulário.")
        page.get_by_role("button",name="Registrar plano na sessão").click()
        expect(page.locator("[data-event-id^='plan:']")).to_have_count(1)
        page.get_by_role("link",name="Histórico",exact=True).click()
        expect(page.locator(".history-row")).to_have_count(3)
        expect(page.locator(".session-record")).to_have_count(3)
        page.get_by_role("link",name="Carreira",exact=True).click()
        expect(page.locator("[data-indicator=board] .indicator-value")).to_have_text("−0,07")
        page.get_by_role("link",name="Ver coletiva",exact=True).click()
        expect(page.locator("#answer")).to_have_value(draft)
        page.reload()
        expect(page.locator("#answer")).to_have_value("")
        expect(page.locator(".published")).to_have_count(0)
        page.get_by_role("link",name="Imprensa",exact=True).click()
        expect(page.locator(".feed-list article")).to_have_count(4)
        page.get_by_role("button",name="Fatos",exact=True).click()
        expect(page.locator(".feed-list article")).to_have_count(1)
        page.get_by_role("button",name="Pautas",exact=True).click()
        expect(page.locator(".feed-list article")).to_have_count(1)
        page.get_by_role("link",name="Bastidores",exact=True).click()
        expect(page.get_by_role("heading",name="Decisão do treinador",exact=True)).to_be_visible()
        page.locator(".story-choice").first.click()
        expect(page.get_by_text("EM ACOMPANHAMENTO",exact=True)).to_be_visible()
        expect(page.locator("[data-indicator]")).to_have_count(5)
        page.get_by_role("link",name="Histórico",exact=True).click()
        expect(page.locator(".history-row")).to_have_count(3)
        page.get_by_role("button",name="Aplicadas (2)").click()
        expect(page.locator(".history-row")).to_have_count(2)
        page.locator(".history-row").filter(has_text="Rodada 14").click()
        expect(page.get_by_text("Estatísticas não disponíveis nesta partida.",exact=False)).to_be_visible()
        page.get_by_role("link",name="Voltar ao histórico").click()
        page.get_by_role("button",name="Em revisão (1)").click()
        expect(page.locator(".history-row")).to_have_count(1)
        page.locator(".history-row").click()
        expect(page.get_by_role("heading",name="Revisão da Rodada 15")).to_be_visible()
        page.get_by_role("button",name="Ver integridade").click()
        expect(page.locator("dialog")).to_be_visible()
        expect(page.get_by_text("Desabilitadas",exact=True)).to_be_visible()
        page.get_by_role("button",name="Fechar",exact=True).click()
        page.get_by_role("link",name="Carreira",exact=True).click()
        expect(page.get_by_role("heading",name="Central da carreira")).to_be_visible()
        # Layout: mobile and desktop. No horizontal overflow, except scrollable data tables.
        for width,height in [(1920,1080),(1024,768),(390,844)]:
            page.set_viewport_size({"width":width,"height":height})
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth+1"),width
            if width==390 and screenshot_dir:page.screenshot(path=str(screenshot_dir/"central_mobile.png"),full_page=True)
        assert not failures,failures
        assert all(method=="GET" and u.startswith(url+"/") for method,u in requests),requests
        assert page.evaluate("localStorage.length===0 && sessionStorage.length===0")
        context.close();b.close()
      assert before==hash_tree(ROOT)
      print("BROWSER_REAL_OK | navegação, 6 evidências, filtros, rascunho, integridade, responsividade e 0 requests externos")
    finally:LocalHTTP.tearDownClass()
if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--browser",action="store_true");parser.add_argument("--screenshots",type=Path);args=parser.parse_args()
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__]))
    if not result.wasSuccessful():sys.exit(1)
    if args.browser:
        if args.screenshots:args.screenshots.mkdir(parents=True,exist_ok=True)
        browser_test(args.screenshots)
