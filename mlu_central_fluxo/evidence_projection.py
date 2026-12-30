"""Read existing evidence once; do not reinterpret a rating as a lineup/availability."""
from collections import Counter
from market_store import identity

def confident(f):
    if not f or f.get("level")!="candidate" or f.get("conflict") or not isinstance(f.get("confidence"),(float,int)) or f["confidence"]<.90:return False
    v=f.get("value");attempts=f.get("attempts",[])
    # Two agreeing clean observations, or explicit raw exact agreement at high confidence.
    return v is not None and len([a for a in attempts if a.get("normalized")==v and a.get("confidence",0)>=.85 and not a.get("normalization")])>=2 and all(a.get("normalized") in (None,v) for a in attempts)

def project(view):
    club=view["career"]["club"];f=view["factual"];r=f["pending_match"];side="home" if identity(r["home"])==identity(club) else "away"
    out=[];review=[]
    def add(m,name,rating,source,kind,slot,shirt=None):
        out.append({"id":m["match_id"]+":"+str(slot),"match":m["match_id"],"round":m["round"],"date":m["date"],"player":name,"rating":rating,"shirt":shirt,"source":source,"kind":kind})
    for i,(shirt,name,rating) in enumerate(r.get("players",{}).get(side,[])):
        add(r,name,rating,r["players"]["source_ref"],"transcricao_visual",i,shirt)
    p=view["flow"]["ocr"].get("partial");n=f["next_match"]
    later=view["flow"]["continuous"]["matches"]
    pairs=[]
    if p and p.get("identity_ok") and p.get("score"):
        pairs.append((n,p));pairs.extend((m,m["diagnostic"]) for m in later if m.get("diagnostic"))
    for m,p in pairs:
        if not p.get("identity_ok"):continue
        side="home" if identity(m["home"])==identity(club) else "away"
        sections={s["role"]:s for s in p.get("sections",[])}
        section=sections.get("05_notas")
        if not section:continue
        fields={x["key"]:x for x in section["fields"]}
        # Club heading must be unambiguous, not just row position.
        team=fields.get(side+".team")
        if not team or not confident(team) or identity(str(team["value"]))!=identity(club):
            review.append({"match":m["match_id"],"round":m["round"],"reason":"Identidade do clube na tela de notas precisa de revisão."});continue
        names=Counter(identity(str(x["value"])) for k,x in fields.items() if k.startswith(side+".name.") and x.get("value"))
        for i in range(11):
            name=fields.get(f"{side}.name.{i}");rating=fields.get(f"{side}.rating.{i}");shirt=fields.get(f"{side}.shirt.{i}")
            if not name or not rating:continue
            if confident(name) and confident(rating) and isinstance(name["value"],str) and type(rating["value"]) in (int,float) and 0<=rating["value"]<=10 and names[identity(name["value"])]==1:
                add(m,name["value"],rating["value"],"ocr:"+p["report_sha256"]+":05_notas","ocr_candidate",i,shirt["value"] if confident(shirt) else None)
            elif name.get("value") or rating.get("value"):
                review.append({"match":m["match_id"],"round":m["round"],"reason":f"Linha {i+1}: nome/nota sem concordância suficiente."})
    return {"observations":out,"review":review}
