"""Conservative, deterministic interpretation of trainer statements (simulation).
Never treat opinions as facts, infer sentiment scores, or execute text as instructions.
"""
import re
import unicodedata

LABELS={"opinion":"Opinião","critique":"Crítica","praise":"Elogio","justification":"Justificativa",
        "promise":"Promessa","commitment":"Compromisso","intention":"Intenção"}
CUES={
    "opinion":r"\b(?:acho|acredito|considero|na minha opiniao|a meu ver|entendo que)\b",
    "critique":r"\b(?:critico|critiquei|discordo|insatisfeito|precisamos melhorar|nao gostei|ficou abaixo|foi insuficiente)\b",
    "praise":r"\b(?:elogio|elogiar|parabens|merece credito|orgulho|foi excelente|excelente trabalho)\b",
    "justification":r"\b(?:porque|pois|devido a|por causa de|em razao de)\b",
    "promise":r"\b(?:prometo|garanto)\b",
    "commitment":r"\b(?:me comprometo|assumo o compromisso|assumo a meta)\b",
    "intention":r"\b(?:pretendo|vamos tentar|vou tentar|quero|vamos trabalhar|buscaremos)\b",
}
# Only an exact, standalone, first-person and independently measurable utterance.
# A broader phrase may be a promise, but does not authorize a new goal.
EXACT_GOAL=re.compile(r"(?:eu )?(?:prometo|me comprometo a|assumo o compromisso de) vencer (?:pelo menos )?uma das proximas duas partidas[.!]?")
def fold(s):
    return "".join(c for c in unicodedata.normalize("NFKD",s.lower()) if not unicodedata.combining(c)).strip()
def interpret(text):
    text=text if isinstance(text,str) else ""
    raw=fold(text);types=set();uncertain=False
    # Quotes, conditionals and questions cannot establish a literal commitment.
    ambiguous=bool(re.search(r'[?"“”«»\']|\b(?:se|talvez|caso|depende|nao sei|em tese|ironia)\b',raw))
    for clause in re.split(r"[.!?;\n]+|\bmas\b",raw):
        for kind,pattern in CUES.items():
            for hit in re.finditer(pattern,clause):
                prefix=clause[:hit.start()]
                negative=bool(re.search(r"\b(?:nao|nunca|jamais|sem|nem)\b(?:\s+\w+){0,4}\s*$",prefix))
                reported=bool(re.search(r"\b(?:disse|falou|afirmou|perguntou|ouvi|pediram|querem)\b",prefix))
                if negative or reported or (ambiguous and kind in ("promise","commitment")):
                    uncertain=True;continue
                types.add(kind)
    goal="win_one_next_two" if not ambiguous and EXACT_GOAL.fullmatch(raw) else None
    return {"types":[k for k in LABELS if k in types],"labels":[LABELS[k] for k in LABELS if k in types],
            "uncertain":uncertain or ambiguous,"goal":goal}
def summary(text):
    a=interpret(text)
    return ", ".join(a["labels"]) if a["labels"] else "posição registrada, sem intenção inequívoca"
def followup(text):
    a=interpret(text)
    for k,q in (
        ("commitment","Que critério permitirá acompanhar o compromisso assumido?"),
        ("promise","Como pretende traduzir essa promessa em ações acompanháveis?"),
        ("critique","O que mudou desde a sua avaliação crítica e o que ainda exige atenção?"),
        ("praise","O que merece continuidade depois do reconhecimento anterior?"),
        ("justification","O contexto que você apresentou anteriormente ainda se aplica?"),
        ("opinion","O resultado mais recente mudou a sua avaliação?"),
        ("intention","Como avalia a continuidade da intenção declarada?")):
        if k in a["types"] and not (a["uncertain"] and k in ("promise","commitment")):return q
    return None

def public_collectives(base,view):
    """Reuse validated shared replay (including old prefix diaries); no writes."""
    import narrative_store as N
    import dialogue_layer as D
    import server_replay
    try:
        raw=N.read(base)["raw"]
        if raw is None:return []
        entries=N.strict_json(raw)["entries"]
        server_replay.verify(raw,view,base)
        games={m["id"]:m for m in D.results(view)}
        out=[]
        for r in [entries.get("response15"),entries.get("response16"),*entries.get("responsesNext",[])]:
            if r and r["match"] in games:
                m=games[r["match"]]
                out.append({"id":m["id"],"date":m["date"],"round":m["round"],"interpretation":interpret(r["text"])})
        return sorted(out,key=lambda r:(r["date"],r["round"],r["id"]))
    except (ValueError,OSError,TypeError,KeyError,AttributeError):return []

def editorial_context(base,view,m):
    """Bounded enums only. No private content, quotation or free-text prompt injection."""
    import career_handoff as H
    import dialogue_layer as D
    before=m["date"]
    rows=[{"source":"collective","types":r["interpretation"]["types"],"date":r["date"]} for r in public_collectives(base,view) if r["date"]<before]
    try:
        journal=H.read(base,view)
        _,catalog=D.dialogue_candidates(view,H.key)
        # Reopened cases inherit privacy in the projection; use verified public feed.
        feed=D.project(view,journal["rows"],H.key)["feed"]
        rows.extend({"source":"dialogue","types":interpret(r["text"])["types"],"date":r["date"]}
                    for r in sorted(feed,key=lambda r:r["date"]) if r["date"]<before and r["class"]=="dialogue_response" and not r["private"])
    except (ValueError,OSError,TypeError,KeyError,AttributeError):pass
    return [{k:r[k] for k in ("source","types")} for r in sorted((r for r in rows if r["types"]),key=lambda r:r["date"])[-4:]]
