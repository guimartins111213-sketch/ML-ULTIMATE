"""Complementary capture OCR using the pinned RapidOCR adapter's runtime.
Unknown layouts are raw candidates; never write market, squad or calendar entries.
"""
import datetime as dt
import json, os, re, subprocess, sys, tempfile, threading
from pathlib import Path
from capture_inbox import filetype,MAX_IMAGE
from narrative_store import safe_dir,require,hash_bytes,read_file,strict_json
LOCK=threading.RLock()
FOLDER="mlu_capturas_complementares"

def candidates(lines):
    dates=set()
    for line in lines:
        if line["confidence"]<.90:continue
        for token in re.findall(r"(?<!\d)\d{1,2}/\d{1,2}/\d{4}(?!\d)",line["text"]):
            try:dates.add(dt.datetime.strptime(token,"%d/%m/%Y").date().isoformat())
            except ValueError:continue
    # Only a unique explicitly printed full date is prefilled; semantics require review.
    return {"date":next(iter(dates)) if len(dates)==1 else None,"dates":sorted(dates)}

def validate_lines(lines):
    require(type(lines) is list and len(lines)<=500,"Leitura OCR inválida.")
    for r in lines:
        require(type(r) is dict and set(r)=={"text","confidence","box"} and isinstance(r["text"],str) and len(r["text"])<=500 and type(r["confidence"]) in (int,float) and 0<=r["confidence"]<=1 and type(r["box"]) is list and len(r["box"])==4 and all(type(p) is list and len(p)==2 and all(type(v) in (int,float) and abs(v)<10000 for v in p) for p in r["box"]),"Linha OCR inválida.")
    return lines

def run_runtime(base,C,raw):
    vendor=C.read_pinned(base.parent/"mlu_remote/vendor/ocr_extract.py",C.REMOTE_PINS["ocr"])
    with tempfile.TemporaryDirectory(prefix="mlu_aux_") as t:
        work=Path(t);(work/"ocr_extract.py").write_bytes(vendor);(work/"input").write_bytes(raw)
        code="""import json,sys
from pathlib import Path
from ocr_extract import init
engine,cv,np=init()
img=cv.imdecode(np.frombuffer(Path('input').read_bytes(),dtype=np.uint8),cv.IMREAD_COLOR)
if img is None or img.shape[:2] not in ((1080,1920),(1078,1918)):raise ValueError('Use captura original 1920x1080 (ou 1918x1078).')
result,_=engine(img,use_det=True,use_cls=False,use_rec=True)
print(json.dumps([dict(text=str(s),confidence=float(c),box=[[float(x),float(y)] for x,y in q]) for q,s,c in (result or [])],ensure_ascii=True,allow_nan=False))
"""
        env={k:v for k,v in os.environ.items() if k.upper() not in ("PYTHONPATH","PYTHONHOME")}
        env.update(PYTHONUTF8="1",PYTHONDONTWRITEBYTECODE="1")
        try:p=subprocess.run([sys.executable,"-B","-c",code],cwd=work,env=env,capture_output=True,text=True,encoding="utf-8",timeout=90)
        except subprocess.TimeoutExpired as e:raise ValueError("OCR excedeu o prazo; nenhum dado aplicado.") from e
        require(p.returncode==0 and p.stdout.strip(),"RapidOCR não executou nesta captura. Verifique a .venv e a resolução original. Nenhum dado aplicado.")
        return validate_lines(strict_json(p.stdout.strip().splitlines()[-1]))

def inspect(base,C,raw,reader=run_runtime):
    require(12<=len(raw)<=MAX_IMAGE,"Tamanho inválido.");ext=filetype(raw);digest=hash_bytes(raw)
    require(C.local_protections(base)["mode"]=="lab_verified","Apenas laboratório verificado.")
    with LOCK:
        folder=base.parent/FOLDER;safe_dir(base.parent);folder.mkdir(exist_ok=True);safe_dir(folder)
        image=folder/(digest+ext);report=folder/(digest+".json")
        if image.exists() or image.is_symlink():require(hash_bytes(C.safe_read(image,MAX_IMAGE))==digest,"Captura alterada.")
        else:
            with image.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
        if report.exists() or report.is_symlink():
            result=strict_json(read_file(report).decode("utf-8"))
            require(result["sha256"]==digest and result["backend"]=="rapidocr_frozen_runtime_v1","Relatório incompatível.")
            validate_lines(result["lines"]);return {**result,"cached":True}
        lines=validate_lines(reader(base,C,raw))
        result={"sha256":digest,"backend":"rapidocr_frozen_runtime_v1","lines":lines,"candidates":candidates(lines),"status":"unvalidated_layout","cached":False}
        fd,tmp=tempfile.mkstemp(prefix=".ocr_",dir=folder)
        try:
            with os.fdopen(fd,"wb") as f:f.write(json.dumps(result,ensure_ascii=False,allow_nan=False).encode());f.flush();os.fsync(f.fileno())
            os.replace(tmp,report)
        finally:
            if os.path.exists(tmp):os.unlink(tmp)
        return result
