"""Teste HTTP do diário em laboratório descartável. R16: fatos transcritos dos
prints reais apenas para exercitar a interface; não representa relatório OCR."""
import hashlib,json,shutil,sys,tempfile,threading,subprocess,urllib.request,urllib.error
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import central,narrative_store
def hashes(p):return {str(x.relative_to(p)):hashlib.sha256(x.read_bytes()).hexdigest() for x in p.rglob("*") if x.is_file() and narrative_store.FOLDER not in x.parts}
def main():
    with tempfile.TemporaryDirectory() as t:
     lab=Path(t)/"MLU_LAB_ETAPA_3_2_OCR";base=lab/"central";shutil.copytree(ROOT,base,ignore=shutil.ignore_patterns("__pycache__"))
     sb=lab/"sandbox_studio_v2"/"r15";sb.mkdir(parents=True)
     for a,b in ((base/"data/reference_state.json",lab/"career_state.json"),(base/"data/reference_state.json",sb/"career_state.json"),(base/"data/r15_draft.json",sb/"r15_studio_v2_draft.json")):shutil.copyfile(a,b)
     before=hashes(lab)
     orig=central.project_reference
     def test_projection(base):
        d=orig(base);n=d["factual"]["next_match"]
        # Same real result seen on the user's screenshots, never distributed as production evidence.
        p={"kind":"partial_review","report_sha256":hashlib.sha256(b"TESTE DE CONTRATO R16 - NAO E OCR").hexdigest(),"identity_ok":True,"canonical_validated":False,"state_committed":False,"state_writes":0,"ollama_calls":0,
           "context":{**{k:n[k] for k in ("round","date","venue")},"home":"BOTAFOGO","away":"INTERNACIONAL","kickoff":"21:00"},
           "score":{"home":2,"away":2},"mvp":{"side":"away","name":"Alerrandro","rating":7.7},"review_fields":[],"recovered_fields":[],"standings":[{"side":"home","team":"BOTAFOGO","position":1,"points":37,"played":15,"gd":15},{"side":"away","team":"INTERNACIONAL","position":3,"points":28,"played":15,"gd":None}]}
        d["flow"]["ocr"].update(status="partial_review",partial=p);return d
     central.project_reference=test_projection
     srv=central.create_server(base,0);port=srv.server_address[1]
     # Handler verifies the exact bound origin; create_server originally passed 0.
     srv.server_close();srv=central.create_server(base,port)
     thread=threading.Thread(target=srv.serve_forever,daemon=True);thread.start()
     url=f"http://127.0.0.1:{port}"
     try:
        subprocess.run(["node",str(ROOT/"tests/test_file_memory.cjs"),url],check=True)
        for path,origin,body in [("/api/career",url,{}),("/api/narrative-memory","https://example.invalid",{"expected":None,"raw":None}),("/api/narrative-memory",url,{"expected":None,"raw":"{}"})]:
            req=urllib.request.Request(url+path,data=json.dumps(body).encode(),headers={"Origin":origin,"Content-Type":"application/json","X-MLU-Memory":"1"})
            try:urllib.request.urlopen(req);raise AssertionError("Escrita indevida aceita")
            except urllib.error.HTTPError as e:assert e.code in (400,405)
        assert hashes(lab)==before
        assert [p.name for p in (lab/narrative_store.FOLDER).iterdir()]==[narrative_store.FILE]
        print("OK API recusa origem externa, diário inválido e gravação oficial; hashes idênticos fora do diário.")
     finally:central.project_reference=orig;srv.shutdown();srv.server_close();thread.join()

if __name__=="__main__":main()
