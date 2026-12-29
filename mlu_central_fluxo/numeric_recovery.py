"""Complementary numeric evidence only. No scores, lineup, identity, or invented values."""
import re, math

STAT_KEYS=("possession","shots","fouls","corners","free_kicks","passes","crosses","interceptions","tackles","saves")
STAT_KINDS=("percent","pair","pair","int","int","pair","int","int","int","int")
TABLE_KEYS=("points","played","w","d","l","gf","ga","gd")
def parse(kind,raw,field=None):
    if not isinstance(raw,str):return None
    if re.search(r"[0-9]\s+[0-9]",raw):return None
    s=re.sub(r'\s+','',raw).replace("−","-")
    if kind=="pair":
        m=re.fullmatch(r"([0-9]{1,3})\(([0-9]{1,3})\)",s)
        if m and (field == "fouls" or int(m[2]) <= int(m[1])):return [int(m[1]),int(m[2])]
    elif kind in ("int","percent","signed"):
        m=re.fullmatch(r"([0-9]{1,3})%?",s) if kind=="percent" else re.fullmatch(r"([+-]?[0-9]{1,3})" if kind=="signed" else r"([0-9]{1,3})",s)
        if m:
            v=int(m[1]);return v if kind!="percent" or v<=100 else None
    return None

def eligible(role,key,kind):
    side,sep,field=key.partition(".")
    if side not in ("home","away") or not sep:return False
    if role=="04_estatisticas":return field in STAT_KEYS and kind==STAT_KINDS[STAT_KEYS.index(field)]
    if role=="06_classificacao":return field in TABLE_KEYS and kind==("signed" if field=="gd" else "int")
    return False

def consistent_existing(f,v):
    if f.get("conflict"):return False
    # Never resolve a contradiction by selecting the new OCR.
    old=[f.get("normalized"),*f.get("options",[])]
    return all(x is None or x==v for x in old)

def independent_audit(audit,hashes,home,away):
    """Exact historical screenshots -> candidates; independent Tesseract audit
    already captured in the lab, not an estimate from team/score."""
    if not isinstance(audit,dict) or audit.get("files")!=hashes:return {}
    reg=audit.get("regions",{});out={}
    for side in ("home","away"):
        r=reg.get("04_estatisticas",{}).get(side+"_stats",{})
        if r.get("exit_code")!=0:continue
        lines=[l for l in r.get("raw","").splitlines() if l.strip()]
        if len(lines)!=10:continue
        nums=[parse(kind,line,field) for field,kind,line in zip(STAT_KEYS,STAT_KINDS,lines)]
        if any(v is None for v in nums):continue
        for field,kind,line,v in zip(STAT_KEYS,STAT_KINDS,lines,nums):
            out["04_estatisticas:"+side+"."+field]={"value":v,"raw":line,"box":r["box"],"source":"Tesseract independente (coluna integral)"}
    if len(out)==20 and out["04_estatisticas:home.possession"]["value"]+out["04_estatisticas:away.possession"]["value"]!=100:out={}
    # table rows located by exact club text, not rank or guessed row index;
    # last 8 numbers must be present, valid and internally consistent.
    for side,club in (("home",home),("away",away)):
        if not isinstance(club,str) or not re.fullmatch(r"[A-Za-zÀ-ÿ ]+",club):continue
        rows=[]
        for r in reg.get("06_classificacao",{}).values():
            raw=r.get("raw","")
            if r.get("exit_code")!=0 or len(raw.splitlines())!=1:continue
            club_end=re.search(r"(?<![\w-])"+re.escape(club)+r"(?![\w-])",raw,re.I)
            if not club_end:continue
            tail=raw[club_end.end():]
            if re.search(r"[A-Za-zÀ-ÿ]{2,}",tail):continue
            raw=tail.replace("−","-")
            m=re.search(r"(?<!\d)(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+([+-]?\d+)\s*$",raw)
            if not m:continue
            vals=list(map(int,m.groups()));pts,j,w,d,l,gf,ga,gd=vals
            if any(x<0 or x>999 for x in vals[:-1]) or j!=w+d+l or pts!=3*w+d or gd!=gf-ga:continue
            rows.append((r,vals))
        if len(rows)==1:
            r,vals=rows[0]
            for k,v in zip(TABLE_KEYS,vals):out["06_classificacao:"+side+"."+k]={"value":v,"raw":r["raw"],"box":r["box"],"source":"Tesseract independente (linha identificada)"}
    return out

def from_recrops(r,kind,field=None):
    if not isinstance(r,list) or len(r)!=2:return None
    if {x.get("variant") for x in r if isinstance(x,dict)}!={"wide_gray","wide_binary"}:return None
    vals=[]
    for a in r:
        c=a.get("confidence");v=parse(kind,a.get("raw"),field)
        box=a.get("box")
        if type(c) not in (float,int) or not math.isfinite(c) or not .88<=c<=1 or v is None or not isinstance(box,list) or len(box)!=4 or any(type(x) is not int for x in box) or not (0<=box[0]<box[2]<=1920 and 0<=box[1]<box[3]<=1080):return None
        vals.append(v)
    if r[0]["box"] != r[1]["box"] or vals[0] != vals[1]:return None
    return {"value":vals[0],"raw":[a["raw"] for a in r],"box":r[0]["box"],"source":"RapidOCR · dois recortes concordantes","attempts":r}
