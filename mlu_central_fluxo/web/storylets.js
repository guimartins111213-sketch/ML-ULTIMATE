/* Motor narrativo C. Puro, determinístico, sem busca, relógio do PC ou gravação oficial.
   Recebe somente resultados existentes / prévias OCR explicitamente qualificadas. */
(function(root,factory){
 const api=factory();
 if(typeof module==="object"&&module.exports)module.exports=api;else root.MLUStory=api;
})(typeof globalThis!=="undefined"?globalThis:this,function(){
 "use strict";
 const VERSION=1, DAY=86400000, MAX_RECORDS=256;
 const norm=x=>String(x??"").normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase().replace(/[^a-z0-9]/g,"");
 const integer=x=>Number.isInteger(x)&&x>=0&&x<=99;
 const day=x=>typeof x==="string"&&/^\d{4}-\d\d-\d\d$/.test(x)&&Number.isFinite(Date.parse(x))&&new Date(Date.parse(x)).toISOString().slice(0,10)===x?Date.parse(x)/DAY:null;
 const hash=s=>{let h=2166136261;for(let i=0;i<s.length;i++)h=Math.imul(h^s.charCodeAt(i),16777619);return h>>>0};
 const keyOk=x=>typeof x==="string"&&/^[a-zA-Z0-9_.:-]{1,150}$/.test(x);
 const result=m=>m.gf>m.ga?"V":m.gf<m.ga?"D":"E";
 const origin=m=>m.origin==="ocr_partial"?"prévia OCR não aplicada":m.origin==="review"?"evidência em revisão":"histórico aplicado";
 const scoreText=m=>m.home+" "+m.homeGoals+"–"+m.awayGoals+" "+m.away;
 const statement=m=>"R"+m.round+" · "+scoreText(m)+" · "+origin(m)+(m.played===false?" (simulada no jogo, registro existente)":"");
 function makeMatch(raw,club){
   if(!raw||typeof raw.home!=="string"||typeof raw.away!=="string"||!norm(raw.home)||!norm(raw.away)||!keyOk(raw.match_id)||day(raw.date)===null||!Number.isInteger(raw.round)||raw.round<1||!integer(raw.result?.final_score?.home)||!integer(raw.result?.final_score?.away))return null;
   const side=norm(raw.home)===norm(club)?"home":norm(raw.away)===norm(club)?"away":null;
   if(!side||norm(raw.home)===norm(raw.away)||!["applied","review","ocr_partial"].includes(raw.status))return null;
   if(raw.venue!==side)return null;
   let mvp=null;
   if(raw.mvp&&typeof raw.mvp.name==="string"&&raw.mvp.name.length<=100&&norm(raw.mvp.name)&&Number.isFinite(raw.mvp.rating)&&raw.mvp.rating>=0&&raw.mvp.rating<=10){
      // R15 source establishes MVP of managed club; partial requires explicit matching side.
      if(raw.status==="review"||raw.mvp.side===side)mvp={name:raw.mvp.name,rating:raw.mvp.rating};
   }
   return {id:raw.match_id,round:raw.round,date:raw.date,day:day(raw.date),origin:raw.status,
      home:raw.home,away:raw.away,homeGoals:raw.result.final_score.home,awayGoals:raw.result.final_score.away,
      gf:raw.result.final_score[side],ga:raw.result.final_score[side==="home"?"away":"home"],side,mvp,
      source:raw.status==="ocr_partial"?"ocr:"+raw.report_sha256:"match:"+raw.match_id,
      played:raw.status==="ocr_partial"?null:raw.mode!=="simulated"};
 }
 function snapshots(data){
   if(!data?.factual||!data?.career||data.integrity?.revision!==4||data.integrity?.applied_matches!==2||data.integrity?.state_write_enabled!==false||data.integrity?.ollama_enabled!==false)return [];
   const club=data.career.club, f=data.factual, rows=[...f.history,f.pending_match];
   const p=data.flow?.ocr?.partial, n=f.next_match;
   // Never use agenda as a result or source of filled context.
   if(p?.kind==="partial_review"&&p.identity_ok===true&&p.canonical_validated===false&&p.state_committed===false&&p.state_writes===0&&p.ollama_calls===0&&p.score&&p.context&&n&&
       /^[a-f0-9]{64}$/.test(p.report_sha256||"")&&norm(n.home)===norm(p.context.home)&&norm(n.away)===norm(p.context.away)&&
       p.context.round===n.round&&p.context.date===n.date&&p.context.venue===n.venue){
      rows.push({match_id:n.match_id,round:p.context.round,date:p.context.date,home:p.context.home,away:p.context.away,
       venue:p.context.venue,status:"ocr_partial",result:{final_score:p.score},mvp:p.mvp,report_sha256:p.report_sha256});
   }
   if(rows.some(r=>r.match_id===n?.match_id)){
     for(const m of data.flow?.continuous?.matches||[]){
       if(m.status==="ocr_partial"&&/^[a-f0-9]{64}$/.test(m.report_sha256||""))rows.push(m);
     }
   }
   const out=rows.filter(Boolean).map(r=>makeMatch(r,club)).filter(Boolean).sort((a,b)=>a.day-b.day||a.id.localeCompare(b.id));
   const ids=new Set();return out.filter(m=>{if(ids.has(m.id))return false;ids.add(m.id);return true});
 }
 // Catálogo sem fatos inventados. Cada escolha cria efeito exclusivamente narrativo e um critério objetivo de acompanhamento.
 const choose=(id,label,detail,target,rule)=>({id,label,detail,target,rule});
 const CATALOG=[
  {id:"defensive_review",title:"Conversa sobre equilíbrio defensivo",audience:"Comissão técnica",severity:3,halfLife:5,cooldown:15,weight:100,
   eligible:(m,h)=>m.ga>=2&&h.length>1&&h[h.length-2].ga>=2,
   context:(m,h)=>[statement(h[h.length-2]),statement(m)],
   intro:"Nesta cena fictícia, a comissão propõe rever a proteção defensiva antes do próximo compromisso. Não se pressupõe erro de nenhum jogador.",
   choices:[
    choose("review_cover","Priorizar coberturas defensivas","A comissão prepara uma revisão interna; a proteção defensiva passa a ser pauta de acompanhamento.","Sofrer no máximo um gol no próximo jogo com evidência.","concede_at_most_one"),
    choose("balance","Manter equilíbrio entre ataque e defesa","A comissão vai acompanhar o resultado sem impor uma mudança de esquema.","Não perder a próxima partida com evidência.","avoid_defeat"),
    choose("defer","Adiar a conversa","A pauta fica pendente até a próxima partida comprovada.","Reabrir a conversa no próximo jogo.","reopen")
   ]},
  {id:"mvp_continuity",title:"Reconhecimento e continuidade",audience:"Elenco / comissão técnica",severity:1,halfLife:7,cooldown:18,weight:85,
   eligible:(m,h)=>!!m.mvp&&h.length>1&&!!h[h.length-2].mvp&&norm(m.mvp.name)===norm(h[h.length-2].mvp.name),
   context:(m,h)=>[statement(h[h.length-2])+" · MVP "+(h[h.length-2].origin==="ocr_partial"?"candidato: ":"")+h[h.length-2].mvp.name,statement(m)+" · MVP "+(m.origin==="ocr_partial"?"candidato: ":"")+m.mvp.name],
   intro:"Nesta cena fictícia, a comissão sugere reconhecer a sequência de boas avaliações sem atribuir gols, titularidade ou sentimentos ao atleta.",
   choices:[
    choose("recognize","Elogiar a atuação","O reconhecimento fica registrado na narrativa, sem garantir escalação.","Encerrar a pauta de reconhecimento.","close"),
    choose("collective","Valorizar o trabalho coletivo","O foco narrativo passa a ser o desempenho do grupo.","Acompanhar se o time evita derrota na próxima partida.","avoid_defeat"),
    choose("defer","Deixar para depois","A pauta permanece para outro momento.","Reavaliar no próximo jogo.","reopen")
   ]},
  {id:"draw_sequence",title:"Conversão de empates em vitórias",audience:"Diretoria (ficção)",severity:2,halfLife:6,cooldown:14,weight:90,
   eligible:(m,h)=>h.length>=2&&result(m)==="E"&&result(h[h.length-2])==="E",
   context:(m,h)=>[statement(h[h.length-2]),statement(m)],
   intro:"Uma reunião fictícia de planejamento propõe discutir a busca por três pontos. Não é uma cobrança ou ameaça de demissão confirmada.",
   choices:[choose("target_win","Buscar a vitória sem mudar tudo","Fica uma meta narrativa de vitória, sem prever o placar.","Vitória no próximo jogo com evidência.","win"),
    choose("stability","Preservar estabilidade","A narrativa prioriza continuidade e evita pressão artificial.","Não perder a próxima partida.","avoid_defeat"),
    choose("defer","Adiar a reunião","A pauta é retomada após nova evidência.","Reabrir no próximo jogo.","reopen")]},
  {id:"recovery",title:"Reorganização após derrota",audience:"Comissão técnica",severity:2,halfLife:5,cooldown:12,weight:90,
   eligible:m=>result(m)==="D",context:m=>[statement(m)],
   intro:"A comissão, em uma cena fictícia, sugere revisar o planejamento. Não há diagnóstico de desgaste, lesão ou conflito no elenco.",
   choices:[choose("review","Rever prioridades","Abre um acompanhamento do próximo desempenho coletivo.","Não perder a próxima partida.","avoid_defeat"),
    choose("close","Encerrar a pauta","A conversa termina nesta narrativa, sem ação no jogo.","Encerrar agora.","close")]},
  {id:"result_balance",title:"Debate sobre o próximo compromisso",audience:"Comissão técnica",severity:1,halfLife:6,cooldown:16,weight:50,
   eligible:m=>result(m)==="E"&&m.ga>=2,context:m=>[statement(m)],
   intro:"A cena fictícia convida o treinador a escolher uma prioridade para a preparação, sem pressupor problemas internos.",
   choices:[choose("defense","Dar atenção à defesa","A narrativa registra essa prioridade.","Sofrer até um gol no próximo jogo.","concede_at_most_one"),
    choose("attack","Manter foco ofensivo","A pauta vira um acompanhamento de produção ofensiva.","Marcar ao menos um gol no próximo jogo.","score_one"),
    choose("close","Sem nova pendência","A pauta é encerrada.","Encerrar agora.","close")]},
  {id:"away_fans",title:"Torcida debate o resultado fora",audience:"Torcida (ficção)",severity:1,halfLife:5,cooldown:18,weight:40,routine:true,
   eligible:m=>m.side==="away"&&result(m)==="E",context:m=>[statement(m)],
   intro:"Repercussão fictícia: parte da torcida valoriza o ponto fora; outra prefere uma equipe mais decisiva. Não representa manifestações reais nem pesquisa de opinião.",
   choices:[choose("acknowledge","Reconhecer a importância do apoio","O feed narrativo registra uma resposta institucional ao debate.","Encerrar essa repercussão.","close"),
    choose("focus","Focar no próximo compromisso","A conversa passa a acompanhar o próximo resultado.","Não perder a próxima partida com evidência.","avoid_defeat")]},
  {id:"press_questions",title:"A imprensa propõe um novo debate",audience:"Imprensa (ficção)",severity:1,halfLife:4,cooldown:14,weight:35,routine:true,
   eligible:m=>m.gf>=2&&m.ga>=2,context:m=>[statement(m)],
   intro:"Pauta editorial fictícia: como conciliar produção ofensiva e controle dos gols sofridos? Nenhum lance ou declaração foi atribuído a uma pessoa real.",
   choices:[choose("answer","Assumir a pauta defensiva","A cobertura fictícia retoma a meta definida após a próxima partida.","Sofrer no máximo um gol.","concede_at_most_one"),
    choose("close","Encerrar o assunto","A pauta não vira pendência de acompanhamento.","Encerrar agora.","close")]},
  {id:"good_result",title:"Manter a regularidade",audience:"Comissão técnica",severity:1,halfLife:8,cooldown:18,weight:20,routine:true,
   eligible:m=>result(m)==="V",context:m=>[statement(m)],
   intro:"Em uma breve cena fictícia, a comissão propõe aproveitar o resultado para manter o planejamento, sem inventar reações.",
   choices:[choose("follow","Acompanhar regularidade","Registra uma pauta de continuidade.","Evitar derrota no próximo jogo.","avoid_defeat"),
    choose("close","Encerrar conversa","Nada fica pendente.","Encerrar agora.","close")]},
  {id:"routine",title:"Alinhamento de trabalho",audience:"Comissão técnica",severity:1,halfLife:7,cooldown:21,weight:10,routine:true,
   eligible:()=>true,context:m=>[statement(m)],
   intro:"Uma conversa de rotina fictícia sobre preparação do próximo compromisso; não pressupõe treino, escalação ou notícia real.",
   choices:[choose("follow","Acompanhar o próximo jogo","Registra uma revisão simples de resultado.","Consultar o próximo resultado comprovado.","observe"),
    choose("close","Seguir normalmente","A conversa não gera pendência.","Encerrar agora.","close")]}
 ];
 // New opt-in commitments retain the old catalog IDs and journal format.
 const extended=(id,label,detail,target,rule,window,required)=>({...choose(id,label,detail,target,rule),window,required});
 const EXTRA={
   defensive_review:[extended("cover_two","Assumir compromisso defensivo por dois jogos","A comissão acompanha as duas próximas evidências, sem alterar a escalação.","Sofrer até um gol em cada um dos próximos dois resultados disponíveis.","concede_at_most_one",2,2)],
   draw_sequence:[extended("win_two","Assumir compromisso de vitória em dois jogos","A diretoria fictícia acompanha a busca por três pontos.","Vencer pelo menos uma das próximas duas partidas com evidência.","win",2,1)],
   recovery:[extended("stability_three","Assumir compromisso de recuperação","A comissão acompanha a regularidade ao longo dos próximos resultados.","Evitar derrota em pelo menos dois dos próximos três resultados disponíveis.","avoid_defeat",3,2)],
   mvp_continuity:[extended("collective_three","Acompanhar a regularidade do grupo","O reconhecimento vira uma meta coletiva, não individual.","Evitar derrota em pelo menos dois dos próximos três resultados disponíveis.","avoid_defeat",3,2)]
 };
 const byId=id=>CATALOG.find(c=>c.id===id);
 function fresh(matches){return {version:VERSION,start:matches.at(-1)?.id||null,decisions:[]}}
 function validateJournal(j,matches){
   if(!j||j.version!==VERSION||!Array.isArray(j.decisions)||j.decisions.length>MAX_RECORDS||!matches.some(m=>m.id===j.start))return null;
   const seen=new Set(),valid=[];
   for(const a of j.decisions){
     if(!a||!keyOk(a.event)||!keyOk(a.choice)||!keyOk(a.match)||!Number.isInteger(a.cycle)||a.cycle<1||!matches.some(m=>m.id===a.match))return null;
     const k=a.event+":"+a.cycle;if(seen.has(k))return null;seen.add(k);
     valid.push({event:a.event,choice:a.choice,match:a.match,cycle:a.cycle});
   }
   return {version:VERSION,start:j.start,decisions:valid};
 }
 function rulePassed(rule,m){
   if(rule==="concede_at_most_one")return m.ga<=1;
   if(rule==="win")return result(m)==="V";
   if(rule==="avoid_defeat")return result(m)!=="D";
   if(rule==="score_one")return m.gf>=1;
   if(rule==="observe")return true;
   if(rule==="reopen")return false;
   return null;
 }
 function replay(matches,journal,career="internacional:2027"){
   const j=validateJournal(journal,matches)||fresh(matches);
   const events=[],log=[],usedDecisions=new Set(), seen=[];
   const start=matches.findIndex(m=>m.id===j.start);
   function record(e,m,phase,title,text,meta={}){
     log.push({id:e.id+":"+phase+":"+e.cycle+":"+m.id,eventId:e.id,class:"storylet",date:m.date,title,text,
       matchId:m.id,origin:"fiction",sourceRefs:[m.source],sourceLabel:origin(m),phase,cycle:e.cycle,...meta});
   }
   if(start<0)return {journal:j,events,log,active:[],closed:[],seen,latest:null,invalidDecisions:0};
   for(let idx=start;idx<matches.length;idx++){
     const m=matches[idx],h=matches.slice(0,idx+1);
     let followup=false;
     // Only actual career date/match advances a pending issue; browser reload never advances time.
     for(const e of events.filter(x=>["open","monitoring"].includes(x.status))){
       if(m.id===e.lastMatch)continue;
       const age=m.day-e.openedDay;
       if(e.status==="monitoring"&&m.day>=e.decisionDay){
         let passed=rulePassed(e.rule,m),progressMeta={};
         if(e.commitment){
           const c=e.commitment;c.results.push({matchId:m.id,source:m.source,passed});
           e.lastMatch=m.id;e.lastDate=m.date;followup=true;
           const hits=c.results.filter(x=>x.passed).length;
           progressMeta={window:c.window,required:c.required,hits,observed:c.results.length,sourceRefs:[...new Set([c.source,...c.results.map(x=>x.source)])]};
           if(c.results.length<c.window){
             record(e,m,"progress","Compromisso em acompanhamento","Na narrativa: "+hits+" de "+c.required+" critérios cumpridos; "+c.results.length+"/"+c.window+" resultados observados. "+statement(m)+".",{...progressMeta,rule:e.rule,target:e.decision.target});
             continue;
           }
           passed=hits>=c.required;
         }
         if(passed===true){
           followup=true;e.status="resolved";e.lastMatch=m.id;e.lastDate=m.date;
           record(e,m,"followup","Acompanhamento encerrado","Na narrativa, a pauta atingiu o critério definido. "+(e.commitment?progressMeta.hits+"/"+progressMeta.required+" critérios cumpridos em "+progressMeta.observed+" resultados. ":"")+"Evidência: "+statement(m)+".",{rule:e.rule,goalsConceded:m.ga,target:e.decision?.target,...progressMeta});
         }else if(passed===false){
           followup=true;e.status="open";e.cycle++;e.lastMatch=m.id;e.lastDate=m.date;e.openedDay=m.day;
           record(e,m,"reopened","Pauta retomada","Na narrativa, a comissão retoma a conversa: "+(e.commitment?progressMeta.hits+"/"+progressMeta.required+" critérios cumpridos em "+progressMeta.observed+" resultados. ":"")+statement(m)+". Nenhuma punição oficial.",{rule:e.rule,goalsConceded:m.ga,target:e.decision?.target,...progressMeta});
         }
       }else if(e.status==="open"&&age>=2*e.halfLife){
         followup=true;e.status="expired";e.lastMatch=m.id;e.lastDate=m.date;
         record(e,m,"expired","Pauta perdeu prioridade","A conversa não foi respondida e perdeu prioridade após "+age+" dias da carreira, sem penalidade oficial.");
       }
     }
     // Only one active concern at a time; no routine event after every game. Seed is stable.
     const eligible=CATALOG.filter(c=>c.eligible(m,h)&&!events.some(e=>e.template===c.id&&(m.day-e.createdDay)<c.cooldown));
     const notable=eligible.filter(c=>!c.routine);
     const candidates=notable.length?notable:hash(career+"|routine|"+m.id)%100<22?eligible:[];
     let generated=null;
     // Avoid stacking events onto an unresolved issue; at least one clear match between unrelated scenes unless notable.
     if(!followup&&!events.some(e=>["open","monitoring"].includes(e.status))&&candidates.length){
       const ranked=[...candidates].sort((a,b)=>(b.weight+hash(career+m.id+b.id)%17)-(a.weight+hash(career+m.id+a.id)%17)||a.id.localeCompare(b.id));
       const c=ranked[0], id="story:"+c.id+":"+m.id;
       if(!events.some(e=>e.id===id)){
         const e={id,template:c.id,title:c.title,intro:c.intro,audience:c.audience,baseSeverity:c.severity,halfLife:c.halfLife,
           createdDay:m.day,createdDate:m.date,openedDay:m.day,anchor:m.id,lastMatch:m.id,lastDate:m.date,
           status:"open",cycle:1,context:c.context(m,h),sourceRefs:[...new Set([m.source,...(c.context(m,h).length>1&&h.length>1?[h[h.length-2].source]:[])])],choices:[...c.choices,...(EXTRA[c.id]||[])],rule:null,decision:null};
         events.push(e);generated=id;record(e,m,"opened",c.title,c.intro);
       }
     }
     seen.push({id:m.id,generated});
     for(const a of j.decisions.filter(x=>x.match===m.id)){
       const e=events.find(x=>x.id===a.event&&x.status==="open"&&x.cycle===a.cycle);
       const c=e?.choices.find(x=>x.id===a.choice);if(!e||!c)continue;
       usedDecisions.add(a.event+":"+a.cycle);
       e.decision={id:a.choice,label:c.label,detail:c.detail,target:c.target,match:m.id,date:m.date};e.decisionDay=m.day;e.rule=c.rule;
       e.status=c.rule==="close"?"resolved":"monitoring";e.lastMatch=m.id;e.lastDate=m.date;
       e.commitment=c.window?{window:c.window,required:c.required,results:[],source:m.source}:null;
       record(e,m,"decision",c.label,c.detail+" "+c.target,{rule:c.rule,choice:c.id,target:c.target,template:e.template});
     }
   }
   const latest=matches.at(-1);
   const consequences=clubConsequences(matches,log);
   log.push(...consequences.boardLog);
   for(const e of events){
     e.age=Math.max(0,latest.day-e.openedDay);
     e.severity=Number((Math.min(3,e.baseSeverity+.25*(e.cycle-1))*Math.pow(.5,e.age/e.halfLife)).toFixed(2));
   }
   return {journal:j,events,log,seen,latest,consequences,active:events.filter(e=>["open","monitoring"].includes(e.status)),
      closed:events.filter(e=>["resolved","expired"].includes(e.status)),invalidDecisions:j.decisions.length-usedDecisions.size};
 }
 // Read-only narrative delta. Decay uses the career date, never wall time.
 // A board review is an infrequent consequence of repeated unmet commitments,
 // not an invented real meeting or a second decision competing with the active one.
 function clubConsequences(matches,log){
   const latest=matches.at(-1),ids=new Map(matches.map(m=>[m.id,m]));
   const keys=["board","squad","dressing_room","fans","press"];
   const delta=Object.fromEntries(keys.map(k=>[k,0]));
   const failures=[],boardLog=[];let board=null,lastBoard=-Infinity;
   const evaluations=log.filter(x=>["followup","reopened"].includes(x.phase)&&["win","avoid_defeat","score_one","concede_at_most_one"].includes(x.rule));
   for(const m of matches){
     const rows=evaluations.filter(x=>x.matchId===m.id);
     if(board&&board.status==="active"&&(rows.some(x=>x.phase==="followup")||m.day-board.day>=14)){
       const resolved=rows.some(x=>x.phase==="followup");
       board={...board,status:resolved?"resolved":"expired",lastDate:m.date};
       boardLog.push({id:board.id+":"+board.status+":"+m.id,class:"storylet",phase:"board_"+board.status,matchId:m.id,date:m.date,title:resolved?"Diretoria fictícia encerra acompanhamento":"Pauta da diretoria perdeu prioridade",text:resolved?"Um compromisso foi cumprido nas evidências observadas. A cobrança simulada termina.":"A cobrança simulada perdeu relevância após 14 dias da carreira, sem penalidade oficial.",origin:"fiction",sourceRefs:[m.source]});
     }
     if(rows.some(x=>x.phase==="reopened"))failures.push(m);
     const recent=failures.filter(x=>m.day-x.day<=21&&x.day>lastBoard);
     if((!board||board.status!=="active")&&rows.some(x=>x.phase==="reopened")&&recent.length>=2&&m.day-lastBoard>=21){
       lastBoard=m.day;board={id:"board_review:"+m.id,day:m.day,lastDate:m.date,status:"active",refs:recent.map(x=>x.source)};
       boardLog.push({id:board.id,class:"storylet",phase:"board_opened",matchId:m.id,date:m.date,title:"Diretoria fictícia acompanha compromissos",text:"Dois ou mais resultados disponíveis deixaram metas narrativas em aberto em 21 dias. A diretoria simulada acompanha a próxima avaliação, sem ameaça de demissão ou efeito oficial.",origin:"fiction",sourceRefs:board.refs});
     }
   }
   if(latest){
     for(const x of evaluations){
       const m=ids.get(x.matchId);if(!m)continue;
       const age=Math.max(0,latest.day-m.day),decay=Math.pow(.5,age/10),sign=x.phase==="followup"?1:-1;
       const amounts=x.rule==="concede_at_most_one"?[.12,.04,.10,.10,.10]:x.rule==="win"?[.16,.04,.06,.14,.12]:[.10,.06,.10,.10,.08];
       keys.forEach((k,i)=>delta[k]+=sign*amounts[i]*decay);
     }
     if(board?.status==="active")delta.board-=.18*Math.pow(.5,(latest.day-board.day)/7);
   }
   keys.forEach(k=>delta[k]=Math.round(Math.max(-.75,Math.min(.75,delta[k]))*100)/100||0);
   return {delta,board,boardLog,halfLife:10,limit:.75};
 }
 function decide(matches,journal,eventId,choiceId,career){
   const model=replay(matches,journal,career),e=model.active.find(x=>x.id===eventId&&x.status==="open");
   if(!e||!e.choices.some(x=>x.id===choiceId)||!model.latest||model.invalidDecisions||model.journal.decisions.length>=MAX_RECORDS)return null;
   const next={...model.journal,decisions:[...model.journal.decisions,{event:e.id,choice:choiceId,match:model.latest.id,cycle:e.cycle}]};
   const after=replay(matches,next,career);return after.invalidDecisions?null:next;
 }
 // Consequências narrativas imediatas, derivadas do diário (não um novo
 // sorteio). Nenhuma reação é atribuída a uma pessoa, veículo ou torcida real.
 function reactions(model){
   const copy={
     concede_at_most_one:["A preparação defensiva entra na pauta","Na cobertura fictícia, a escolha do treinador passa a pautar o acompanhamento defensivo. O próximo placar observado será usado para avaliar o critério, sem presumir mudanças táticas."],
     win:["A busca por três pontos vira assunto","Nesta cobertura fictícia, a intenção anunciada pelo treinador passa a ser acompanhada. Nenhuma vitória foi prevista."],
     avoid_defeat:["Continuidade ganha espaço no debate","A pauta editorial fictícia enfatiza estabilidade, sem atribuir aprovação real da diretoria ou dos jogadores."],
     score_one:["Produção ofensiva vira assunto","A cobertura fictícia acompanha o critério ofensivo definido pelo treinador, sem atribuir autoria de gols ou prever resultado."],
     observe:["Próximo resultado em acompanhamento","A imprensa fictícia acompanha o desempenho sem impor uma meta esportiva adicional."],
     reopen:["Pauta fica para o próximo compromisso","A repercussão fictícia registra o adiamento; nenhuma cobrança será repetida antes de nova evidência."],
     close:["Pauta encerrada na narrativa","A cobertura fictícia registra o encerramento da conversa, sem consequência esportiva ou oficial."]
   };
   const decisions=(model?.log||[]).filter(x=>x.phase==="decision"&&copy[x.rule]).map(x=>{
     const [title,body]=copy[x.rule];
     return {id:"reaction:"+x.id,eventId:x.eventId,class:"reaction",date:x.date,title,text:body,
       origin:"fiction",sourceRefs:x.sourceRefs,sourceLabel:x.sourceLabel,decisionId:x.id,matchId:x.matchId,target:x.target};
   });
   const outcomes=(model?.log||[]).filter(x=>["followup","reopened"].includes(x.phase)).map(x=>({
     id:"reaction:"+x.id,eventId:x.eventId,class:"reaction",date:x.date,title:x.rule==="concede_at_most_one"?(x.phase==="followup"?"Meta defensiva cumprida no placar observado":"Meta defensiva em debate novamente"):(x.phase==="followup"?"Critério narrativo cumprido":"Critério narrativo reaberto"),
     text:x.text+" A repercussão é fictícia e não representa a opinião de pessoas reais.",origin:"fiction",sourceRefs:x.sourceRefs,sourceLabel:x.sourceLabel,matchId:x.matchId,target:x.target
   }));
   return [...decisions,...outcomes];
 }
 function rgbSwatches(raw){
   if(typeof raw==="string"){if(raw.length>1000)return null;try{raw=JSON.parse(raw)}catch(_){return null}}
   if(!raw||!Array.isArray(raw.rgb)||raw.rgb.length!==5)return null;
   if(!raw.rgb.every(a=>Array.isArray(a)&&a.length===3&&a.every(v=>Number.isInteger(v)&&v>=0&&v<=255)))return null;
   return raw.rgb.map(a=>a.slice()); // Never classifies ambiguous colors as match results.
 }
 return Object.freeze({snapshots,makeMatch,replay,decide,fresh,validateJournal,rgbSwatches,reactions,clubConsequences,catalog:()=>CATALOG.map(c=>({id:c.id,title:c.title,halfLife:c.halfLife,cooldown:c.cooldown})),statement,origin});
});
