"use strict";
const engine = MLUStory, hub = MLUMatchday, esc = hub.escape;
const club = "Atlético do Vale", key = "mlu-demo-atletico-2030-v1";
const matches = demoGames.map(g => engine.makeMatch(g.match, club));
const initial = () => ({count:2, journal:engine.fresh(matches.slice(0,2)), answers:{}});
let state = initial();
try {
  const saved = JSON.parse(localStorage.getItem(key));
  if (saved && [2,3].includes(saved.count) && engine.validateJournal(saved.journal,matches.slice(0,saved.count)) && saved.answers && typeof saved.answers==="object") {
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
function card(label,title,body,action="") {
  return '<article><span class="label">'+esc(label)+'</span><h2>'+esc(title)+'</h2><p class="quote">'+esc(body)+'</p>'+action+'</article>';
}
function render() {
  const rows=matches.slice(0,state.count), m=rows.at(-1), fixture=demoGames[state.count-1];
  const model=engine.replay(rows,state.journal,club), event=model.active[0];
  const route=location.hash.slice(1)||"bastidores";
  document.querySelector("#cover").innerHTML=hub.cover(m,"Placar de demonstração","stadium.webp","");
  for(const a of document.querySelectorAll("nav a")) {
    if(a.hash==="#"+route)a.setAttribute("aria-current","page");else a.removeAttribute("aria-current");
  }
  let html="";
  if(route==="imprensa"){
    html=card("IMPRENSA · FICÇÃO",fixture.title,fixture.body)+card("COLETIVA",fixture.question,state.answers[m.id]||"",'<form><label for="answer">Sua resposta como treinador</label><textarea id="answer" maxlength="500" required>'+esc(state.answers[m.id]||"")+'</textarea><button>Publicar na demonstração</button></form>');
  }else if(route==="torcida"){
    html=card("ARQUIBANCADA · REAÇÃO FICTÍCIA","Voz da torcida",fixture.reaction);
  }else if(route==="historico"){
    const facts=rows.map(r=>({id:r.id,date:r.date,title:r.home+" "+r.homeGoals+"–"+r.awayGoals+" "+r.away,text:"Rodada "+r.round,label:"PARTIDA FICTÍCIA"}));
    const interviews=rows.filter(r=>state.answers[r.id]).map(r=>({id:"press:"+r.id,date:r.date,title:"Coletiva da rodada "+r.round,text:state.answers[r.id],label:"COLETIVA"}));
    html=hub.chronology([...interviews,...model.log,...facts]).map(e=>card((e.label||"BASTIDORES · FICÇÃO")+" · "+e.date.split("-").reverse().join("/"),e.title,e.text)).join("");
  }else{
    if(event)html=card("COMISSÃO TÉCNICA",event.title,event.decision?.target||event.intro,event.status==="open"?event.choices.map(c=>'<button class="choice" data-choice="'+esc(c.id)+'">'+esc(c.label)+'</button>').join(""):"");
    const outcome=model.log.filter(e=>["followup","reopened"].includes(e.phase)).at(-1);
    if(outcome)html+=card("ACOMPANHAMENTO DA META",outcome.title,outcome.text);
    if(state.count===2)html+=card("RODADA 3","Próximo resultado fictício","Escolha uma prioridade para acompanhar seu efeito na partida seguinte.",event?.decision||state.journal.decisions.length?'<button class="primary" id="advance">Carregar resultado de exemplo</button>':"");
    if(!html)html=card("BASTIDORES","Pauta encerrada","Consulte a linha do tempo para rever suas escolhas.");
  }
  document.querySelector("#content").innerHTML=html;
}
document.addEventListener("click",e=>{
  const b=e.target.closest("button");if(!b)return;
  const rows=matches.slice(0,state.count);
  if(b.dataset.choice){const active=engine.replay(rows,state.journal,club).active[0];if(!active)return;
    const next=engine.decide(rows,state.journal,active.id,b.dataset.choice,club);if(!next)return;state.journal=next;
  }else if(b.id==="advance" && state.count===2 && state.journal.decisions.length)state.count=3;
  else if(b.id==="reset")state=initial();else return;
  save();render();
});
document.addEventListener("submit",e=>{
  e.preventDefault();const answer=document.querySelector("#answer").value.trim().slice(0,500);
  if(!answer)return;state.answers[matches[state.count-1].id]=answer;save();render();
  document.querySelector("#notice").textContent="Coletiva publicada na linha do tempo.";
});
window.addEventListener("hashchange",render);render();
