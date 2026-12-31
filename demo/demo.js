"use strict";
const engine = MLUStory, hub = MLUMatchday, esc = hub.escape;
const club = "Atlético do Vale", key = "mlu-demo-atletico-2030-v1";
const matches = demoGames.map(g => engine.makeMatch(g.match, club));
const initial = () => ({count:2, journal:engine.fresh(matches.slice(0,2)), answers:{}});
let state = initial();
try {
  const saved = JSON.parse(localStorage.getItem(key));
  if (saved && Number.isInteger(saved.count) && saved.count>=2 && saved.count<=matches.length && engine.validateJournal(saved.journal,matches.slice(0,saved.count)) && !engine.replay(matches.slice(0,saved.count),saved.journal,club).invalidDecisions && saved.answers && typeof saved.answers==="object") {
    state = {count:saved.count,journal:saved.journal,answers:{}};
    for (const m of matches.slice(0,saved.count)) {
      const answer=saved.answers[m.id];
      if(typeof answer==="string" && answer.length<=500) state.answers[m.id]=answer;
    }
  }
} catch {}
function save() {
  try {localStorage.setItem(key,JSON.stringify(state));}
  catch {document.querySelector("#notice").textContent="Armazenamento indisponível. As escolhas ficam nesta aba.";}
}
const go=(route,label)=>'<a class="demo-link" href="#'+route+'">'+esc(label)+'</a>';
let editionArt=new Set();
function card(label,title,body,action="",kind="news") {
  const sample={class:({news:"news",press:"press",fans:"editorial_reaction",backstage:"storylet",board:"storylet",goal:"reaction"})[kind]||"news",
    audience:kind==="backstage"?"Comissão técnica":kind==="board"?"Diretoria":null,target:kind==="goal"?"demo":null};
  const desk=hub.desk(sample);
  const art=["news","press","fans","backstage"].includes(kind)?hub.illustration(sample,editionArt):null;
  return '<article class="md-type editorial-card demo-editorial" data-kind="'+kind+'" data-format="'+hub.format(sample)+'">'+hub.illustrationMarkup(art)+'<div class="demo-editorial-body"><div class="editorial-masthead"><div class="editorial-desk"><strong>'+esc(desk.name)+'</strong><small>'+esc(desk.section)+'</small></div><span class="label">'+esc(label)+'</span></div><h2>'+esc(title)+'</h2><p class="quote">'+esc(body)+'</p>'+action+'</div></article>';
}
const labels=[["board","Diretoria"],["squad","Elenco"],["dressing_room","Vestiário"],["fans","Torcida"],["press","Imprensa"]].map(([id,label])=>({id,label,value:0}));
function impact(rows, model) {
  const prev=rows.slice(0,-1),ids=new Set(prev.map(m=>m.id));
  const before=engine.clubConsequences(prev,model.log.filter(x=>ids.has(x.matchId))).delta;
  return '<article class="impact"><span class="label">SIMULAÇÃO · NÃO OFICIAL</span><h2>Clima do clube</h2><p>Tendência desde o resultado anterior · base fictícia 0.</p>'+hub.indicators(labels,model.consequences.delta,before)+'</article>';
}
function eventCard(event, interactive) {
  if(!event)return card("BASTIDORES · FICÇÃO","Nenhuma pauta ativa","A próxima evidência pode abrir outro acontecimento.", "", "backstage");
  const options=interactive&&event.status==="open"?event.choices.map(c=>'<button class="choice" data-choice="'+esc(c.id)+'"><strong>'+esc(c.label)+'</strong><small>'+esc(c.target)+'</small></button>').join(""):"";
  return card("FICÇÃO · "+event.audience,event.title,event.status==="open"&&event.cycle>1?"Meta não cumprida. Uma nova decisão está disponível.":event.decision?.target||event.intro, '<div class="event-meta"><span>Gravidade '+event.severity.toFixed(2)+' / 3</span><span>Meia-vida '+event.halfLife+' dias da carreira</span></div>'+hub.commitment(event)+options+(interactive?"":go("bastidores","Acompanhar pauta")),hub.kind(event));
}
function nextCard(model) {
  return state.count<matches.length?card("DEMONSTRAÇÃO","Próxima evidência","Carregue um resultado fictício já definido para observar a evolução do clube.",'<button class="primary" id="advance">Carregar resultado de exemplo</button>',"goal"):card("DEMONSTRAÇÃO","Todos os exemplos carregados","Consulte o histórico ou reinicie a demonstração.", "", "goal");
}
function render() {
  editionArt=new Set();
  const rows=matches.slice(0,state.count), m=rows.at(-1);
  const model=engine.replay(rows,state.journal,club), event=model.active[0], editorial=hub.editorial(m,rows,model.log,Object.keys(state.answers));
  const route=location.hash.slice(1)||"central";
  document.querySelector("#cover").innerHTML=hub.cover(m,"Placar de demonstração","stadium.webp","");
  for(const a of document.querySelectorAll("nav a")) {
    if(a.hash==="#"+route)a.setAttribute("aria-current","page");else a.removeAttribute("aria-current");
  }
  const outcome=model.log.filter(e=>["followup","reopened","progress"].includes(e.phase)).at(-1);
  const board=model.consequences.boardLog.at(-1);
  const boardCard=board?card("DIRETORIA · FICÇÃO",board.title,board.text,"","board"):"";
  const outcomeCard=outcome?card("COMPROMISSO · AVALIAÇÃO FICTÍCIA",outcome.title,outcome.text,"","goal"):"";
  const form='<form><label for="answer">Sua resposta como treinador</label><textarea id="answer" maxlength="500" required>'+esc(state.answers[m.id]||"")+'</textarea><button>Publicar na demonstração</button></form>';
  const story=card("IMPRENSA · SIMULAÇÃO",editorial.title,editorial.context||"Resultado do cenário fictício desta demonstração.",go("imprensa","Ler imprensa"),"news");
  const fans=card("TORCIDA · REAÇÃO FICTÍCIA",editorial.reaction,editorial.fan,"","fans");
  let html="";
  if(route==="imprensa"){
    html=story+card("COLETIVA · FICÇÃO",editorial.question,state.answers[m.id]||"",form,"press")+boardCard+outcomeCard;
  }else if(route==="torcida"){
    html=fans+impact(rows,model);
  }else if(route==="historico"){
    const facts=rows.map(r=>({id:r.id,date:r.date,title:r.home+" "+r.homeGoals+"–"+r.awayGoals+" "+r.away,text:"Rodada "+r.round,label:"PARTIDA FICTÍCIA",class:"fact"}));
    const interviews=rows.filter(r=>state.answers[r.id]).map(r=>({id:"press:"+r.id,date:r.date,title:"Coletiva da rodada "+r.round,text:state.answers[r.id],label:"COLETIVA · FICÇÃO",class:"response"}));
    const news=rows.map(r=>{const e=hub.editorial(r,rows,model.log,Object.keys(state.answers));return {id:"news:"+r.id,date:r.date,title:e.title,text:e.context,label:"IMPRENSA · FICÇÃO",class:"news"}});
    html='<div class="md-timeline">'+hub.groups([...interviews,...model.log,...facts,...news]).map(g=>'<h2 class="md-day">'+esc(g.date.split("-").reverse().join("/"))+'</h2>'+g.rows.map(e=>'<article class="md-event" data-kind="'+hub.kind(e)+'"><span class="label">'+esc(e.label||"BASTIDORES · FICÇÃO")+'</span><h2>'+esc(e.title)+'</h2><p class="quote">'+esc(e.text)+'</p></article>').join("")).join("")+'</div>';
  }else if(route==="bastidores"){
    html=eventCard(event,true)+outcomeCard+boardCard+nextCard(model)+impact(rows,model);
  }else{
    const v=rows.filter(r=>r.gf>r.ga).length,d=rows.filter(r=>r.gf<r.ga).length;
    html='<div class="demo-form"><div><span>Resultados disponíveis</span><strong>'+rows.length+'</strong></div><div><span>Pontos nos exemplos</span><strong>'+(v*3+rows.length-v-d)+'</strong></div><div><span>Vitórias · Empates · Derrotas</span><strong>'+v+' · '+(rows.length-v-d)+' · '+d+'</strong></div></div>'+
    '<div class="demo-grid"><div><h2 class="section-heading">Notícias do clube</h2>'+story+fans+card("COLETIVA · FICÇÃO",editorial.question,state.answers[m.id]||"Pauta disponível.",go("imprensa","Abrir coletiva"),"press")+outcomeCard+boardCard+'</div><aside><h2 class="section-heading">Acompanhar carreira</h2>'+eventCard(event,false)+nextCard(model)+impact(rows,model)+'</aside></div>';
  }
  document.querySelector("#content").innerHTML=html;
}
document.addEventListener("click",e=>{
  const b=e.target.closest("button");if(!b)return;
  const rows=matches.slice(0,state.count);
  if(b.dataset.choice){const active=engine.replay(rows,state.journal,club).active[0];if(!active)return;
    const next=engine.decide(rows,state.journal,active.id,b.dataset.choice,club);if(!next)return;state.journal=next;
  }else if(b.id==="advance"&&state.count<matches.length)state.count++;
  else if(b.id==="reset")state=initial();else return;
  save();render();
});
document.addEventListener("submit",e=>{
  e.preventDefault();const answer=document.querySelector("#answer").value.trim().slice(0,500);
  if(!answer)return;state.answers[matches[state.count-1].id]=answer;save();render();
  document.querySelector("#notice").textContent="Coletiva publicada na linha do tempo.";
});
window.addEventListener("hashchange",render);render();
