"""Append-only user-confirmed PES market log, separate from official state and C diary."""
import datetime as dt
import json
import os
import tempfile
import threading
import unicodedata
import uuid
from narrative_store import safe_dir, read_file, strict_json, hash_bytes, require, Conflict

FILE="mercado_v1.json"
LOCK=threading.RLock()
LABELS={"inquiry":"Sondagem","proposal":"Proposta","negotiation":"Negociação","refused":"Recusa",
        "confirmed":"Acordo confirmado","effective":"Movimentação efetiva"}
TRANSITIONS={"inquiry":{"proposal","negotiation","refused","confirmed"},"proposal":{"negotiation","refused","confirmed"},
             "negotiation":{"proposal","refused","confirmed"},"confirmed":{"effective"},"refused":set(),"effective":set()}
FIELDS={"player","club","direction","type","status","date","window","source","importance","need","fee","budget"}

def scope(view):
    return [view["career"]["club"],view["career"]["season"],view["integrity"]["reference_sha256"]]

def clean(s,n,required=False):
    require(isinstance(s,str) and len(s.strip())<=n and (not required or bool(s.strip())),"Texto inválido.")
    return s.strip()

def day(s):
    require(isinstance(s,str),"Data inválida.")
    d=dt.date.fromisoformat(s)
    require(d.isoformat()==s,"Data inválida.")
    return d

def identity(s):
    return unicodedata.normalize("NFKC",s).casefold()

def normalize(row):
    require(type(row) is dict and set(row)==FIELDS,"Campos do mercado inválidos.")
    r=dict(row)
    for k,n in (("player",100),("club",100),("source",240),("need",180)):
        r[k]=clean(r[k],n,k in ("player","club","source"))
    for key,allowed in (("direction",("in","out")),("type",("transfer","loan")),("status",LABELS),
                        ("window",("open","closed","unknown")),("importance",("unknown","regular","key"))):
        require(isinstance(r[key],str) and r[key] in allowed,"Categoria inválida: "+key)
    day(r["date"])
    for k in ("fee","budget"):
        require(r[k] is None or type(r[k]) is int and 0<=r[k]<=10**12,"Valor inválido em reais.")
    require(r["status"]!="effective" or r["window"]=="open","Chegada/saída efetiva exige janela aberta comprovada no PES.")
    return r

def validate(rows):
    require(type(rows) is list and len(rows)<=1000,"Diário de mercado inválido.")
    latest={}; ids=set()
    for entry in rows:
        require(type(entry) is dict and set(entry)==FIELDS|{"id","deal"},"Registro inválido.")
        r=normalize({k:entry[k] for k in FIELDS})
        require(all(isinstance(entry[k],str) and len(entry[k])==32 and all(c in "0123456789abcdef" for c in entry[k]) for k in ("id","deal")),"Identidade inválida.")
        require(entry["id"] not in ids,"Registro repetido."); ids.add(entry["id"])
        old=latest.get(entry["deal"])
        if old:
            require(all(identity(r[k])==identity(old[k]) for k in ("player","club","direction","type")),"Identidade da negociação divergente.")
            require(r["date"]>=old["date"] and r["status"] in TRANSITIONS[old["status"]],"Transição de mercado inválida.")
        latest[entry["deal"]]=entry
    return latest

def read(base,view):
    folder=base.parent/"mlu_sandbox_narrativa"; path=folder/FILE
    safe_dir(base.parent)
    if not folder.exists() and not folder.is_symlink():return {"revision":None,"rows":[]}
    safe_dir(folder)
    if not path.exists() and not path.is_symlink():return {"revision":None,"rows":[]}
    b=read_file(path); obj=strict_json(b.decode("utf-8"))
    require(type(obj) is dict and set(obj)=={"scope","rows"} and obj["scope"]==scope(view),"Diário de mercado de outra carreira.")
    validate(obj["rows"])
    return {"revision":hash_bytes(b),"rows":obj["rows"]}

def append(base,view,expected,deal,row):
    row=normalize(row)
    with LOCK:
        current=read(base,view); rows=current["rows"]; latest=validate(rows)
        if current["revision"]!=expected:raise Conflict("Mercado atualizado em outra aba. Recarregue.")
        if deal is not None:
            require(isinstance(deal,str) and deal in latest,"Negociação não encontrada.")
            old=latest[deal]
            if all(old[k]==row[k] for k in FIELDS):return current
            require(all(identity(row[k])==identity(old[k]) for k in ("player","club","direction","type")),"Use os dados da negociação selecionada.")
            require(row["status"] in TRANSITIONS[old["status"]] and row["date"]>=old["date"],"Etapa ou data incompatível com o último registro.")
        else:
            def same(e):return all(identity(row[k])==identity(e[k]) for k in ("player","club","direction","type"))
            for e in latest.values():
                if same(e):
                    if all(e[k]==row[k] for k in FIELDS):return current
                    require(e["status"] in ("refused","effective") and row["date"]>e["date"],"Já existe negociação: selecione-a para atualizar.")
            deal=uuid.uuid4().hex
        rows=[*rows,{**row,"deal":deal,"id":uuid.uuid4().hex}]
        validate(rows)
        folder=base.parent/"mlu_sandbox_narrativa";folder.mkdir(exist_ok=True);safe_dir(folder)
        path=folder/FILE;b=json.dumps({"scope":scope(view),"rows":rows},ensure_ascii=False,separators=(",",":")).encode()
        require(len(b)<=1_000_000,"Diário acima do limite.")
        fd,tmp=tempfile.mkstemp(prefix=".mercado_",dir=folder)
        try:
            with os.fdopen(fd,"wb") as f:f.write(b);f.flush();os.fsync(f.fileno())
            if read(base,view)["revision"]!=expected:raise Conflict("Mercado alterado antes da gravação.")
            os.replace(tmp,path)
            saved=read(base,view);require(saved["revision"]==hash_bytes(b),"Falha na conferência.")
            return saved
        finally:
            if os.path.exists(tmp):os.unlink(tmp)

def project(journal, asof):
    rows=journal["rows"]; latest=validate(rows)
    feed=[];pending=[]
    for r in rows:
        who=r["player"]; direction="chegada" if r["direction"]=="in" else "saída"
        mode="empréstimo" if r["type"]=="loan" else ("contratação" if r["direction"]=="in" else "venda")
        st=r["status"]
        title=f"{LABELS[st]}: {who} — {mode}"
        body=f"{r['club']} · {direction}. "
        if st=="confirmed":body+="Acordo confirmado; movimentação e disponibilidade ainda não comprovadas."
        elif st=="effective":body+="Movimentação efetiva registrada em janela aberta. " + ("Chegada registrada; condição de jogo não verificada." if direction=="chegada" else "Saída registrada.")
        elif st=="refused":body+="Negociação recusada, sem transferência confirmada."
        else:body+="Nenhum acordo ou movimentação efetiva confirmado."
        if r["need"]:body+=" Necessidade informada: "+r["need"]+"."
        if r["fee"] is not None:body+=f" Valor informado: R$ {r['fee']:,}.".replace(",",".")
        feed.append({"id":"market:"+r["id"],"eventId":r["deal"],"class":"market","date":r["date"],"title":title,"text":body,
                     "marketSource":r["source"],"origin":"user_record","marketLatest":latest[r["deal"]]["id"]==r["id"]})
        relevant=r["importance"]=="key" or bool(r["need"])
        if st in ("confirmed","effective","refused") and relevant:
            feed.append({"id":"market:fans:"+r["id"],"class":"editorial_reaction","date":r["date"],"title":f"Arquibancada acompanha {who}",
                         "text":"Reação editorial simulada: "+("a recusa mantém em aberto a discussão sobre o elenco." if st=="refused" else "a expectativa é acompanhar o encaixe, sem presumir disponibilidade." if r["direction"]=="in" else "a atenção se volta para a continuidade do elenco, sem presumir substituto."),
                         "origin":"fiction","marketDeal":r["deal"]})
    for r in latest.values():
        if r["status"] in ("refused","effective"):continue
        age=max(0,(day(asof)-day(r["date"])).days) if asof else 0
        cost=r["direction"]=="in" and r["fee"] is not None and r["budget"] is not None and r["fee"]>r["budget"]
        relevant=r["importance"]=="key" or bool(r["need"]) or cost
        desc=("Aguardar chegada/saída efetiva comprovada e janela aberta." if r["status"]=="confirmed" else "Aguardar atualização da negociação pelo PES.")
        if r["need"]:desc+=" Necessidade informada: "+r["need"]+"."
        if cost:desc+=" Valor acima do orçamento informado; acompanhar a confirmação financeira."
        pending.append({"deal":r["deal"],"player":r["player"],"status":LABELS[r["status"]],"text":desc,"age":age,"priority":"alta" if relevant else "normal"})
        if relevant and (cost or age>=7):
            feed.append({"id":"market:board:"+r["id"],"class":"storylet","phase":"board_market","date":max(r["date"],asof or r["date"]),
                         "title":f"Diretoria acompanha o caso de {r['player']}","text":"Pauta simulada: "+desc,"origin":"fiction","marketDeal":r["deal"]})
    return {"revision":journal["revision"],"rows":rows,"latest":list(latest.values()),"feed":list(reversed(feed)),"pending":pending}
