"""Optional bounded recrops inside the same isolated frozen OCR runtime."""
from ocr_extract import rec_only
from numeric_recovery import eligible,parse
import time

def enrich(runtime,paths,report):
    engine,cv,np=runtime;budget=64
    for i,role in ((3,"04_estatisticas"),(5,"06_classificacao")):
        sc=report["screens"].get(role)
        if not sc or i not in paths:continue
        img=cv.imdecode(np.frombuffer(paths[i].read_bytes(),dtype=np.uint8),cv.IMREAD_COLOR)
        if img is None:continue
        if img.shape[:2]!=(1080,1920):img=cv.resize(img,(1920,1080))
        start=time.perf_counter()
        for r in sc["rows"]:
            if budget<2:break
            if not eligible(role,r["k"],r["kind"]) or r.get("conflict") or (r["normalized"] is not None and r.get("confidence",0)>=.70):continue
            x,y,u,v=r["box"]
            # widen horizontally; preserve vertical row separation (no neighboring statistic)
            x=max(0,x-12);u=min(1920,u+12);box=[x,y,u,v]
            gray=cv.cvtColor(img[y:v,x:u],cv.COLOR_BGR2GRAY)
            _,binary=cv.threshold(gray,0,255,cv.THRESH_BINARY+cv.THRESH_OTSU)
            results=[]
            for variant,im in (("wide_gray",gray),("wide_binary",binary)):
                try:
                    if float(np.mean(im))>150:im=255-im
                    im=cv.resize(im,None,fx=3,fy=3,interpolation=cv.INTER_CUBIC)
                    im=cv.copyMakeBorder(im,12,12,12,12,cv.BORDER_CONSTANT,value=0)
                    budget-=1;sc["ocr_calls"]+=1
                    raw,c=rec_only(engine,cv.cvtColor(im,cv.COLOR_GRAY2BGR))
                    results.append({"variant":variant,"raw":raw,"confidence":float(c),"box":box})
                except Exception:break
            if len(results)==2:r["numeric_recrops"]=results
        sc["seconds"]=round(sc["seconds"]+time.perf_counter()-start,3)
    report["ocr_calls"]=sum(s["ocr_calls"] for s in report["screens"].values())
