/* Shared between the local Central and its isolated mobile demonstration. */
(function (root) {
  "use strict";
  function escape(value) {
    return String(value ?? "").replace(/[&<>"']/g, ch =>
      ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[ch]));
  }

  function chronology(events) {
    const seen = new Set();
    return events.filter(event => {
      if (!event || !event.id || seen.has(event.id)) return false;
      seen.add(event.id);
      return true;
    }).sort((a, b) => String(b.date || "").localeCompare(String(a.date || "")));
  }

  function cover(match, label, image, destination) {
    if (!match) return "";
    const date = match.date.split("-").reverse().join("/");
    return '<section class="md-cover"><div class="md-visual" aria-hidden="true">' +
      (image ? '<img src="' + escape(image) + '" alt="">' : '') +
      '</div><div class="md-copy"><p class="md-kicker">' + escape(label) +
      '</p><p class="md-meta">Rodada ' + escape(match.round) + ' · ' + escape(date) +
      '</p><h2>' + escape(match.home) + '<span class="md-score">' + escape(match.homeGoals) +
      ' – ' + escape(match.awayGoals) + '</span>' + escape(match.away) +
      '</h2>' + (destination ? '<a class="md-link" href="' + escape(destination) +
      '">Abrir partida</a>' : '') + '</div></section>';
  }
  // Editorial projection only: never changes the story journal or model selection.
  // A match can only recall evidence strictly before it, plus its own evaluated goal.
  const outcome = m => m.gf > m.ga ? "V" : m.gf < m.ga ? "D" : "E";
  const opponent = m => m.side === "away" ? m.home : m.away;
  const identity = s => String(s).normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]/g, "");
  const result = m => "R" + m.round + ": " + m.home + " " + m.homeGoals + "–" + m.awayGoals + " " + m.away;
  function editorial(match, history, log = [], responses = []) {
    const index = history.findIndex(m => m.id === match.id);
    if (index < 0) return null;
    const past = history.slice(0, index), previous = past.at(-1);
    const last = [...past.slice(-2), match], rival = opponent(match);
    const trend = last.map(outcome).join("");
    const current = outcome(match), club = match.side === "away" ? match.away : match.home;
    const where = match.side === "away" ? "fora" : "em casa";
    const refs = new Set([match.source]);
    const reference = m => { if (m) refs.add(m.source); return result(m); };
    const olderRival = past.slice().reverse().find(m => identity(opponent(m)) === identity(rival));
    const evaluated = log.filter(x => x.matchId === match.id && ["followup", "reopened"].includes(x.phase)).find(x => ["concede_at_most_one", "win", "avoid_defeat", "score_one"].includes(x.rule));
    const decision = evaluated && log.slice(0, log.indexOf(evaluated)).reverse().find(x => x.phase === "decision" && x.eventId === evaluated.eventId && past.some(m => m.id === x.matchId));
    const before = decision && past.find(m => m.id === decision.matchId);
    let title, reaction, fan, question, memory = "";
    if (evaluated && before) {
      const passed = evaluated.phase === "followup";
      (evaluated.sourceRefs||[]).forEach(ref=>refs.add(ref));
      const criterion = evaluated.window ? evaluated.target : {concede_at_most_one:"limite de um gol sofrido",win:"vitória",avoid_defeat:"evitar derrota",score_one:"marcar pelo menos um gol"}[evaluated.rule];
      title = club + " enfrenta " + rival + ": " + (passed ? "meta atingida" : "meta em aberto");
      memory = "A decisão narrativa da R" + before.round + " volta à pauta: " + criterion + ". " + (evaluated.window ? "Avaliação de "+evaluated.observed+" resultados: "+evaluated.hits+" de "+evaluated.required+" critérios cumpridos." : passed ? "O placar cumpre o critério." : "O placar não cumpre o critério.") + " Referência: " + reference(before) + ".";
      reaction = passed ? "A meta cumprida dá assunto à arquibancada" : "A cobrança volta à pauta";
      fan = passed ? "Na reação fictícia, a avaliação reforça a confiança na decisão anterior, sem provar que ela causou os resultados." : "Na reação fictícia, a torcida pede uma explicação sobre a meta que ficou em aberto, sem atribuir culpa individual.";
      question = "Na R" + before.round + ", a pauta era " + criterion + (evaluated.window ? " No recorte concluído contra " : ". Contra ") + rival + ", o critério " + (passed ? "foi cumprido; como manter essa direção?" : "não foi cumprido; o que muda na próxima preparação?");
    } else if (olderRival) {
      title = "Reencontro com " + rival + ": " + (current === "V" ? "vitória" : current === "E" ? "empate" : "derrota") + " " + where;
      memory = "A imprensa fictícia recupera o confronto disponível: " + reference(olderRival) + ".";
      reaction = "O reencontro rende comparações";
      fan = "Na arquibancada fictícia, o placar anterior serve de referência, sem presumir que as equipes jogaram da mesma forma.";
      question = "Comparando o placar da R" + olderRival.round + " com este reencontro com " + rival + ", qual é a sua leitura do momento?";
    } else if (last.length === 3 && new Set(trend).size === 1) {
      const streak = [...past,match].reverse();
      const firstDifferent=streak.findIndex(m=>outcome(m)!==current);
      const run=firstDifferent<0?streak.length:firstDifferent;
      last.forEach(reference);
      const label = {V:"vitórias",E:"empates",D:"derrotas"}[current];
      title = club + " diante de " + rival + ": " + (run===3?"três":run) + " " + label + " nos registros disponíveis";
      // The full run is evidenced; only the latest three scores are printed.
      streak.slice(0,run).forEach(reference);
      memory = (run>3?"Sequência de "+run+" resultados disponíveis. Últimos três: ":"Resultados observados: ") + last.map(result).join("; ") + ". Não comprova rodadas intermediárias ausentes.";
      reaction = current === "V" ? "Confiança em alta na conversa fictícia" : current === "E" ? "O debate é transformar pontos em vitórias" : "A sequência registrada aumenta a cobrança fictícia";
      fan = current === "V" ? "A torcida fictícia valoriza os três resultados positivos." : current === "E" ? "A torcida fictícia debate como transformar empates em vitórias." : "A torcida fictícia pede uma resposta coletiva, sem inventar protestos.";
      question = (run===3?"Os três resultados disponíveis são ":"A sequência disponível chegou a "+run+" ")+label+". Após enfrentar "+rival+", qual será a prioridade?";
      if(run>3){
        const phrases={
          V:["O que precisa manter mesmo quando o resultado mudar?","Qual aspecto ainda precisa evoluir apesar da sequência?","Como administrar as expectativas sem prometer mais vitórias?"],
          E:["Que prioridade ajudaria a transformar o próximo empate em vitória?","O que ainda precisa ser avaliado antes de mudar a abordagem?","Como manter o que funciona e buscar um resultado diferente?"],
          D:["Que mudança concreta pretende avaliar na preparação?","Como preservar a confiança do grupo sem prometer resultados?","Qual será o critério para avaliar a reação nos próximos jogos?"]
        };
        question="Após "+run+" "+label+" disponíveis e o jogo contra "+rival+", "+phrases[current][(run-4)%3].replace(/^./,c=>c.toLowerCase());
        reaction=current==="V"?"A sequência chega a "+run+" vitórias":current==="E"?run+" empates prolongam o debate":run+" derrotas mantêm a cobrança em pauta";
        fan="No debate fictício, o recorte de "+run+" "+label+" "+(current==="V"?"alimenta expectativas sem garantir o próximo placar.":current==="E"?"pede reflexão sobre a continuidade.":"mantém a atenção na recuperação, sem presumir crise interna.");
      }
    } else if (previous && outcome(previous) !== current) {
      memory = "A leitura editorial compara com " + reference(previous) + ".";
      title = club + (current === "V" ? " vence " + where : current === "D" ? " perde " + where + " após outro resultado" : " soma um empate " + where) + " diante de " + rival;
      reaction = current === "V" ? "Alívio após a mudança de resultado" : current === "D" ? "Uma reação cautelosa após a mudança de resultado" : "A arquibancada debate o novo ponto";
      fan = current === "V"
        ? "No debate simulado, o resultado positivo depois da R" + previous.round + " abre espaço para esperança, ainda sem garantir uma recuperação."
        : current === "D" ? "O debate simulado muda de tom: a comparação com a R" + previous.round + " levanta dúvidas sobre a regularidade."
        : "A conversa simulada oscila entre o valor do ponto e a expectativa de voltar a vencer.";
      question = "Depois de " + (outcome(previous) === "V" ? "vencer" : outcome(previous) === "D" ? "perder" : "empatar") + " na R" + previous.round + ", o resultado diante de " + rival + " foi diferente. Como buscar regularidade?";
    } else {
      title = club + (current === "V" ? " supera " : current === "E" ? " empata com " : " cai diante de ") + rival + " " + where;
      reaction = current === "V" ? "Vitória alimenta expectativas" : current === "E" ? "O ponto da rodada divide opiniões" : "O placar traz novas cobranças";
      fan = current === "V" ? "Na cena fictícia, a torcida valoriza o resultado e espera continuidade." : current === "E" ? "Na cena fictícia, a torcida debate o valor do ponto e a busca pela vitória." : "Na cena fictícia, a torcida cobra uma resposta no próximo compromisso.";
      question = current === "V" ? "O que pretende preservar após vencer " + rival + " " + where + "?" : current === "E" ? "Que prioridade leva do empate com " + rival + " para o próximo compromisso?" : "Após a derrota diante de " + rival + ", o que precisa ser revisto?";
      // Only use confirmed score; do not infer tactical causes or player actions.
      if (current === "V" && match.ga === 0) {
        reaction = "Resultado sem sofrer gols anima o debate";
        fan = "A conversa fictícia valoriza o placar sem gols sofridos, sem concluir que a defesa já está resolvida.";
        question = "A vitória sobre " + rival + " veio sem gols sofridos. Que aspecto pretende preservar?";
      } else if (current === "E" && match.gf === 0) {
        reaction = "Empate sem gols divide o debate";
        fan = "Na arquibancada simulada, há espaço tanto para valorizar o ponto quanto para pedir mais produção ofensiva.";
        question = "Diante do 0–0 com " + rival + ", como equilibrar a busca pelo gol e a proteção defensiva?";
      } else if (current === "D" && match.ga-match.gf >= 2) {
        reaction = "Diferença no placar pede resposta";
        fan = "A reação simulada cobra uma resposta coletiva ao placar, sem presumir falhas individuais ou táticas.";
        question = "O placar diante de " + rival + " terminou com " + (match.ga-match.gf) + " gols de diferença. Qual será sua primeira prioridade?";
      }
    }
    if (last.length === 3 && new Set(trend).size !== 1) {
      last.forEach(reference);
      const points = last.reduce((total,m) => total + (outcome(m)==="V"?3:outcome(m)==="E"?1:0),0);
      memory += " Recorte dos três resultados disponíveis (R" + last[0].round + "–R" + match.round + "): " + points + " de 9 pontos possíveis; não é a classificação.";
    }
    if (previous && responses.includes(previous.id)) {
      memory += " Há uma coletiva fictícia registrada na R" + previous.round + ", disponível no histórico narrativo.";
      refs.add(previous.source);
    }
    return {title, reaction, question, context: memory.trim(), text: result(match) + " (prévia não aplicada). " + memory.trim(), fan: fan, source_refs:[...refs].filter(Boolean)};
  }
  // Shared, read-only presentation. No diary or career mutation.
  function groups(events) {
    const days = new Map();
    for (const row of chronology(events)) {
      const key = row.date || "";
      if (!days.has(key)) days.set(key, []);
      days.get(key).push(row);
    }
    return [...days].map(([date, rows]) => ({date, rows}));
  }
  function kind(row) {
    if (String(row.phase || "").startsWith("board_") || (row.audience || row.story?.audience || "").includes("Diretoria")) return "board";
    if (["followup","reopened","progress"].includes(row.phase) || (row.class === "reaction" && row.target)) return "goal";
    if (["market","transfer"].includes(row.class)) return "market";
    if (["fact","ocr_fact","continuous_fact"].includes(row.class)) return "match";
    if (row.class === "editorial_reaction" || row.class === "reaction") return "fans";
    if (/response|question|press|editorial_proposal/.test(row.class || row.id || "")) return "press";
    if ((row.audience || row.story?.audience || "").includes("Torcida")) return "fans";
    if (row.phase === "expired" || row.phase === "decision" || row.class === "squad" || row.class === "storylet" || row.eventId) return "backstage";
    return "news";
  }
  // Fictional publication identities; factual evidence is never attributed to a simulated outlet.
  function desk(row) {
    const k = kind(row), c = row.class || "";
    if (row.historical) return {name:k==="board"?"Conselho do Clube":"Jornal da Jornada",section:"Memória histórica",source:"Marco narrativo · evidências disponíveis"};
    if (row.private) return {name:"Conversa reservada",section:"Conversa interna",source:"Ficção · privada"};
    if (row.squadSource || row.marketSource) return {name:row.squadSource?"Elenco":"Mercado",section:"Registro do PES",source:"Informado pelo jogador"};
    if (k === "match") return {name:"Jogo em números",section:"Resultado",source:c==="fact"?"Evidência do PES":"Prévia OCR · não aplicada"};
    if (c === "session_plan") return {name:"Caderno do treinador",section:"Preparação",source:"Intenção narrativa"};
    if (c === "analysis") return {name:"Caderno de Jogo",section:"Análise",source:"Interpretação editorial"};
    const desks = {
      news:["Jornal da Jornada","Análise"], press:["Sala de Imprensa",/response/.test(c)?"Entrevista":"Pergunta"],
      fans:["Voz da Arquibancada","Torcida"], board:["Conselho do Clube","Diretoria"],
      goal:["Caderno do Treinador","Compromisso"], backstage:["Por Dentro do Clube","Bastidores"],
      market:["Radar do Mercado","Transferências"]
    };
    const [name,section] = desks[k] || desks.news;
    const phase = {decision:"Decisão registrada",progress:"Em acompanhamento",followup:"Critério atingido",reopened:"Pauta retomada",expired:"Perdeu prioridade",board_opened:"Acompanhamento iniciado",board_resolved:"Acompanhamento encerrado",board_expired:"Perdeu prioridade"}[row.phase];
    return {name,section:phase||section,source:row.editorial_source==="qwen_prose"?"Redação Qwen · ficção":"Ficção · sandbox"};
  }
  // At most one headline per subject per category; rank current context and open commitments.
  function highlights(items, limit = 5) {
    const rows = chronology(items), newest = rows[0]?.date || "";
    const age = row => Math.max(0, (Date.parse(newest)-Date.parse(row.date))/86400000 || 0);
    const state = row => row.story?.status || row.status;
    const active = row => ["open","monitoring"].includes(state(row));
    const priority = row => {
      const base = {news:22,match:12,press:18,board:24,goal:21,backstage:14,fans:15,market:15}[kind(row)];
      return base + (row.class === "qwen_editorial" ? 10 : 0) +
        (/response/.test(row.class || "") ? 9 : 0) + (active(row) ? 12 : 0) -
        Math.min(45, age(row) * 2) - (state(row) === "expired" ? 20 : 0);
    };
    const ranked = rows.filter(r => r.marketLatest !== false && (age(r) <= 21 || active(r))).sort((a,b) => priority(b)-priority(a));
    const titles = new Set(), subjects = new Set(), categories = new Set(), chosen = [];
    const subject = r => {
      const k=kind(r);
      // A factual match card and its accompanying analysis share the same subject.
      if (["match","news"].includes(k)) return "match:"+(r.match_id || r.batch || r.date);
      if (r.eventId || r.story?.id) return "event:"+(r.eventId || r.story.id);
      if (r.squadPlayer) return k+":"+r.squadPlayer;
      if (r.marketDeal) return k+":"+r.marketDeal;
      return k+":"+(r.matchId || r.match_id || r.batch || r.date);
    };
    // First give distinct voices space, then fill any spare slots.
    for (const distinct of [true,false]) for (const row of ranked) {
      if (chosen.length >= limit) return chosen;
      const title=identity(row.title || ""), key=subject(row), k=kind(row);
      if (!title || titles.has(title) || subjects.has(key) || (distinct && categories.has(k))) continue;
      chosen.push(row);titles.add(title);subjects.add(key);categories.add(k);
    }
    return chosen;
  }
  // Role availability is authoritative; no invented image for a simulated scene.
  function evidenceRole(row, files, excluded = []) {
    if (!["match","news"].includes(kind(row))) return null;
    const available=new Set((files || []).map(x => x.role));
    // Disclaimers about standings are not a reason to show a standings screen.
    const content=String(row.title || "")+" "+String(row.text || "").replace(/nem é a classificação|não é a classificação(?: oficial)?/gi,"");
    const order=/\bclassifica|\bposição|\bliderança/i.test(content)
      ? ["06_classificacao","04_estatisticas","05_notas","01_central"]
      : /MVP|notas|destaque/i.test(content)
        ? ["05_notas","04_estatisticas","06_classificacao","01_central"]
        : ["04_estatisticas","01_central","05_notas","06_classificacao"];
    return order.find(role => available.has(role) && !excluded.includes(role)) || null;
  }
  // Stable visual formats; abstract motifs are editorial graphics, not scene images.
  function format(row) {
    if (row.private) return "private";
    if (row.historical) return "archive";
    if (row.squadSource || row.marketSource) return "record";
    const k=kind(row);
    return k==="press" && /response/.test(row.class||"") ? "quote" :
      ({match:"match",news:"report",press:"interview",fans:"voices",board:"bulletin",goal:"commitment",market:"transfer",backstage:"internal"}[k]||"report");
  }
  // Local, generated editorial illustrations: no player likeness or documentary claim.
  const ART = Object.freeze({
    news: ["editorial-estadio.webp","Estádio ao entardecer"],
    press: ["editorial-imprensa.webp","Microfones de uma sala de imprensa vazia"],
    fans: ["editorial-torcida.webp","Arquibancada com cachecóis e bandeiras"],
    backstage: ["editorial-vestiario.webp","Vestiário vazio com material de treino"]
  });
  function illustration(row, used = new Set()) {
    const k=kind(row), c=row.class||"";
    if(row.private || row.historical || row.squadSource || row.marketSource ||
       ["analysis","fact","ocr_fact","continuous_fact"].includes(c)) return null;
    if(k==="news" && !["qwen_editorial","news"].includes(c))return null;
    if(k==="backstage" && !/Comissão|Elenco|Vestiário|Preparação/i.test(row.audience||row.story?.audience||""))return null;
    const entry=ART[k];if(!entry||used.has(entry[0]))return null;
    used.add(entry[0]);
    return {file:entry[0],alt:entry[1],caption:"Imagem ilustrativa · gerada por IA · não retrata o acontecimento"};
  }
  function illustrationMarkup(art) {
    if(!art)return "";
    return '<figure class="editorial-art"><img src="'+escape(art.file)+'" width="720" height="405" loading="lazy" decoding="async" alt="'+escape(art.alt)+'"><figcaption>'+escape(art.caption)+'</figcaption></figure>';
  }
  function page(rows, index, size=24) {
    const pages=Math.max(1,Math.ceil(rows.length/size)), current=Math.max(0,Math.min(pages-1,Number.isInteger(index)?index:0));
    return {rows:rows.slice(current*size,(current+1)*size),current,pages,total:rows.length};
  }
  function commitment(event) {
    const c = event?.commitment;
    if (!c) return "";
    const hits = c.results.filter(x => x.passed).length;
    const steps = Array.from({length:c.window},(_,i)=>{
      const r = c.results[i], label = !r ? "Pendente" : r.passed ? "Cumpriu" : "Não cumpriu";
      return '<li class="md-step '+(!r?"waiting":r.passed?"positive":"negative")+'"><span>Jogo '+(i+1)+'</span><strong>'+label+'</strong></li>';
    }).join("");
    return '<div class="md-commitment"><div class="md-commitment-head"><strong>'+hits+'/'+c.required+' critérios</strong><span>'+c.results.length+'/'+c.window+' resultados observados</span></div><ol class="md-steps">'+steps+'</ol><small>Prazo: próximas evidências disponíveis, não dias do calendário real.</small></div>';
  }
  // Publish only literal, unambiguous statements from the existing saved diary.
  // No sentiment model, no automatic penalty, no duplicate on refresh.
  function statementImpact(matches, responses) {
    const delta={board:0,squad:0,dressing_room:0,fans:0,press:0},feed=[];
    const asof=matches.at(-1)?.date;
    const seen=new Set();
    if(!asof)return {delta,feed};
    for(const m of matches){
      const r=responses.find(x=>x.match===m.id);
      if(typeof r?.text!=="string"||!m.source||!m.date||m.date>asof||seen.has(m.date))continue;
      const literal=r.text.normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase().trim().replace(/[.!]$/,"");
      let weights,title;
      if(literal==="assumo a responsabilidade pelo resultado"){
        weights={board:.025,press:.04,fans:.025};title="Treinador assume responsabilidade";
      }else if(literal==="reconheco o trabalho do elenco"||literal==="elogio o trabalho do elenco"){
        weights={squad:.04,dressing_room:.04,fans:.02};title="Treinador reconhece o trabalho do elenco";
      }else continue;
      const elapsed=(Date.parse(asof)-Date.parse(m.date))/86400000;
      if(!Number.isFinite(elapsed)||elapsed<0)continue;
      seen.add(m.date);
      for(const [k,v] of Object.entries(weights))delta[k]+=v*2**(-elapsed/21);
      feed.push({id:"statement_impact:"+m.id,statementImpact:true,date:m.date,match_id:m.id,source_refs:[m.source],class:"editorial_reaction",origin:"fiction",title,
        text:"Repercussão simulada da declaração pública registrada. Reconhecimento limitado, sem pressupor apoio real ou efeito esportivo.",audience:"Imprensa"});
    }
    for(const k of Object.keys(delta))delta[k]=Math.round(Math.min(.12,delta[k])*100)/100;
    return {delta,feed};
  }
  function indicators(values, delta, previous) {
    const signed = v => (v > 0 ? "+" : "") + v.toFixed(2).replace(".",",");
    return '<div class="md-indicators">'+values.map(v=>{
      const d=delta[v.id]||0, before=previous?.[v.id], projected=Math.max(-5,Math.min(5,v.value+d));
      const diff=Number.isFinite(before)?Math.round((d-before)*100)/100:null;
      const trend=diff===null?"Sem comparação":diff>0?"Subiu "+signed(diff):diff<0?"Caiu "+signed(diff):"Estável";
      return '<div class="md-indicator"><div><strong>'+escape(v.label)+'</strong><span class="md-trend '+(diff>0?"positive":diff<0?"negative":"neutral")+'">'+trend+'</span></div><div class="md-indicator-value"><b>'+signed(projected)+'</b><small>Δ '+signed(d)+' vs. base</small></div><meter min="-5" max="5" value="'+projected+'" aria-label="'+escape(v.label)+' simulado"></meter></div>';
    }).join("")+'</div>';
  }
  const api = Object.freeze({escape, chronology, cover, editorial, groups, kind, desk, highlights, evidenceRole, format, illustration, illustrationMarkup, page, commitment, indicators, statementImpact});
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.MLUMatchday = api;
})(globalThis);
