"""Optional authored editorial language, with no authority over sports facts.

Only prospective questions and opinions built from a bounded lexicon are
accepted. No assertion about past events, player name, score, quote or number
can be generated in this channel. The deterministic edition supplies facts.
"""
import re
import unicodedata

FIELDS=("headline","analysis","reaction","interview","board","player","fans")
# Words are intentionally restricted to abstract football concepts, infinitives,
# modifiers and connective language. No past-tense verbs or event predicates.
WORDS=set("""a o as os um uma uns umas de do da dos das em no na nos nas ao à aos às
e ou entre com sem para por pelo pela sobre diante durante antes depois caso se
que qual quais como onde quando quanto quanta quais quê mais menos melhor
próximo próxima próximos próximas seguinte seguintes novo nova novas novos
trabalho preparação organização equilíbrio regularidade continuidade desempenho
defesa ataque coletivo equipe elenco grupo clube jogo jogos partida partidas
resultado resultados temporada competição calendário planejamento critério critérios
decisão decisões posição postura estratégia ideia ideias oportunidade oportunidades
participação espaço função opções alternativas prioridade prioridades confiança
clareza calma paciência cobrança responsabilidade respeito diálogo conversa
escuta avaliação evolução atenção apoio torcida imprensa diretoria comissão
ritmo foco processo consistência adaptação intensidade esforço disciplina
proteção construção criação finalização marcação transição transições
comunicação objetivos metas compromisso compromissos expectativa expectativas
conjunto qualidade tempo margem caminho cuidado união estabilidade
defensiva defensivo ofensiva ofensivo coletiva coletivas coletivos individual
esportiva esportivo realista possível importante necessário sustentável
gradual concreta concreto observável observáveis clara claro equilibrada
equilibrado consistente diferente suficiente atual
avaliar acompanhar observar comparar considerar entender esclarecer explicar
discutir conversar ouvir manter melhorar ajustar organizar equilibrar preparar
trabalhar preservar buscar construir desenvolver fortalecer proteger criar
aproveitar definir estabelecer escolher priorizar revisar rever medir
demonstrar reconhecer respeitar apoiar esperar cobrar refletir aprender
consolidar adaptar reduzir ampliar retomar sustentar concentrar dividir
tratar lidar oferecer dar evitar assumir cumprir confiar pensar saber
pretende pretende-se pode podemos podemos-se devemos vale merece importa
você vocês nós nosso nossa nossos nossas sua seu suas seus minha meu
eu gostaria quero espero prefiro acredito precisamos seria parece vamos
pode-se é ter fazer ser ficar seguir olhar avançar partir transformar
passo passos perspectiva perspectivas debate discussão dúvida dúvidas
torcedor torcedores torcedora técnico treinador jogador jogadores
interno interna interno externas público pública distribuição leitura
""".split())
STARTS={
    "headline":("Como ","Qual ","Quais ","O que "),
    "analysis":("Vale ","É importante ","É preciso ","Cabe ","A prioridade pode ser "),
    "reaction":("Espero ","Gostaria de ","Quero ","Prefiro "),
    "interview":("Como ","Qual ","Quais ","O que "),
    "board":("Como ","Qual ","Quais ","O que "),
    "player":("Como ","Qual ","Quais ","O que "),
    "fans":("Como ","Qual ","Quais ","O que "),
}
EXAMPLES={
 "headline":"Como buscar mais equilíbrio coletivo?",
 "analysis":"Vale discutir a organização defensiva sem deixar de lado a preparação ofensiva.",
 "reaction":"Espero ver mais clareza na organização da equipe.",
 "interview":"Qual critério pretende usar para acompanhar a evolução do trabalho?",
 "board":"Quais critérios podemos estabelecer para acompanhar a próxima avaliação?",
 "player":"Como posso contribuir para o equilíbrio coletivo na preparação?",
 "fans":"O que podemos observar na próxima partida?",
}
# Add only abstract/cognitive words that appear in examples.
WORDS.update("buscar deixar lado ver usar posso contribuir estabelecer observar próxima cabe preciso".split())

def schema():
    return {"type":"object","additionalProperties":False,"required":list(FIELDS),
            "properties":{k:{"type":"string","maxLength":180 if k=="headline" else 240} for k in FIELDS}}

def validate(p):
    if type(p) is not dict or set(p)!=set(FIELDS):raise ValueError("Redação fora do contrato.")
    seen=set()
    for k,v in p.items():
        if not isinstance(v,str) or v!=unicodedata.normalize("NFC",v) or not 16<=len(v)<=(180 if k=="headline" else 240) or v.strip()!=v:
            raise ValueError("Texto editorial inválido.")
        question=k not in ("analysis","reaction")
        if not v.startswith(STARTS[k]) or not v.endswith("?" if question else "."):
            raise ValueError("Redação deve ser pergunta ou opinião prospectiva.")
        # One sentence, no quoted speech, embedded markup, digits, names or
        # past-tense claims. Restrict capitalization to sentence beginning.
        body=v[:-1]
        if not re.fullmatch(r"[A-ZÁÉÍÓÚÃÕÂÊÔÇ][a-záàéíóúãõâêôçü\-]*(?:[ ,]+[a-záàéíóúãõâêôçü\-]+)+",body):
            raise ValueError("Pontuação ou nome editorial inválido.")
        words=re.findall(r"[a-záàéíóúãõâêôçü\-]+",body.lower())
        if len(words)<5 or not set(words)<=WORDS or body.lower() in seen:
            raise ValueError("Vocabulário editorial fora do domínio ou repetido.")
        seen.add(body.lower())
    return dict(p)

def guidance():
    return {"rule":"Escreva frases próprias, naturais, estritamente prospectivas, uma sentença por campo. "
            "Use só o vocabulário indicado, sem nomes, números, fatos, citações ou alegações; fatos entram pelo Python. "
            "Manchete e perguntas terminam em ?, análise e voz fictícia da torcida em ponto. "
            "Converse com o treinador: perguntas distintas para imprensa, diretoria, jogador e torcedor. "
            "Use o contexto público anterior, mas não afirme que uma pessoa disse ou fez algo.",
            "starts":STARTS,"words":sorted(WORDS),"examples":EXAMPLES}
