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
TOPICS={
    "defesa":r"\b(?:defesa|defensiv\w*|protecao|marcacao|gols sofridos)\b",
    "ataque":r"\b(?:ataque|ofensiv\w*|finalizac\w*|criacao)\b",
    "elenco":r"\b(?:elenco|grupo|jogador\w*|titular\w*|rodizio)\b",
    "resultado":r"\b(?:vitoria\w*|vencer|derrota\w*|empate\w*|resultado\w*|pontos)\b",
    "mercado":r"\b(?:mercado|contratac\w*|reforc\w*|transferencia\w*)\b",
    "continuidade":r"\b(?:regularidade|continuidade|trabalho|preparacao)\b",
}
# Only explicit mutually exclusive positions; a change of emphasis is not a lie.
POSITION=re.compile(r"\b(vou manter|vou mudar|pretendo manter|pretendo mudar) (?:a |o )?(esquema|formacao|estrategia|sistema)\b")
def interpret(text):
    text=text if isinstance(text,str) else ""
    raw=fold(text);types=set();uncertain=False
    # Quotes, conditionals and questions cannot establish a literal commitment.
    ambiguous=bool(re.search(r'[?"“”«»\']|\b(?:se|talvez|caso|depende|nao sei|em tese|ironia|possivelmente|quem sabe|quando)\b',raw))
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
    topics=[k for k,pattern in TOPICS.items() if re.search(pattern,raw)]
    positions={}
    if not ambiguous and not re.search(r"\b(?:nao|nunca|jamais|sem|nem|disse|falou|afirmou|pediram)\b",raw):
        for action,subject in POSITION.findall(raw):
            value="maintain" if "manter" in action else "change"
            positions[subject]=value if subject not in positions or positions[subject]==value else "mixed"
    return {"topics":topics,"positions":positions,"types":[k for k in LABELS if k in types],"labels":[LABELS[k] for k in LABELS if k in types],
            "uncertain":uncertain or ambiguous,"goal":goal}
def summary(text):
    a=interpret(text)
    return ", ".join(a["labels"]) if a["labels"] else "posição registrada, sem intenção inequívoca"
def compare(current,previous):
    """A possible revision of an explicit position, never a penalty or a fact."""
    if not previous or current["uncertain"] or previous["uncertain"]:return "none"
    for subject,value in current["positions"].items():
        old=previous["positions"].get(subject)
        if old in ("maintain","change") and value in ("maintain","change") and old!=value:return "possible_revision"
    if set(current["topics"]) & set(previous["topics"]):return "continuity"
    return "none"

def followup(text,actor=None,opponent=None,relation="none",variant=0):
    a=interpret(text) if isinstance(text,str) else text
    if not a or a["uncertain"]:return None
    topic=next(iter(a["topics"]),None)
    subjects={"defesa":"a organização defensiva","ataque":"a produção ofensiva","elenco":"o acompanhamento do elenco",
              "resultado":"os resultados","mercado":"o planejamento do elenco","continuidade":"a continuidade do trabalho"}
    subject=subjects.get(topic)
    if relation=="possible_revision":
        return "Você indicou uma mudança de posição desde a conversa anterior. O que motivou essa revisão?"
    if subject:
        role=(actor or {}).get("id","")
        if role.startswith("player:"):return "Na nossa conversa sobre "+subject+", o que pretende acompanhar comigo agora?"
        if role.startswith(("board","inter_board")):return "Que critério observável podemos usar para acompanhar "+subject+"?"
        if role.startswith("fans"):return "Sobre "+subject+", o que podemos observar nos próximos jogos sem exigir garantias?"
        if role=="press_reporter":return "Qual exemplo concreto ajudaria a explicar "+subject+" sem antecipar o próximo resultado?"
        if opponent:return ("Depois do jogo contra "+opponent+", "+("como revê " if variant%2 else "que critério pretende usar para acompanhar ")+subject+"?")
        return "O que pretende acompanhar sobre "+subject+"?"
    for k,q in (
        ("commitment","Que critério permitirá acompanhar o compromisso assumido?"),
        ("promise","Como pretende traduzir essa promessa em ações acompanháveis?"),
        ("critique","O que mudou desde a sua avaliação crítica e o que ainda exige atenção?"),
        ("praise","O que merece continuidade depois do reconhecimento anterior?"),
        ("justification","O contexto que você apresentou anteriormente ainda se aplica?"),
        ("opinion","O resultado mais recente mudou a sua avaliação?"),
        ("intention","Como avalia a continuidade da intenção declarada?")):
        if k in a["types"]:return q
    return None

def reaction(text,actor,choice,previous=None):
    a=interpret(text);rel=compare(a,previous)
    if rel=="possible_revision":return "A mudança de posição fica registrada para esclarecimento futuro, sem julgamento de incoerência."
    if a["uncertain"]:return "A posição foi ouvida, mas seu alcance permanece em aberto; não se presume um compromisso."
    role=actor["id"]
    if choice=="listen":return "Nesta conversa simulada, a escuta encerra a pauta sem antecipar decisões."
    if choice=="reflect":return "O contexto apresentado fica como referência para a próxima avaliação, sem nova meta."
    if role.startswith(("board","inter_board")):
        if "critique" in a["types"]:return "A direção leva a avaliação crítica para a próxima revisão de critérios, sem presumir falha individual."
        if "promise" in a["types"] or "commitment" in a["types"]:return "A direção pede critérios claros para acompanhar a declaração, sem converter a fala em meta automática."
        return "A direção registra a posição e mantém a avaliação pelos critérios observáveis."
    if role.startswith("fans"):
        if "praise" in a["types"]:return "A voz fictícia da arquibancada destaca o reconhecimento do treinador; a continuidade será observada nos resultados."
        if "critique" in a["types"]:return "A voz fictícia da arquibancada retoma a avaliação crítica e espera clareza sobre o próximo passo."
        if role=="fans_debate":return "No debate simulado, a posição é recebida como intenção, sem garantia de resultado."
        return "A voz da arquibancada acompanha a posição declarada, sem presumir consenso entre torcedores."
    if role=="press_reporter":return "A declaração fica registrada; a próxima pergunta pode pedir um exemplo verificável."
    if role.startswith("press"):
        if "justification" in a["types"]:return "A justificativa registrada vira referência para comparar o contexto com os próximos resultados, sem validá-la como fato."
        if "praise" in a["types"]:return "O reconhecimento anterior fica como referência editorial, sem atribuir mérito esportivo além das evidências."
        return "A posição vira referência editorial para comparar com os próximos resultados."
    return "A posição fica como referência para a próxima conversa, sem nova meta."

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
        out.sort(key=lambda r:(r["date"],r["round"],r["id"]))
        for i,r in enumerate(out):
            prior=next((x for x in reversed(out[max(0,i-8):i]) if x["date"]<r["date"] and
                        (set(x["interpretation"]["positions"]) & set(r["interpretation"]["positions"]) or
                         set(x["interpretation"]["topics"]) & set(r["interpretation"]["topics"]))),None)
            r["interpretation"]["relation"]=compare(r["interpretation"],prior["interpretation"] if prior else None)
        return out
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

def editorial_brief(base,view,m):
    """Only bounded categories from verified PUBLIC memory and earlier results."""
    import dialogue_layer as D
    try:
        prior=[g for g in D.results(view) if g["date"]<m["date"]][-5:]
        public=[r["interpretation"] for r in public_collectives(base,view) if r["date"]<m["date"]]
        last=public[-1] if public else {}
        # Only public, already evaluated commitment outcomes strictly before
        # this match: no private dialogue, no raw free answers.
        import career_handoff as H
        goals=[]
        try:
            journal=H.read(base,view)
            feed=D.project(view,journal["rows"],H.key)["feed"]
            goals=[("fulfilled" if r["phase"]=="followup" else "unfulfilled")
                   for r in sorted(feed,key=lambda x:x["date"]) if not r.get("private") and
                   r.get("id","").endswith(":evaluation") and r["date"]<m["date"]][-3:]
        except (ValueError,OSError,TypeError,KeyError,AttributeError):pass
        return {"public_commitment_outcomes":goals,"form":{k:sum(g["result"]==k for g in prior) for k in ("V","E","D")},
                "topics":last.get("topics",[]),"relation":last.get("relation","none"),
                "uncertain":last.get("uncertain",False)}
    except (ValueError,OSError,TypeError,KeyError,AttributeError):return {}
