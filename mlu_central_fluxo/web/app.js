"use strict";
const $=s=>document.querySelector(s);
const text=(s)=>String(s??"—").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const num=(n,d=0)=>n===null||n===undefined?"—":Number(n).toLocaleString("pt-BR",{minimumFractionDigits:d,maximumFractionDigits:d});
const date=(iso)=>{const [y,m,d]=iso.split("-").map(Number);return d+" "+["jan","fev","mar","abr","mai","jun","jul","ago","set","out","nov","dez"][m-1]+" "+y};
const score=m=>m.result?.final_score?m.result.final_score.home+" – "+m.result.final_score.away:"Não informado";
const badge=(label,kind="")=>'<span class="badge '+kind+'">'+text(label)+'</span>';
const link=(label,route,kind="")=>'<a class="btn '+kind+'" href="#'+text(route)+'">'+text(label)+'</a>';
const abbr={"Internacional":"INT","São Bernardo":"SBE","Maringá":"MAR","Ferroviária":"FER","Botafogo":"BOT"};
const titles={
 central:["Central da carreira","Brasileirão Série B  •  Jornada de Fábio Matias","central"],
 partidas:["Pré-jogo da Rodada 16","Aguardando as capturas reais; sem compromisso oficial.","partidas"],
 elenco:["Elenco","Disponibilidade observada e dinâmica narrativa em sandbox.","elenco"],
 preparacao:["Preparação da carreira","Agenda, compromissos e condições registradas · sandbox.","preparacao"],
 agenda:["Calendário","Agenda observada, capturas e janelas · sandbox.","agenda"],
 mercado:["Mercado e elenco","Movimentações informadas pelo jogador · sandbox separado.","mercado"],
 imprensa:["Imprensa","Fatos verificados e pautas editoriais da carreira.","imprensa"],
 coletiva:["Pós-jogo e coletiva","Rodada 15 • prévia em sandbox • ainda não aplicada.","imprensa"],
 bastidores:["Bastidores","Acompanhe decisões, repercussões e pendências sem alterar os indicadores oficiais.","bastidores"],
 historico:["Histórico da carreira","Partidas aplicadas pelo motor e partidas em revisão são registros distintos.","historico"]
};
let data=null, route="central", generation=0, feedFilter="all", historyFilter="all", draft="", preview=null, modalIndex=-1, modalReturn=null;
// Narrativa isolada dos fatos da API. Nenhuma escrita de estado.
let session={reviewSeen:false, response:null, deferred:false, plan:null};
let planChoice="", planNote="", notice="";
const allowedFocus=()=>data.flow.available_focus;
const storyEngine=globalThis.MLUStory,memoryEngine=globalThis.MLUMemory;
let storyJournal=null,storyMatches=[],storyModel=null,storyPersist=false,storyStorageRead=false,storySuspended=false,storyNotice="";
let r16Response=null,r16Draft="",nextResponses=[],nextDrafts={};
let storyContextRef=null,memoryRaw=null,pendingMemory=null,heldEntries=null,legacyRaw=null,memoryConflict=false,discardArmed=false,memoryDirty=false;
const storyKey=()=>"MLU_C_NARRATIVE_V2:"+String(data?.career?.club||"").toLowerCase()+":"+String(data?.career?.season||"");
const legacyKey=()=>storyKey().replace("_V2:","_V1:");
const storyCareer=()=>String(data?.career?.club||"")+":"+String(data?.career?.season||"");
function currentContext(){return memoryEngine.context(data,storyMatches)}
function captureEntries(){
 const c=currentContext();
 return {reviewSeen:session.reviewSeen,deferred:session.deferred,
   response15:session.response?{match:c.r15,text:session.response.text}:null,
   response16:r16Response?{match:r16Response.match,text:r16Response.text}:null,
   plan:session.plan?{match:c.plan,focus:session.plan.focus,note:session.plan.note}:null,
   ...(nextResponses.length?{responsesNext:nextResponses.map(x=>({...x}))}:{})};
}
function restoreEntries(e){
 session={reviewSeen:e.reviewSeen,deferred:e.deferred,response:e.response15?{text:e.response15.text,id:data.flow.response_id}:null,
   plan:e.plan?{id:data.flow.plan_id,focus:e.plan.focus,label:allowedFocus().find(x=>x.id===e.plan.focus).label,note:e.plan.note}:null};
 r16Response=e.response16?{...e.response16}:null;
 nextResponses=(e.responsesNext||[]).map(x=>({...x}));nextDrafts=Object.fromEntries(nextResponses.map(x=>[x.match,x.text]));
 draft=session.response?.text||"";r16Draft=r16Response?.text||"";preview=null;
 planChoice=session.plan?.focus||"";planNote=session.plan?.note||"";
}
function suspendStory(message){
 if(!heldEntries&&pendingMemory===null)heldEntries=captureEntries();
 restoreEntries(memoryEngine.empty());
 storySuspended=true;storyModel=null;storyNotice=message;
}
let fileLoadTask=null,fileAvailable=false,fileActive=false,fileRevision=null,fileRaw=null,filePending=false,fileConflict=false,fileNotice="";
function readFileMemory(){if(!fileLoadTask)fileLoadTask=loadFileMemory();return fileLoadTask}
async function loadFileMemory(){
 try{
   const r=await fetch("/api/narrative-memory",{cache:"no-store",credentials:"same-origin"});
   const b=await r.json();
   if(!r.ok||!validFileReceipt(b))throw Error(b.error||"Resposta inválida do diário.");
   fileAvailable=true;fileRevision=b.revision;fileRaw=b.raw;
   if(b.revision!==null){
     storyStorageRead=true;
     if(b.raw!==null){fileActive=true;storyPersist=true;pendingMemory=b.raw;}
   }
 }catch(e){fileNotice="Diário de arquivo indisponível: "+String(e.message||e);}
}
function validFileReceipt(b){return b&&Object.keys(b).length===2&&(b.revision===null||/^[a-f0-9]{64}$/.test(b.revision))&&(b.raw===null||typeof b.raw==="string")&&(b.raw===null||b.revision!==null)}
function rawCurrent(){return memoryEngine.encode(currentContext(),storyJournal,captureEntries(),storyMatches,storyEngine,storyCareer())}
async function writeFileMemory(raw,mode="save"){
 if(!fileAvailable||filePending||fileConflict)return false;
 filePending=true;fileNotice="Gravando e conferindo o diário...";render();
 try{
   const r=await fetch("/api/narrative-memory",{method:"POST",cache:"no-store",credentials:"same-origin",headers:{"Content-Type":"application/json","X-MLU-Memory":"1"},body:JSON.stringify({expected:fileRevision,raw})});
   const b=await r.json();
   if(!r.ok){if(b.conflict)fileConflict=true;throw Error(b.error||"Gravação recusada.");}
   if(!validFileReceipt(b)||b.raw!==raw)throw Error("A leitura de volta não corresponde à gravação.");
   fileRevision=b.revision;fileRaw=b.raw;memoryDirty=false;
   if(raw===null){
     fileActive=false;storyPersist=false;memoryRaw=null;
     if(mode==="discard"){
       pendingMemory=null;heldEntries=null;storyContextRef=null;storyJournal=null;storySuspended=false;discardArmed=false;
       restoreEntries(memoryEngine.empty());storySync();
     }
     fileNotice="Diário do sandbox desativado. Nenhum arquivo oficial foi alterado.";
   }else{
     fileActive=true;storyPersist=true;
     fileNotice="DIÁRIO CONFIRMADO · conteúdo relido do arquivo local.";
   }
   return true;
 }catch(e){
   memoryDirty=true;fileNotice="SEM CONFIRMAÇÃO: "+String(e.message||e)+" As alterações desta aba ainda não estão garantidas após F5.";
   return false;
 }finally{filePending=false;render();}
}
function activateFileMemory(){
 if(storySuspended||filePending||fileConflict||!fileAvailable)return;
 try{
   const raw=rawCurrent();
   if(memoryEngine.decode(raw,currentContext(),storyMatches,storyEngine,storyCareer()).status!=="ok")throw Error("O diário não passou na verificação de leitura.");
   fileActive=true;storyPersist=true;memoryConflict=false;
   void writeFileMemory(raw);
 }catch(e){memoryDirty=true;fileNotice="Não ativado: "+String(e.message||e);render();}
}
async function verifyFileMemory(){
 if(filePending||!fileActive||!fileAvailable)return;
 filePending=true;render();
 try{
   const r=await fetch("/api/narrative-memory",{cache:"no-store",credentials:"same-origin"}),b=await r.json();
   if(!r.ok||!validFileReceipt(b)||b.raw!==fileRaw||b.revision!==fileRevision){fileConflict=true;throw Error("O diário mudou ou está indisponível. Recarregue a Central.");}
   const d=memoryEngine.decode(b.raw,currentContext(),storyMatches,storyEngine,storyCareer());
   if(d.status!=="ok")throw Error("O diário não é compatível com as fontes atuais.");
   const live=JSON.parse(rawCurrent()), saved=JSON.parse(b.raw);
   // Consultar a revisão R15 é navegação, não nova publicação.
   live.entries.reviewSeen=saved.entries.reviewSeen;
   // A valid appended evidence prefix may be replayed before new choices are saved.
   if(memoryEngine.compatible(saved,live))live.refs=saved.refs;
   if(JSON.stringify(live)!==JSON.stringify(saved))throw Error("O conteúdo guardado é diferente da sessão atual.");
   const reactions=storyEngine.reactions(storyEngine.replay(storyMatches,d.journal,storyCareer()));
   if(new Set(reactions.map(x=>x.id)).size!==reactions.length)throw Error("Repercussão duplicada.");
   memoryDirty=false;fileNotice="MEMÓRIA OK · "+d.journal.decisions.length+" decisão(ões), "+(Number(!!d.entries.response15)+Number(!!d.entries.response16)+(d.entries.responsesNext||[]).length)+" coletiva(s), "+Number(!!d.entries.plan)+" plano(s); sem duplicação.";
 }catch(e){memoryDirty=true;fileNotice="FALHA NA VERIFICAÇÃO: "+String(e.message||e);}
 finally{filePending=false;render();}
}

function storySync(){
 storyMatches=storyEngine.snapshots(data);
 const ctx=currentContext();
 if(!storyStorageRead){
   storyStorageRead=true;
   try{
     memoryRaw=window.localStorage?.getItem(storyKey())??null;
     legacyRaw=window.localStorage?.getItem(legacyKey())??null;
     if(memoryRaw!==null)pendingMemory=memoryRaw;
   }catch(_){storyNotice="Memória local indisponível; a narrativa continua somente na aba."}
 }
 if(pendingMemory!==null){
   const result=memoryEngine.decode(pendingMemory,ctx,storyMatches,storyEngine,storyCareer());
   if(result.status!=="ok"){
     suspendStory(result.status==="unavailable"?"Memória suspensa: as referências de partida salvas não correspondem ao relatório atual.":"Memória inválida. Nenhum conteúdo foi reaplicado.");return;
   }
   storyJournal=result.journal;restoreEntries(result.entries);storyContextRef=ctx;
   pendingMemory=null;heldEntries=null;storyPersist=true;storyNotice="Memória restaurada com as referências atuais.";
   if(fileActive)fileNotice="MEMÓRIA RESTAURADA · diário relido e validado.";
 }
 if(storyContextRef&&!memoryEngine.compatible(storyContextRef,ctx)){
   suspendStory("Memória suspensa: uma evidência mudou ou deixou de estar disponível. As decisões anteriores não foram reaplicadas.");return;
 }
 if(heldEntries){restoreEntries(heldEntries);heldEntries=null;storyNotice="Evidências restabelecidas; narrativa da aba recuperada."}
 if(!storyJournal)storyJournal=storyEngine.fresh(storyMatches);
 const valid=storyEngine.validateJournal(storyJournal,storyMatches);
 if(!valid&&storyJournal.start!==null){suspendStory("Memória suspensa: a partida que sustenta as decisões não está disponível.");return;}
 storyJournal=valid||storyEngine.fresh(storyMatches);
 storyModel=storyEngine.replay(storyMatches,storyJournal,storyCareer());
 if(storyModel.invalidDecisions>0){suspendStory("Memória suspensa: há decisão incompatível com as evidências atuais.");return;}
 storyContextRef=ctx;storySuspended=false;
}
function storageUnchanged(){
 try{return (window.localStorage.getItem(storyKey())??null)===memoryRaw}catch(_){return false}
}
function saveStory(){
 if(!storyPersist||storySuspended)return false;
 if(fileActive){
   try{const raw=rawCurrent();if(raw===fileRaw&&!memoryDirty)return true;void writeFileMemory(raw);return false}
   catch(e){memoryDirty=true;fileNotice="Não foi possível serializar o diário: "+String(e.message||e);return false}
 }
 if(memoryConflict){memoryDirty=true;return false;}
 if(!storageUnchanged()){
   memoryConflict=true;memoryDirty=true;storyNotice="A memória mudou em outra aba ou está indisponível. As alterações desta aba não foram gravadas. Reabra a Central para recuperar o diário salvo.";return false;
 }
 try{
   const raw=memoryEngine.encode(currentContext(),storyJournal,captureEntries(),storyMatches,storyEngine,storyCareer());
   if(raw!==memoryRaw){window.localStorage.setItem(storyKey(),raw);memoryRaw=raw}
   memoryDirty=false;return true;
 }catch(_){memoryDirty=true;storyNotice="Não foi possível guardar neste navegador. A última memória salva foi preservada; as novas decisões continuam nesta aba.";return false}
}
function chooseStory(eventId,choice){
 if(storySuspended||!storyModel)return;
 const next=storyEngine.decide(storyMatches,storyJournal,eventId,choice,storyCareer());
 if(!next)return;
 storyJournal=next;storySync();storyNotice="Decisão registrada na camada fictícia. Nenhum efeito no motor oficial.";saveStory();render();
}
function changeStoryMemory(){
 if(storySuspended||memoryConflict||fileActive||fileRevision!==null){render();return}
 if(storyPersist){
   if(!storageUnchanged()){memoryConflict=true;storyNotice="Memória alterada por outra aba. Nenhuma exclusão foi feita.";render();return}
   try{window.localStorage.removeItem(storyKey());memoryRaw=null;storyPersist=false;memoryDirty=false;storyNotice="Memória persistente desativada. As escolhas e coletivas atuais continuam nesta aba."}
   catch(_){storyNotice="Não foi possível apagar a cópia do navegador; nenhuma alteração foi afirmada."}
 }else{
   storyPersist=true;storyNotice="Memória habilitada neste navegador. Guarda escolhas, coletivas publicadas e plano.";
   if(!saveStory())storyPersist=false;
 }
 render();
}
function recoverLegacy(){
 if(storySuspended||memoryConflict||storyPersist||memoryRaw!==null||storyJournal?.decisions.length)return;
 const j=memoryEngine.legacy(legacyRaw,storyMatches,storyEngine,storyCareer());
 if(!j){storyNotice="Diário anterior incompatível com as evidências atuais.";render();return}
 storyJournal=j;storySync();storyNotice="Escolhas do Bloco C anterior recuperadas na aba. O diário antigo não continha as coletivas. Ative a memória para guardar a continuidade.";legacyRaw=null;render();
}
function discardMemory(){
 if(!discardArmed){discardArmed=true;render();return}
 if(fileActive){void writeFileMemory(null,"discard");return}
 if(!storageUnchanged()){memoryConflict=true;storyNotice="O diário mudou em outra aba. Nenhuma exclusão foi feita.";discardArmed=false;render();return}
 try{
   if(memoryRaw!==null)window.localStorage.removeItem(storyKey());
   memoryRaw=null;pendingMemory=null;heldEntries=null;storyContextRef=null;storyJournal=null;storyPersist=false;storySuspended=false;discardArmed=false;memoryDirty=false;restoreEntries(memoryEngine.empty());
   storySync();storyNotice="Diário narrativo V2 apagado. Nenhum arquivo oficial ou relatório OCR foi alterado.";render();
 }catch(_){discardArmed=false;storyNotice="Não foi possível apagar a memória; o diário foi preservado.";render()}
}
function memoryState(){if(filePending)return "GRAVANDO / CONFERINDO";if(fileConflict)return "CONFLITO DE DIÁRIO";if(fileActive&&!storySuspended)return memoryDirty?"SEM CONFIRMAÇÃO":"GUARDADA NO SANDBOX";return storySuspended?"SUSPENSA":memoryConflict?"CONFLITO ENTRE ABAS":storyPersist?(memoryDirty?"ALTERAÇÕES NÃO GUARDADAS":"GUARDADA NESTE NAVEGADOR"):"SOMENTE NESTA ABA"}
function narrativeBlocked(){return '<section class="panel empty-state"><h2>Memória narrativa suspensa</h2><p>'+text(storyNotice)+'</p>'+link("Consultar memória","bastidores","secondary")+'</section>'}
function narrativeStatus(e){return {open:"DECISÃO PENDENTE",monitoring:"EM ACOMPANHAMENTO",resolved:"ENCERRADA",expired:"PERDEU PRIORIDADE"}[e.status]}
function storyFeedItems(){
 // One card per event, updated in place. Lifecycle log remains separate, with its own stable IDs.
 return [...(storyModel?.events||[]).map(e=>({id:e.id,class:"storylet",eventId:e.id,title:e.title,
   text:e.status==="open"&&e.cycle>1?"Pauta retomada após nova evidência. Aguarda nova decisão.":e.decision?e.decision.detail+" "+e.decision.target:e.intro,date:e.lastDate,story:e,status:e.status})),...(storyModel?.consequences?.boardLog||[]).map(x=>({...x,story:{status:x.phase==="board_opened"?(storyModel.consequences.board?.id===x.id?({active:"monitoring",resolved:"resolved",expired:"expired"}[storyModel.consequences.board.status]):"resolved"):x.phase==="board_resolved"?"resolved":"expired"}}))];
}
function storyReactions(){return storyEngine.reactions(storyModel).slice().reverse()}
function r16Match(){return storyMatches.find(m=>m.id===data?.factual?.next_match?.match_id&&m.origin==="ocr_partial")||null}
function r16Fact(){
 const m=r16Match();if(!m)return null;
 const side=m.side==="away"?"fora de casa":"em casa", outcome=m.gf>m.ga?"vence":m.gf<m.ga?"perde":"empata";
 return {id:"ocr_preview:"+m.id,class:"ocr_fact",match_id:m.id,title:"Inter "+outcome+" "+side,text:m.home+" "+m.homeGoals+"–"+m.awayGoals+" "+m.away+
 (m.mvp?". MVP candidato: "+m.mvp.name+" ("+num(m.mvp.rating,1)+").":".")+" Resultado lido dos prints; ainda não aplicado ao motor.",date:m.date};
}
function r16Question(){
 const m=r16Match();if(!m)return null;
 const question=(!r16Response && editorialContext(m)?.question)||(m.gf===m.ga?"Depois do empate, qual deve ser a prioridade para o próximo jogo?":m.gf>m.ga?"O que pretende manter depois desta vitória?":"Qual será a prioridade após este resultado?");
 return {id:"question:"+m.id+":post",class:"r16_question",match_id:m.id,title:question,text:editorialContext(m)?.context||"Pergunta editorial gerada pelo sistema a partir do resultado em prévia. Uma pergunta, sem inventar lances.",date:m.date};
}
function r16ResponseItem(){
 const m=r16Match(),q=r16Question();
 return m&&q&&r16Response?.match===m.id?{id:"response:"+m.id+":post",class:"r16_response",match_id:m.id,title:"Declaração do treinador após a R"+m.round,text:r16Response.text,date:m.date,question:q.title}:null;
}

const continuous=()=>data?.flow?.continuous||{matches:[],batches:[],next_batch:"001",status:"awaiting"};
const laterMatches=()=>continuous().matches;
const editorialCycle=()=>data?.editorial?.cycle||{matches:[],items:[],questions:{},summary:{games:0},pending:0,attempts:0,audit:{}};
function editorialContext(m){
 if(!m)return null;
 return globalThis.MLUMatchday?.editorial(m,storyMatches,storySuspended?[]:(storyModel?.log||[]),storySuspended?[]:[r16Response?.match,...nextResponses.map(x=>x.match)])||null;
}
function cycleItems(){
 const items=editorialCycle().items.slice().reverse();
 if(!globalThis.MLUMatchday?.editorial)return items;
 const byId=new Map(items.map(x=>[x.id,x]));
 return storyMatches.filter(m=>m.origin==="ocr_partial").slice().reverse().flatMap(m=>{
   const c=editorialContext(m);if(!c)return [];
   const batch=laterMatches().find(x=>x.match_id===m.id)?.batch;
   const status=editorialCycle().matches.find(x=>x.match_id===m.id)?.status||"deterministic";
   return [["qwen_editorial",c.title,c.text],["editorial_reaction",c.reaction,c.fan]].map(([kind,title,body])=>{
     const id=kind+":"+m.id, old=byId.get(id), qwen=old?.editorial_source==="qwen";
     if(old?.editorial_source==="qwen_prose")return {...old,source_refs:[...new Set([...(old.source_refs||[]),...c.source_refs])],
       text:kind==="qwen_editorial"?c.text+" "+old.proseText:old.text+" "+c.fan};
     return {id,class:kind,match_id:m.id,date:m.date,batch,origin:"fiction",title:qwen&&kind==="qwen_editorial"?old.title:title,
       text:qwen?body+" "+(kind==="editorial_reaction"?old.text:({"defesa":"A pauta selecionada destaca a organização defensiva.","ataque":"A pauta selecionada destaca a produção ofensiva.","regularidade":"A pauta selecionada destaca a regularidade.","equilibrio":"A pauta selecionada destaca o equilíbrio coletivo.","resultado":"A pauta selecionada destaca o placar observado."}[old.focus]||"")):body,
       ...(qwen?{selection:old.title,selectionText:old.text}:{}),source_refs:c.source_refs,
       editorial_source:qwen?"qwen_context":"deterministic",editorial_status:old?.editorial_status||status};
   });
 });
}
const cycleLabels={pending:"EDITORIAL PENDENTE",accepted:"QWEN CONFIRMADO",rejected:"FALLBACK · SEM RETRY",attempted:"TENTATIVA REGISTRADA · FALLBACK",deterministic:"DETERMINÍSTICO",blocked:"REGISTRO BLOQUEADO"};
const cycleMode=item=>item.editorial_source==="qwen_prose"?"REDAÇÃO QWEN · FICÇÃO":item.editorial_source==="qwen_context"?"QWEN + CONTEXTO LOCAL · FICÇÃO":item.editorial_source==="qwen"?"QWEN · FICÇÃO":"LOCAL · FICÇÃO";
function editorialMedia(item,used=new Set()){
 const md=globalThis.MLUMatchday;
 const later=item.batch&&laterByBatch(item.batch);
 const r16=!later&&((!!r16Match()&&item.match_id===r16Match().id)||item.class==="ocr_fact");
 const legacy=!later&&!r16&&["fact","analysis"].includes(item.class);
 if(!later&&!r16&&!legacy)return null;
 const roles={"01_central":"Central pré-jogo","04_estatisticas":"Estatísticas","05_notas":"Notas e MVP","06_classificacao":"Classificação"};
 const files=legacy?Object.keys(roles).map(role=>({role})):later?later.files:data.flow.ocr.files;
 const urls={"01_central":"central","04_estatisticas":"estatisticas","05_notas":"notas","06_classificacao":"classificacao"};
 const urlFor=role=>legacy?"/evidencias/"+urls[role]+".webp":later?"/carreira-evidencias/"+later.batch+"/"+role:"/r16-evidencias/"+role;
 const excluded=Object.keys(roles).filter(r=>used.has(urlFor(r)));
 const role=md.evidenceRole(item,files,excluded);if(!role)return null;
 const url=urlFor(role);used.add(url);return {role,label:roles[role],url};
}
function editorialCard(item,used=new Set(),lead=false){
 const kind=globalThis.MLUMatchday.kind(item), desk=globalThis.MLUMatchday.desk(item), c=item.class||"", response=/response/.test(c);
 const legacy=["fact","analysis","session_response","editorial_proposal"].includes(c);
 const source=desk.source;
 const route=item.statementImpact?(item.batch?"coletiva/lote/"+item.batch:item.match_id===data.factual.pending_match.match_id?"coletiva":"coletiva/r16"):item.handoff?"preparacao":item.squadPlayer?"elenco":["backstage","board","goal"].includes(kind)||c==="storylet"||c==="reaction"?"bastidores":kind==="press"?(item.batch?"coletiva/lote/"+item.batch:legacy?"coletiva":"coletiva/r16"):kind==="market"||item.marketDeal?"mercado":item.batch?"partidas/lote/"+item.batch:legacy?"partidas/r15":"partidas/r16";
 const media=editorialMedia(item,used),format=globalThis.MLUMatchday.format(item);
 const art=media?null:globalThis.MLUMatchday.illustration(item,used);
 const status=item.story?.status?narrativeStatus(item.story):"";
 return '<article class="panel news-card md-type editorial-card '+(media?"hub-feature":"")+(lead?" editorial-lead":"")+'" data-format="'+format+'" data-kind="'+kind+'" data-event-id="'+text(item.id)+'">'+
 (media?'<a class="hub-evidence" href="#'+route+'"><img loading="lazy" decoding="async" alt="'+text(media.label)+' — captura do jogo" src="'+text(media.url)+'"><span>'+text(media.label)+' · captura do PES</span></a>':globalThis.MLUMatchday.illustrationMarkup(art))+
 '<div class="hub-news-body"><div class="editorial-masthead"><div class="editorial-desk"><strong>'+text(desk.name)+'</strong><small>'+text(desk.section)+'</small></div>'+badge(source,kind==="match"||item.squadSource||item.marketSource?"fact":"proposal")+'</div><h2>'+text(item.title)+'</h2>'+
 (response?'<blockquote class="editorial-quote">“'+text(item.text)+'”</blockquote>':'<p>'+text(item.text)+'</p>')+
 (status?'<div class="editorial-status">'+text(status)+'</div>':"")+
 (item.target?'<p class="small muted">Critério: '+text(item.target)+'</p>':"")+
 (item.selection?'<details class="small"><summary>Enfoque editorial selecionado pelo Qwen</summary><p>'+text(item.selection)+' — '+text(item.selectionText)+'</p></details>':"")+
 '<div class="source">'+date(item.date)+(item.actor&&!item.private&&['Imprensa','Torcida'].includes(item.audience)?' · '+text(item.actor.name)+' (personagem fictício)':'')+((item.squadSource||item.marketSource)?' · '+text(item.squadSource||item.marketSource):'')+'</div>'+link(item.statementImpact?"Ver coletiva":item.handoff?"Acompanhar decisão":item.squadPlayer?"Ver elenco":kind==="press"?"Ver coletiva":route==="bastidores"?"Acompanhar pauta":kind==="market"||item.marketDeal?"Ver mercado":"Ver partida",route,"secondary small")+'</div></article>';
}
function editorialEdition(items,coverImage){
 const used=new Set(coverImage?[coverImage]:[]);
 // The ranked desk chooses the stories; a contextual image earns the lead slot.
 const lead=items.findIndex(item=>editorialMedia(item,new Set(used)));
 const ordered=lead>0?[items[lead],...items.filter((_,i)=>i!==lead)]:items;
 return '<div class="editorial-edition">'+ordered.map((item,i)=>editorialCard(item,used,i===0)).join("")+'</div>';
}
const archivePages={feed:0,timeline:0,history:0,imports:0};
function archivePage(type,rows){return globalThis.MLUMatchday?.page(rows,archivePages[type])||{rows,current:0,pages:1,total:rows.length};}
function archiveNav(type,p){
 if(p.pages<=1)return "";
 return '<nav class="archive-nav" aria-label="Páginas do arquivo"><button class="btn secondary small" data-archive="'+type+'" data-page="'+(p.current-1)+'" '+(p.current===0?"disabled":"")+'>Anterior</button><span>Página '+(p.current+1)+' de '+p.pages+' · '+p.total+' registros</span><button class="btn secondary small" data-archive="'+type+'" data-page="'+(p.current+1)+'" '+(p.current+1===p.pages?"disabled":"")+'>Próxima</button></nav>';
}
function cycleNewsCard(item){
 const route=item.batch?"partidas/lote/"+item.batch:"partidas/r16";
 const img=item.batch&&/^(?:[0-9]{3}|[1-9][0-9]{3,11})$/.test(item.batch)?"/carreira-evidencias/"+item.batch+"/04_estatisticas":"/r16-evidencias/04_estatisticas";
 const featured=item.class==="qwen_editorial",kind=featured?"news":"fans";
 return '<article class="panel news-card md-type '+(featured?"hub-feature":"")+'" data-kind="'+kind+'" data-event-id="'+text(item.id)+'">'+
 (featured?'<a class="hub-evidence" href="#'+route+'"><img loading="lazy" alt="Captura das estatísticas: evidência do jogo, não da cena fictícia" src="'+img+'"><span>Captura da partida · base da análise</span></a>':"")+
 '<div class="hub-news-body">'+badge(cycleMode(item),"proposal")+'<h2>'+text(item.title)+'</h2><p>'+text(item.text)+'</p>'+(item.selection?'<details class="small"><summary>Enfoque editorial selecionado pelo Qwen</summary><p>'+text(item.selection)+' — '+text(item.selectionText)+'</p></details>':"")+'<div class="source">'+date(item.date)+' · '+text(cycleLabels[item.editorial_status]||"PAUTA FICTÍCIA")+'</div>'+link("Ver partida",route,"secondary small")+'</div></article>';
}
function cyclePanel(){
 const c=editorialCycle(),a=c.summary,r=c.matches.at(-1);
 if(!a.games)return "";
 return '<section class="panel"><div class="panel-title"><h2>Resumo das prévias após R16</h2>'+badge("SANDBOX","analysis-tone")+'</div><div class="r16-metrics">'+[[a.games,"Partidas"],[a.points,"Pontos nos resultados"],[a.gf,"Gols marcados"],[a.ga,"Gols sofridos"]].map(([v,l])=>'<div><strong>'+text(v)+'</strong><span class="small muted">'+text(l)+'</span></div>').join("")+'</div><p>'+a.wins+' V · '+a.draws+' E · '+a.losses+' D</p><p class="small muted">Não é classificação oficial. Sem expectativa pré-jogo canônica, os cinco indicadores oficiais ficam congelados.</p><div class="issue-item"><strong>Editorial local</strong><p>'+c.attempts+' tentativa(s) registradas nas novas partidas · '+c.pending+' pendente(s).</p>'+(r?badge(cycleLabels[r.status]||"EDITORIAL","proposal"):"")+'</div>'+link("Importar / acompanhar","importacoes","secondary small")+'</section>';
}
const batchRoute=(m)=>"partidas/lote/"+m.batch;
const collectiveRoute=(m)=>"coletiva/lote/"+m.batch;
const laterByBatch=(batch)=>laterMatches().find(m=>m.batch===batch);
const storyFor=(m)=>storyMatches.find(x=>x.id===m.match_id);
function latestFollowup(){
 return (storyModel?.log||[]).filter(x=>["followup","reopened"].includes(x.phase)&&x.rule==="concede_at_most_one").at(-1);
}
function targetCard(){
 const event=latestFollowup();if(!event)return "";
 const ok=event.phase==="followup",m=storyMatches.find(x=>x.id===event.matchId);
 return '<section class="panel reaction-panel"><div class="panel-title"><h2>Meta defensiva acompanhada</h2>'+badge(ok?"ATINGIDA":"PAUTA REABERTA",ok?"applied":"pending")+'</div><p>'+text(m?"R"+m.round+" · "+m.home+" "+m.homeGoals+"–"+m.awayGoals+" "+m.away:"")+'</p><h3>'+text(event.window?event.hits+'/'+event.required+' critérios · '+event.observed+'/'+event.window+' resultados':event.goalsConceded+' gol(s) sofrido(s) · meta: no máximo 1')+'</h3><p>'+text(event.text)+'</p><p class="footnote">Avaliação narrativa, não alteração dos indicadores oficiais.</p>'+link("Ver bastidores","bastidores","secondary small")+'</section>';
}
function laterFact(m){
 const k=storyFor(m);if(!k)return null;
 const outcome=k.gf>k.ga?"vence":k.gf<k.ga?"perde":"empata";
 return {id:"ocr_preview:"+k.id,class:"continuous_fact",match_id:k.id,title:"Inter "+outcome+" "+(k.side==="away"?"fora de casa":"em casa"),text:k.home+" "+k.homeGoals+"–"+k.awayGoals+" "+k.away+(k.mvp?". MVP candidato: "+k.mvp.name+" ("+num(k.mvp.rating,1)+").":".")+(m.diagnostic?.visual_review?" Prévia com conferência visual, não aplicada.":" Prévia OCR não aplicada."),date:k.date,batch:m.batch,round:k.round};
}
function priorCollective(k){
 if(storySuspended)return null;
 const i=storyMatches.findIndex(m=>m.id===k.id);if(i<1)return null;
 const prev=storyMatches.slice(Math.max(0,i-5),i).reverse().find(m=>m.date<k.date&&([r16Response,...nextResponses].some(x=>x?.match===m.id)||(data.factual.pending_match.match_id===m.id&&session.response)));
 if(!prev)return null;
 const r=[r16Response,...nextResponses].find(x=>x?.match===prev.id);
 const earlier=r||((data.factual.pending_match.match_id===prev.id&&session.response)?{text:session.response.text}:null);
 return earlier?{round:prev.round,text:earlier.text.length>180?earlier.text.slice(0,177)+"…":earlier.text,interpretation:(data.statement_memory||[]).find(x=>x.id===prev.id)?.interpretation}:null;
}
function laterQuestion(m){
 const k=storyFor(m);if(!k)return null;
 const t=(storyModel?.log||[]).find(x=>x.matchId===k.id&&["followup","reopened"].includes(x.phase)&&x.rule==="concede_at_most_one");
 const prior=priorCollective(k);
 const intent=prior?.interpretation,topic=intent?.topics?.[0];
 const subject={defesa:"a organização defensiva",ataque:"a produção ofensiva",elenco:"o acompanhamento do elenco",resultado:"os resultados",mercado:"o planejamento do elenco",continuidade:"a continuidade do trabalho"}[topic];
 const follow=intent?.uncertain?null:intent?.relation==="possible_revision"?"O que motivou a revisão da sua posição anterior?":subject?("Diante do "+(k.gf>k.ga?"resultado positivo":k.gf<k.ga?"resultado negativo":"empate")+", "+(k.round%2?"como revê ":"o que pretende acompanhar sobre ")+subject+"?"):({critique:"O que mudou desde a sua avaliação crítica?",praise:"O que pretende manter após o reconhecimento anterior?",justification:"O contexto que apresentou na última coletiva ainda se aplica?",commitment:"Como pretende acompanhar o compromisso declarado?",promise:"Como pretende transformar a declaração em ações acompanháveis?",opinion:"O resultado recente mudou a sua avaliação?",intention:"Como avalia a continuidade da intenção declarada?"}[["commitment","promise","critique","praise","justification","opinion","intention"].find(t=>prior?.interpretation?.types?.includes(t))]);
 const question=t?(t.phase==="followup"?"A meta defensiva foi atingida no placar observado. O que pretende manter?":"A meta defensiva não foi atingida. Qual será a prioridade agora?"):(editorialCycle().questions[k.id]?.source==="qwen_prose"?editorialCycle().questions[k.id].text:follow||editorialContext(k)?.question||editorialCycle().questions[k.id]?.text||(k.gf>k.ga?"O que pretende manter depois da vitória?":k.gf<k.ga?"Qual será a prioridade após a derrota?":"Depois do empate, o que precisa ser priorizado?"));
 return {id:"question:"+k.id+":post",class:"continuous_question",match_id:k.id,title:question,text:(editorialCycle().questions[k.id]?.source==="qwen_prose"&&!t?"Pergunta redigida pelo Qwen · ficção. ":"")+(editorialContext(k)?.context||"Pauta editorial baseada na prévia; não presume lances.")+(prior?" Na coletiva anterior (R"+prior.round+"), você declarou: “"+prior.text+"”. A imprensa pede continuidade ou revisão da sua posição, sem presumir promessa.":""),date:k.date,batch:m.batch,round:k.round};
}
function laterResponse(m){
 const q=laterQuestion(m),r=nextResponses.find(x=>x.match===m.match_id);
 return q&&r?{id:"response:"+m.match_id+":post",class:"continuous_response",match_id:m.match_id,title:"Declaração do treinador após a R"+m.round,text:r.text,date:m.date,batch:m.batch,round:m.round,question:null}:null;
}
function laterEditorial(){
 return laterMatches().slice().reverse().flatMap(m=>[laterFact(m),laterResponse(m)||laterQuestion(m)].filter(Boolean));
}
function laterPressCard(item){
 if(!item)return "";
 const fact=item.class==="continuous_fact",route=(fact?"partidas/lote/":"coletiva/lote/")+item.batch;
 const content=badge(fact?"PRÉVIA OCR · NÃO APLICADA":item.class==="continuous_response"?"COLETIVA · FICÇÃO":"PAUTA EDITORIAL",fact?"analysis-tone":"proposal")+'<h2>'+text(item.title)+'</h2><p>'+text(item.text)+'</p><div class="source">'+date(item.date)+' · R'+item.round+'</div>'+link(fact?"Ver partida":"Ver coletiva",route,"secondary small");
 if(fact&&/^(?:[0-9]{3}|[1-9][0-9]{3,11})$/.test(item.batch)){
   return '<article class="panel feed-feature" data-event-id="'+text(item.id)+'"><a class="feed-img" href="#'+route+'" aria-label="Ver evidência da partida"><img loading="lazy" alt="Captura das estatísticas finais" src="/carreira-evidencias/'+item.batch+'/04_estatisticas"></a><div class="feed-content">'+content+'</div></article>';
 }
 return '<article class="panel news-card md-type" data-kind="press" data-event-id="'+text(item.id)+'">'+content+'</article>';
}
function continuousPanel(){
 const c=continuous(),latest=laterMatches().at(-1);
 return '<section class="panel"><div class="panel-title"><div><h2>Carreira contínua</h2><p class="card-subtitle">'+(latest?"Prévias posteriores à R16":"Aguardando a próxima partida com evidência.")+'</p></div>'+link("Importar / acompanhar","importacoes","secondary")+'</div>'+
 (latest?'<div class="r16-score">'+text(score(latest))+'</div><h3>'+text(latest.home)+' × '+text(latest.away)+'</h3><p>'+date(latest.date)+' · Rodada '+latest.round+' · '+(latest.venue==="away"?"Fora de casa":"Em casa")+' · '+latest.capture_count+'/6 capturas</p><div class="actions">'+link("Ver última partida",batchRoute(latest))+link(laterResponse(latest)?"Rever coletiva":"Coletiva",collectiveRoute(latest),"secondary")+'</div>':
 '<p>Nenhum placar ou data futura é presumido. A avaliação de pendências começa somente quando o próximo lote de capturas for aceito.</p>')+
 '<p class="footnote">'+c.matches.length+' nova(s) prévia(s), nenhuma aplicada.</p></section>';
}
const captureRoles=[["01_central","Central pré-jogo",true],["04_estatisticas","Estatísticas finais",true],["05_notas","Notas / MVP",true],["02_escalacao","Escalações",false],["03_plano","Plano de jogo",false],["06_classificacao","Classificação",false]];
let intakeNotice="",intakeBusy=false,queueTimer=null,queueWasRunning=false,queueNeedsRefresh=false,useQwen=false;
const capLabel=r=>captureRoles.find(x=>x[0]===r)?.[1]||r;
// Batch intake recognizes only the established canonical names, never timestamps.
function namedCapturePlan(files,occupied=[]){
 const roles=new Set(captureRoles.map(x=>x[0])),used=new Set(occupied),accepted=[],unmatched=[];
 for(const file of files){
  const m=/^([a-z0-9_]+)\.(png|jpe?g|webp)$/i.exec(file.name);
  const role=m?.[1]?.toLowerCase();
  if(!roles.has(role)||used.has(role)){unmatched.push(file.name);continue;}
  used.add(role);accepted.push({role,file});
 }
 return {accepted,unmatched};
}
function fillNamedCaptures(){
 const picker=$("#capture-bulk");
 if(!picker||intakeBusy||!picker.files?.length)return;
 if(typeof DataTransfer!=="function"){intakeMessage("Neste navegador, selecione as telas nos campos individuais.");return;}
 const occupied=captureRoles.filter(([r])=>$("#capture-"+r)?.files?.length).map(([r])=>r);
 const plan=namedCapturePlan(Array.from(picker.files),occupied);
 for(const {role,file} of plan.accepted){
  const dest=$("#capture-"+role);if(!dest)continue;
  try{const dt=new DataTransfer();dt.items.add(file);dest.files=dt.files;}
  catch{intakeMessage("Não foi possível preencher automaticamente. Confira os campos individuais.");return;}
 }
 picker.value="";
 intakeMessage(plan.accepted.length+" tela(s) identificada(s) pelo nome. Confira se são da mesma partida."+
  (plan.unmatched.length?" Não atribuídas (nome diferente ou duplicado): "+plan.unmatched.join(", ")+". Selecione-as nos campos individuais.":""));
}

function reviewInputs(b){
 return '<div class="review-core"><h3>Confirmar somente campos críticos</h3><p>Leia cada captura original. Se não conseguir confirmar, deixe o lote pendente.</p>'+b.required_review.map((f,i)=>{
  const id="core-"+i,help='<a href="/carreira-evidencias/'+text(b.id)+'/'+text(f.role)+'" target="_blank" rel="noopener">Abrir '+text(f.screen)+'</a>';
  const input=f.kind==="venue"?'<select id="'+id+'"><option value="">Selecione</option><option value="home">Em casa</option><option value="away">Fora de casa</option></select>':'<input id="'+id+'" type="'+(f.kind==="date"?"date":f.kind==="int"?"number":"text")+'" '+(f.kind==="int"?'min="0" max="999" step="1"':f.kind==="team"?'maxlength="80"':'')+'>';
  return '<div class="capture-field"><label for="'+id+'">'+text(f.label)+' · '+text(f.screen)+'</label>'+input+'<div class="small muted">'+help+' · '+text(f.reason)+(f.options?.length?' · Candidatos: '+text(f.options.map(v=>formatCandidate(v,"")).join(" | ")):'')+'</div></div>';
 }).join("")+'<label class="capture-check"><input id="core-confirmed" type="checkbox"> Conferi os valores nas capturas originais desta partida.</label><button id="confirm-core" class="btn" data-batch="'+text(b.id)+'">Guardar conferência no sandbox</button><p id="review-notice" class="small" role="status"></p></div>';
}
function importsView(){
 const c=continuous();
 const labels={preview:"PRÉVIA",blocked:"PENDÊNCIA",review:"REVISÃO VISUAL",queued:"NA FILA",waiting:"PRONTO PARA OCR"};
 const page=archivePage("imports",[...c.batches.filter(b=>b.status!=="preview"),...c.batches.filter(b=>b.status==="preview").reverse()]);
 const rows=page.rows.map(b=>'<article class="panel"><div class="panel-title"><h3>Lote '+text(b.id)+(b.round?" · Rodada "+b.round:"")+'</h3>'+badge(labels[b.status]||"AGUARDANDO",b.status==="preview"?"applied":"pending")+'</div><p>'+text(b.message||"")+'</p><p class="small muted">'+b.files.length+'/6 capturas'+(b.review_count!==undefined?" · "+b.review_count+" campos ambíguos":"")+'</p>'+
 (b.status==="review"?reviewInputs(b):"")+
 (b.status!=="preview"&&b.review_fields?.length?'<details><summary>Leituras complementares e originais</summary>'+b.review_fields.map(f=>'<div class="issue-item"><strong>'+text(f.role+' · '+f.label)+'</strong><p>'+text(f.reason||"Sem leitura coerente")+'</p><p class="small muted">'+text(f.options?.map(v=>formatCandidate(v,"")).join(" | ")||"Sem candidato")+'</p></div>').join("")+'</details>':"")+
 (b.status==="preview"?badge(cycleLabels[editorialCycle().matches.find(x=>x.batch===b.id)?.status]||"EDITORIAL PENDENTE","proposal")+link("Ver partida","partidas/lote/"+b.id,"secondary"):'<div class="r16-evidence">'+b.files.map(f=>'<div class="evidence"><a href="/carreira-evidencias/'+text(b.id)+'/'+text(f.role)+'" target="_blank" rel="noopener"><img loading="lazy" src="/carreira-evidencias/'+text(b.id)+'/'+text(f.role)+'" alt="'+text(capLabel(f.role))+'"></a><span>'+text(capLabel(f.role))+'</span></div>').join("")+'</div>')+'</article>').join("");
 const recent=laterMatches().at(-1);
 const pending=c.batches.filter(b=>!b.report_sha256&&!b.diagnostic_ready&&b.files.length<6&&b.status!=="preview"&&b.status!=="review");
 const enabled=data.integrity.mode==="lab_verified";
 return (recent&&!storySuspended?'<section class="panel beta-import-next"><div><h2>Última prévia aceita · R'+text(recent.round)+'</h2><p>'+text(recent.home)+' '+text(score(recent))+' '+text(recent.away)+'</p></div><div class="actions">'+link("Ver revisão",batchRoute(recent),"secondary")+(laterResponse(recent)?continueCareerLink():link("Responder coletiva",collectiveRoute(recent)))+'</div></section>':"")+'<div class="two-col"><div class="stack"><section class="panel"><h2>Guardar capturas de uma partida</h2><p>Selecione as telas da mesma partida que você jogou naturalmente. Guarde os lotes em ordem cronológica; não é preciso refazer jogos.</p>'+
 (enabled?'<label for="capture-target">Destino</label><select id="capture-target"><option value="">Novo lote</option>'+pending.map(b=>'<option value="'+text(b.id)+'">Completar lote '+text(b.id)+' ('+b.files.length+'/6)</option>').join("")+'</select><div class="capture-field"><label for="capture-bulk">Selecionar capturas em lote (nomes padrão MLU)</label><input id="capture-bulk" type="file" multiple accept=".png,.jpg,.jpeg,.webp"><p class="small muted">Nomes de captura desconhecidos são atribuídos manualmente abaixo.</p></div><div class="capture-grid">'+captureRoles.map(([r,label,required])=>'<div class="capture-field"><label for="capture-'+r+'">'+text(label)+(required?' <span class="small muted">· essencial</span>':' <span class="small muted">· opcional</span>')+'</label><input type="file" id="capture-'+r+'" accept=".png,.jpg,.jpeg,.webp,image/png,image/jpeg,image/webp"></div>').join("")+'</div><label class="capture-check"><input id="qwen-import" type="checkbox" '+(useQwen?"checked":"")+'> Usar Qwen3:8b nas prévias aceitas</label><p class="small muted">Desligado ao abrir. Ative somente se quiser usar o modelo: uma tentativa por partida, sem retry. Sem Qwen, o editorial local encerra a partida sem chamada posterior. Não reprocessa R16.</p><div class="actions"><button id="save-process" class="btn" '+(intakeBusy?"disabled":"")+'>Guardar e processar fila</button><button id="save-captures" class="btn secondary" '+(intakeBusy?"disabled":"")+'>Guardar capturas</button></div>':'<p class="small muted">A captura só pode ser guardada na instalação do laboratório local.</p>')+
 '<p id="intake-notice" class="small" role="status">'+text(intakeNotice)+'</p><p class="footnote">Os arquivos são preservados no sandbox; as três telas essenciais liberam o OCR. Sem elas, o lote pode ficar aguardando. Nenhum dado ausente é inventado.</p></section><section class="panel"><div class="panel-title"><h2>Fila de importação</h2>'+badge(c.batches.length+' lote(s)',"analysis-tone")+'</div><p class="small muted">Próximo lote: '+text(c.next_batch)+' · pausa quando falta evidência ou há revisão crítica.</p><div id="queue-status" role="status">Consultando processamento…</div><div class="actions"><button id="process-captures" class="btn" '+(!enabled||intakeBusy?"disabled":"")+'>Processar fila</button><button id="refresh-ocr" class="btn secondary">Atualizar evidências</button></div><p class="footnote">OCR local e editorial sob solicitação. Atualizar a página não executa OCR nem Ollama.</p></section>'+rows+archiveNav("imports",page)+'</div><div class="stack">'+cyclePanel()+targetCard()+officialIndicators()+'</div></div>';
}
async function importPost(path,body,mime="application/json"){
 const r=await fetch("/api/importacao/"+path,{method:"POST",credentials:"same-origin",headers:{"Content-Type":mime,"X-MLU-Import":"1"},body:mime==="application/json"?JSON.stringify(body):body});
 const result=await r.json();
 if(!r.ok)throw Error(result.error||"Operação bloqueada.");
 return result;
}
function intakeMessage(msg){intakeNotice=msg;const el=$("#intake-notice");if(el)el.textContent=msg;const review=$("#review-notice");if(review)review.textContent=msg;}
function importControls(disabled){for(const id of ["save-captures","save-process","process-captures","confirm-core"]){const el=$("#"+id);if(el)el.disabled=disabled||data?.integrity?.mode!=="lab_verified";}}
async function saveCaptures(process){
 if(intakeBusy)return;
 const inputs=captureRoles.map(([role])=>({role,file:$("#capture-"+role)?.files?.[0]})).filter(x=>x.file);
 if(!inputs.length){intakeMessage("Selecione pelo menos uma captura.");return;}
 if(inputs.some(x=>x.file.size>16000000)){intakeMessage("Cada captura deve ter até 16 MB.");return;}
 const headerBytes=new TextEncoder().encode(JSON.stringify({target:$("#capture-target")?.value||null,files:inputs.map(x=>({role:x.role,size:x.file.size}))}));
 const prefix=new Uint8Array(4);new DataView(prefix.buffer).setUint32(0,headerBytes.length);
 intakeBusy=true;importControls(true);intakeMessage("Guardando capturas no sandbox…");
 try{
  const r=await importPost("capturas",new Blob([prefix,headerBytes,...inputs.map(x=>x.file)]),"application/octet-stream");
  intakeMessage("Lote "+r.batch+": "+r.count+"/6 capturas "+(r.already?"já guardadas.":"guardadas."));
  if(process){try{await importPost("processar",{qwen:useQwen});queueWasRunning=true;intakeMessage(intakeNotice+" OCR solicitado.");}catch(err){intakeMessage(intakeNotice+" Fila: "+err.message);}}
  intakeBusy=false;await loadView(false);
 }catch(err){intakeMessage(err.message);}
 finally{intakeBusy=false;importControls(false);}
}
async function processCaptures(){
 if(intakeBusy)return;intakeBusy=true;importControls(true);
 try{await importPost("processar",{qwen:useQwen});queueWasRunning=true;intakeMessage("Processamento local solicitado.");await refreshQueue();}catch(err){intakeMessage(err.message);}
 finally{intakeBusy=false;importControls(false);}
}
async function confirmCore(batch){
 if(intakeBusy)return;
 const row=continuous().batches.find(x=>x.id===batch&&x.status==="review");
 if(!row||!$("#core-confirmed")?.checked){intakeMessage("Confira e marque a confirmação de leitura visual.");return;}
 const values=Object.fromEntries(row.required_review.map((r,i)=>[r.id,$("#core-"+i)?.value?.trim()||""]));
 if(Object.values(values).some(v=>v==="")){intakeMessage("Preencha todos os campos solicitados ou deixe o lote pendente.");return;}
 intakeBusy=true;importControls(true);
 try{const r=await importPost("revisao",{batch,report_sha256:row.review_source_sha256,confirmed:true,values,qwen:useQwen});queueWasRunning=!!r.editorial?.running;intakeMessage("Conferência guardada. Diagnóstico original intacto."+(r.editorial?.pending?" Editorial pendente: use Processar fila.":""));intakeBusy=false;await loadView(false);}
 catch(err){intakeMessage(err.message);}
 finally{intakeBusy=false;importControls(false);}
}
async function refreshQueue(){
 if(route!=="importacoes")return;
 if(queueTimer!==null&&typeof clearTimeout==="function")clearTimeout(queueTimer);
 try{
  const r=await fetch("/api/importacao/status",{cache:"no-store"});const b=await r.json();
  if(route!=="importacoes")return;
  if(!r.ok)throw Error(b.error||"Fila indisponível");
  const el=$("#queue-status");if(el)el.innerHTML='<p>'+text(b.external_lock?"Outra importação está ativa ou foi interrompida. Aguarde ou confira o processo anterior; não apague capturas nem o bloqueio enquanto houver processamento.":b.running?"OCR / editorial em execução…":b.exit_code===null?"Nenhum processamento em execução.":b.exit_code===0?"Fila processada / aguardando novas evidências.":"Fila interrompida: as capturas continuam guardadas. Confira o lote e o log; use VALIDAR_CENTRAL.cmd se houver falha no ambiente.")+'</p>'+(b.tail?'<details><summary>Log local</summary><pre class="queue-log">'+text(b.tail)+'</pre></details>':"");
  const was=queueWasRunning;queueWasRunning=!!b.running;
  if(was&&!b.running)queueNeedsRefresh=true;
  if(queueNeedsRefresh&&!b.running&&!intakeBusy&&!captureRoles.some(([r])=>$("#capture-"+r)?.files?.length)&&!$("#core-confirmed")){queueNeedsRefresh=false;await loadView(false);return;}
 }catch(err){const el=$("#queue-status");if(el)el.textContent=err.message;}
 if(typeof setTimeout==="function"&&route==="importacoes")queueTimer=setTimeout(refreshQueue,2500);
}
function laterMatchView(m){
 const p=m.diagnostic,ctx=p.context,files=m.files;
 const group=fields=>fields.map(f=>'<div class="issue-item"><strong>'+text(f.label)+'</strong><p>'+text(f.reason||"Leitura ambígua")+'</p><p class="small muted">'+text(f.role)+" · "+text(formatCandidate(f.value,f.kind))+'</p></div>').join("");
 return '<section class="panel screen-hero">'+badge(p.visual_review?"PRÉVIA REVISADA · NÃO APLICADA":"PRÉVIA OCR · NÃO APLICADA","pending")+'<h2>'+text(m.home)+' × '+text(m.away)+'</h2><div class="r16-score">'+text(score(m))+'</div><p>'+date(m.date)+' · R'+m.round+' · '+text(ctx.kickoff||"Horário sem leitura")+' · '+(m.venue==="away"?"Fora de casa":"Em casa")+'</p><div class="actions">'+link("Coletiva",collectiveRoute(m))+link("Importações","importacoes","secondary")+'</div></section><div class="two-col"><div class="stack"><section class="panel"><h2>Estatísticas candidatas</h2><div class="table-wrap"><table><thead><tr><th>'+text(m.home)+'</th><th>Estatística</th><th>'+text(m.away)+'</th></tr></thead><tbody>'+p.stats.map(r=>'<tr><td>'+text(Array.isArray(r.home)?r.home.join(" / "):r.home)+'</td><td>'+text(r.label)+'</td><td>'+text(Array.isArray(r.away)?r.away.join(" / "):r.away)+'</td></tr>').join("")+'</tbody></table></div></section><section class="panel"><h2>Ressalvas e campos ambíguos ('+p.review_fields.length+')</h2>'+(p.review_fields.length?'<details><summary>Ver campos</summary>'+group(p.review_fields)+'</details>':'<p>Nenhum campo listado para revisão.</p>')+'</section><section class="panel"><h2>Recuperações numéricas</h2>'+(p.recovered_fields.filter(f=>f.recovery).length?p.recovered_fields.filter(f=>f.recovery).map(f=>'<div class="issue-item"><strong>'+text(f.label)+' · '+text(formatCandidate(f.value,f.kind))+'</strong><p class="small muted">'+text(f.recovery.source)+' · '+text(rawText(f.recovery.raw))+'</p></div>').join(""):'<p>Nenhuma recuperação numérica adicional.</p>')+'</section><section class="panel"><h2>Informações ausentes</h2>'+Object.keys(p.missing_fields).map(k=>'<div class="recovered-row"><span>'+text(k)+'</span><code>null</code></div>').join("")+'</section></div><div class="stack"><section class="panel"><h2>Capturas originais ('+files.length+'/6)</h2><div class="r16-evidence">'+files.map(f=>'<div class="evidence"><a href="/carreira-evidencias/'+text(m.batch)+'/'+text(f.role)+'" target="_blank" rel="noopener"><img loading="lazy" alt="'+text(f.role)+'" src="/carreira-evidencias/'+text(m.batch)+'/'+text(f.role)+'"></a><span>'+text(f.role)+'</span></div>').join("")+'</div><p class="hash">SHA-256: '+text(m.report_sha256)+'</p></section>'+officialIndicators()+'</div></div>';
}
function laterCollectiveView(m){
 if(storySuspended)return narrativeBlocked();
 const q=laterQuestion(m),r=laterResponse(m);
 return '<section class="panel screen-hero md-type" data-kind="press">'+badge("COLETIVA FICTÍCIA · R"+m.round,"proposal")+'<h2>'+text(m.home)+' '+text(score(m))+' '+text(m.away)+'</h2><p>Declaração narrativa, sem efeito oficial.</p></section><section class="panel"><h2>'+text(q?.title||"Pauta indisponível")+'</h2><p class="small muted">'+text(q?.text||"")+(r?" · Pauta atual; a resposta anterior permanece registrada.":"")+'</p><label for="next-answer">Resposta do treinador</label><textarea id="next-answer" rows="4" maxlength="1000" data-match="'+text(m.match_id)+'">'+text(nextDrafts[m.match_id]??r?.text??"")+'</textarea><div class="actions"><button id="publish-next" class="btn" data-batch="'+text(m.batch)+'" '+(!String(nextDrafts[m.match_id]??r?.text??"").trim()||filePending?"disabled":"")+'>Publicar no sandbox</button>'+(r?'<button id="withdraw-next" class="btn secondary" data-batch="'+text(m.batch)+'">Retirar publicação</button>':"")+'</div>'+(r?'<div class="draft-preview published"><strong>Declaração publicada</strong><p>'+text(r.text)+'</p></div>':"")+'<p class="small muted">'+text(fileNotice||storyNotice)+'</p>'+'<div class="actions beta-next">'+(r?continueCareerLink():"")+link("Ver imprensa","imprensa","secondary")+'</div></section>';
}
function commitmentProgress(e){
 return globalThis.MLUMatchday?.commitment(e)||(e?.commitment?'<p class="small muted">'+e.commitment.results.length+'/'+e.commitment.window+' resultados observados.</p>':"");
}
function publicStatements(matches=storyMatches){
 const empty={delta:{},feed:[]};
 if(storySuspended||!globalThis.MLUMatchday?.statementImpact)return empty;
 const responses=[...(session.response?[{match:data.factual.pending_match.match_id,text:session.response.text}]:[]),r16Response,...nextResponses].filter(Boolean);
 const out=globalThis.MLUMatchday.statementImpact(matches,responses);
 return {...out,feed:out.feed.map(x=>({...x,batch:laterMatches().find(m=>m.match_id===x.match_id)?.batch}))};
}
function narrativeIndicators(){
 if(storySuspended||!storyModel?.consequences)return "";
 const c=storyModel.consequences,board=c.board;
 const prev=storyMatches.slice(0,-1),ids=new Set(prev.map(m=>m.id));
 const prior=prev.length?storyEngine.clubConsequences(prev,storyModel.log.filter(x=>ids.has(x.matchId))).delta:null;
 const merge=(a,...parts)=>Object.fromEntries(Object.entries(a).map(([k,v])=>[k,Math.round(Math.max(-.75,Math.min(.75,v+parts.reduce((sum,b)=>sum+(b?.[k]||0),0)))*100)/100]));
 const current=merge(c.delta,handoffData().delta,handoffData().relationshipDelta,publicStatements().delta),previous=prior?merge(prior,handoffData().previousDelta,handoffData().previousRelationshipDelta,publicStatements(prev).delta):null;
 const rendered=globalThis.MLUMatchday?.indicators(data.factual.indicators,current,previous)||data.factual.indicators.map(v=>'<p>'+text(v.label)+' · '+num(current[v.id]||0,2)+'</p>').join("");
 return '<section class="panel indicator-panel"><div class="panel-title"><h2>Impacto narrativo</h2>'+badge("SIMULAÇÃO · NÃO OFICIAL","proposal")+'</div><p class="card-subtitle">Barra: projeção −5 a +5. Tendência desde a última evidência; Δ em relação à Revisão 4.</p>'+rendered+
 (board?.status==="active"?'<div class="issue-item md-type" data-kind="board"><strong>Diretoria fictícia · acompanhamento ativo</strong><p>Aguardando meta cumprida ou perda de relevância em 14 dias da carreira.</p>'+link("Ver bastidores","bastidores","secondary small")+'</div>':"")+
 '<p class="footnote">Delta limitado a ±0,75 por dimensão; meia-vida de 10 dias (diretoria: 7 para pressão adicional). Inclui avaliação de compromissos explícitos, escolhas construtivas por interlocutor e declarações públicas inequívocas (meia-vida de 21 dias para relações e declarações). Respostas livres não recebem julgamento automático de sentimento. Opinião simulada.</p></section>';
}
function storySummary(){
 const e=storyModel?.active?.[0],reaction=storyReactions()[0];
 return '<section class="panel narrative-card"><div class="panel-title"><h3>Bastidores</h3>'+badge("FICÇÃO · SANDBOX","proposal")+'</div>'+
 (storySuspended?'<p class="amber">'+text(storyNotice)+'</p>':e?'<div class="story-summary"><span class="small muted">'+text(e.audience)+' · '+text(narrativeStatus(e))+'</span><h3>'+text(e.title)+'</h3><p>'+text(e.status==="open"&&e.cycle>1?"Pauta retomada. Uma nova decisão está disponível.":e.decision?e.decision.target:e.intro)+'</p>'+commitmentProgress(e)+'</div>':'<p class="muted">Nenhum acontecimento exige atenção agora.</p>')+
 (reaction?'<div class="story-reaction-mini"><span class="small muted">Última repercussão fictícia</span><strong>'+text(reaction.title)+'</strong></div>':"")+
 link(e?"Ver acontecimento":"Consultar bastidores","bastidores","secondary small")+'<p class="small muted">Memória: '+text(memoryState())+'</p>'+(fileNotice?'<p class="small muted">'+text(fileNotice)+'</p>':"")+'</section>';
}
function storyEventCard(e){
 const severity=Math.max(0,Math.min(3,e.severity));
 return '<article class="panel story-event md-type" data-kind="'+(globalThis.MLUMatchday?.kind(e)||"backstage")+'" data-story-id="'+text(e.id)+'"><div class="panel-title"><div><div class="story-audience">'+text(e.audience)+'</div><h2>'+text(e.title)+'</h2></div>'+badge(narrativeStatus(e),e.status==="monitoring"?"analysis-tone":e.status==="resolved"?"applied":"pending")+'</div>'+
 '<p>'+text(e.intro)+'</p><div class="story-context"><strong>Base observada</strong>'+e.context.map(x=>'<p>'+text(x)+'</p>').join("")+'<span class="small muted">Fonte de contexto; a situação e o diálogo são ficção.</span><div class="actions">'+storyMatches.filter(m=>e.sourceRefs.includes(m.source)).map(m=>link("Ver R"+m.round,laterMatches().find(x=>x.match_id===m.id)?batchRoute(laterMatches().find(x=>x.match_id===m.id)):"partidas/r"+m.round,"secondary small")).join("")+'</div></div>'+
 '<div class="story-priority"><div><span class="small muted">Prioridade narrativa</span><strong>'+num(severity,2)+' / 3</strong><div class="priority-track"><span data-width="'+(severity/3*100)+'"></span></div></div><div><span class="small muted">Meia-vida</span><strong>'+e.halfLife+' dias</strong></div><div><span class="small muted">Desde</span><strong>'+date(e.createdDate)+'</strong></div></div>'+
 (e.status==="open"?'<h3>Decisão do treinador</h3><div class="story-choices">'+e.choices.map(c=>'<button class="story-choice" type="button" data-story-event="'+text(e.id)+'" data-story-choice="'+text(c.id)+'"><strong>'+text(c.label)+'</strong><span>'+text(c.detail)+'</span><small>'+text(c.target)+'</small></button>').join("")+'</div>':
 e.decision?'<div class="story-decision"><strong>'+text(e.decision.label)+'</strong><p>'+text(e.decision.detail)+'</p><span class="small muted">Acompanhamento: '+text(e.decision.target)+'</span>'+commitmentProgress(e)+'</div>':'')+
 (e.status==="monitoring"?'<p class="callout">Aguardando nova partida com evidência. A passagem de tempo do PC não resolve esta pauta.</p>':'')+
 '<p class="footnote">Apenas consequências narrativas. Não há alteração de elenco, tática ou indicadores do jogo.</p></article>';
}
function storyMemoryCard(){
 const recovered=legacyRaw!==null&&!storyPersist&&!storySuspended&&!memoryRaw&&!storyJournal?.decisions.length&&memoryEngine.legacy(legacyRaw,storyMatches,storyEngine,storyCareer());
 return '<section class="panel memory-panel"><div class="panel-title"><h2>Memória narrativa</h2>'+badge(memoryState(),storySuspended||memoryConflict||memoryDirty||fileConflict||filePending?"pending":storyPersist?"applied":"neutral")+'</div>'+
 '<p class="card-subtitle">'+(fileActive?"O diário no PC sobrevive ao F5 e ao fechamento do navegador.":"Ative a memória para continuar as escolhas e coletivas em outra sessão.")+'</p>'+
 '<div class="memory-counts"><div><strong>'+((storyJournal?.decisions||[]).length)+'</strong><span>Decisões</span></div><div><strong>'+(Number(!!session.response)+Number(!!r16Response)+nextResponses.length)+'</strong><span>Coletivas</span></div><div><strong>'+Number(!!session.plan)+'</strong><span>Plano</span></div></div>'+
 '<div class="actions">'+(fileActive?'<button type="button" id="verify-file-memory" class="btn secondary" '+(filePending||fileConflict||storySuspended?"disabled":"")+'>Verificar memória salva</button><button type="button" id="disable-file-memory" class="btn secondary small" '+(filePending||fileConflict||storySuspended?"disabled":"")+'>Desativar diário</button>':'<button type="button" id="file-memory" class="btn" '+(!fileAvailable||filePending||fileConflict||storySuspended?"disabled":"")+'>Guardar narrativa no sandbox</button>')+
 (!fileActive&&fileRevision===null?'<button type="button" id="story-memory" class="btn secondary small" '+(storySuspended||memoryConflict?"disabled":"")+'>'+(storyPersist?"Desativar memória do navegador":"Guardar somente no navegador")+'</button>':"")+
 (fileActive&&memoryDirty&&!fileConflict&&!filePending&&!storySuspended?'<button id="retry-file-memory" type="button" class="btn secondary">Tentar guardar novamente</button>':"")+
 (recovered?'<button type="button" id="legacy-memory" class="btn secondary small">Recuperar escolhas do Bloco C anterior</button>':"")+'</div>'+
 ((storySuspended||memoryConflict||storyPersist||fileActive)?'<div class="memory-reset">'+(discardArmed?'<p class="amber">Apagar apenas a memória narrativa V2 e as escolhas desta aba? Não altera a revisão oficial.</p><div class="actions"><button id="discard-memory" type="button" class="btn red small">Confirmar exclusão</button><button id="cancel-discard" type="button" class="btn secondary small">Cancelar</button></div>':'<button id="discard-memory" type="button" class="btn secondary small" '+(memoryConflict||fileConflict||filePending?"disabled":"")+'>Apagar diário narrativo V2</button>')+'</div>':"")+
 '<p class="footnote">O diário opcional salva apenas narrativa em mlu_sandbox_narrativa. OCR, indicadores, revisão oficial e rascunhos não são gravados.</p>'+(fileNotice?'<p class="session-notice" role="status">'+text(fileNotice)+'</p>':"")+(storyNotice?'<p class="session-notice" role="status">'+text(storyNotice)+'</p>':'')+'</section>';
}
function r16CollectiveView(){
 if(storySuspended)return narrativeBlocked();
 const m=r16Match(),q=r16Question();if(!m||!q)return '<div class="panel"><h2>Coletiva indisponível</h2><p>Não há placar em prévia OCR coerente.</p>'+link("Revisar diagnóstico","partidas/r16")+'</div>';
 const options=["Vamos priorizar a organização da equipe e trabalhar para melhorar no próximo jogo.","Quero valorizar o trabalho coletivo e manter a concentração.","Vamos avaliar o desempenho com calma antes de tomar decisões."];
 return '<section class="panel screen-hero md-type" data-kind="press">'+badge("COLETIVA FICTÍCIA · R16","proposal")+'<h2>'+text(m.home)+' '+m.homeGoals+' – '+m.awayGoals+' '+text(m.away)+'</h2><p>'+text(storyEngine.origin(m))+'</p></section><div class="two-col"><div class="stack"><section class="panel"><h2>'+text(q.title)+'</h2><p class="card-subtitle">Escolha uma declaração ou escreva uma resposta. A pauta e a publicação são ficção.</p><div class="story-choices">'+options.map((t,i)=>'<button class="story-choice" data-r16-statement="'+i+'" type="button">'+text(t)+'</button>').join("")+'</div><label for="r16-answer" class="small muted">Resposta opcional</label><textarea id="r16-answer" maxlength="1000" placeholder="Sua resposta…">'+text(r16Draft)+'</textarea><div class="actions"><button type="button" id="publish-r16" class="btn" '+(!r16Draft.trim()?"disabled":"")+'>Publicar na narrativa</button></div><p class="small muted">'+(storyPersist?"Memória ativa: "+memoryState()+".":"A declaração fica somente nesta aba.")+' '+link("Memória narrativa","bastidores","secondary small")+'</p>'+
 (r16ResponseItem()?'<div class="draft-preview published"><strong>Declaração fictícia na narrativa</strong><p>'+text(r16Response.text)+'</p>'+link("Ver imprensa","imprensa","secondary")+' <button id="withdraw-r16" class="btn secondary small" type="button">Retirar do feed</button></div>':'')+
 '</section>'+storySummary()+'</div>'+officialIndicators()+'</div><div class="return-row actions">'+(r16ResponseItem()?continueCareerLink():"")+link("Voltar à Central","central","secondary")+'</div>';
}
function responseItem(){
 if(!session.response)return null;
 const r=data.factual.pending_match;
 return {id:data.flow.response_id,class:"session_response",title:"Fábio Matias responde após o empate",
   text:session.response.text,question:data.editorial.items.find(x=>x.id===data.flow.question_id).title,
   date:r.date,match_id:r.match_id,source_refs:[data.flow.question_id],session_only:true};
}
function planItem(){
 if(!session.plan)return null;
 const n=data.factual.next_match;
 return {id:data.flow.plan_id,class:"session_plan",title:"Plano de jogo para enfrentar "+n.home,
   text:session.plan.label,note:session.plan.note,date:n.date,match_id:n.match_id,source_refs:[n.source_ref],session_only:true};
}
const handoffData=()=>data?.handoff||{cases:[],feed:[],availability:[],windows:[]};
let handoffBusy=false,handoffMessage="",handoffDrafts={};
const handoffInput=c=>"handoff-answer-"+c.replace(":","-");
function boardObjectives(){
 const o=handoffData().objectives;if(!o)return "";
 const trend=o.confidence>o.previous?"em melhora":o.confidence<o.previous?"em queda":"estável";
 return '<section class="panel"><div class="panel-title"><h2>Avaliação da diretoria</h2>'+badge("SIMULAÇÃO","proposal")+'</div><h3>'+text(o.pressure)+' · '+text(trend)+'</h3><p class="small">Sinal narrativo '+num(o.confidence,2)+' (limite ±0,30); não modifica os indicadores oficiais.</p><p>'+text(o.official)+'</p>'+o.goals.map(g=>'<div class="issue-item"><strong>'+text(g.name)+'</strong><p>'+text(g.detail)+'</p></div>').join("")+'<p class="footnote">Recorte de até cinco resultados observados, incluindo prévias não aplicadas. Não pressupõe metas de título, acesso ou orçamento global.</p></section>';
}
function expectationTracker(t,compact){
 const cycles=t.expectation_cycles;
 if(!cycles)return "";
 const c=cycles.current,last=cycles.latest_completed;
 const outcome=n=>n>0?"Acima da referência":n<0?"Abaixo da referência":"Na referência";
 const summary=x=>'<strong>'+text(x.competition)+' · '+text(x.year)+'</strong><p>'+text(x.wins)+' vitória(s) em '+text(x.played)+'/5 resultados observados · Diretoria '+text(x.board_target)+' · Torcida '+text(x.fan_target)+'</p>';
 const verdict=x=>'<p class="small">Diretoria: '+text(outcome(x.board_outcome))+' · Torcida: '+text(outcome(x.fan_outcome))+'</p>';
 const progress=c?'<div class="issue-item"><small>Expectativa acompanhada desde '+date(c.start)+'</small>'+summary(c)+'<meter min="0" max="5" value="'+text(c.played)+'" aria-label="Resultados observados"></meter><p class="small muted">Referência fixada antes do primeiro placar · '+text(c.basis)+' resultado(s) anteriores'+(c.prior_year_basis?' ('+text(c.prior_year_basis)+' de anos anteriores)':'')+'.</p></div>':"";
 const previous=last?'<div class="issue-item"><small>Última avaliação da competição · '+date(last.end)+'</small>'+summary(last)+verdict(last)+'</div>':"";
 const history=!compact&&cycles.history.length?'<details><summary>Memória de expectativas ('+cycles.history.length+')</summary>'+cycles.history.slice().reverse().map(x=>'<div class="issue-item"><small>'+date(x.start)+(x.end?' – '+date(x.end):' · ano anterior, incompleto')+'</small>'+summary(x)+(x.status==="completed"?verdict(x):'<p>Sem avaliação: recorte incompleto, não é compromisso descumprido.</p>')+'</div>').join("")+'</details>':"";
 const others=!compact?cycles.open.filter(x=>x.id!==c?.id).map(x=>'<div class="issue-item"><small>Acompanhamento de outra competição</small>'+summary(x)+'</div>').join(""):"";
 if(!progress&&!previous&&!history&&!others)return "";
 return '<div class="trajectory-expectation">'+progress+previous+others+history+'<p class="footnote">Expectativas editoriais simuladas, não são objetivos oficiais, promessas ou classificação.</p></div>';
}
function trajectoryPanel(compact=false){
 const t=handoffData().trajectory;if(!t)return "";
 return '<section class="panel trajectory-panel"><div class="panel-title"><h2>Trajetória da carreira</h2>'+badge("SIMULAÇÃO","proposal")+'</div><strong>'+text(t.institution.club)+' · '+text(t.institution.manager)+'</strong><p class="small muted">Ano observado: '+text(t.year)+' · '+text(t.competition||"Competição não confirmada")+'</p>'+
 '<div class="trajectory-state"><div><small>Diretoria</small><strong>'+text(t.board)+'</strong></div><div><small>Torcida</small><strong>'+text(t.fans)+'</strong></div></div>'+
 (t.expectation_cycles?.current||t.expectation_cycles?.latest_completed?"":t.target===null?'<p>Sem amostra suficiente da competição para calibrar expectativas.</p>':'<p>Referência de vitórias em cinco resultados: <strong>Diretoria '+t.target+' · Torcida '+t.fan_target+'</strong></p><p class="small muted">'+t.target_basis+' resultado(s) anterior(es) da competição. '+text(t.target_note)+'</p>')+
 expectationTracker(t,compact)+(t.pressure?'<p class="callout">Cobrança acompanhada desde '+date(t.pressure.since)+'. Não é decisão oficial sobre o cargo.</p>':'')+
 (compact?((t.archive.length?'<div class="trajectory-milestone"><small>Último marco · '+date(t.archive.at(-1).date)+'</small><strong>'+text(t.archive.at(-1).title)+'</strong></div>':"")+link("Ver trajetória e memória","bastidores","secondary small")):(t.institution.leaders.length?'<p class="small muted">'+t.institution.leaders.map(a=>text(a.role+": "+a.name)).join(" · ")+' · papéis estabelecidos na carreira; diálogos simulados.</p>':'')+'<details><summary>Campanhas por competição e ano</summary>'+ (t.samples.length?t.samples.slice().reverse().map(x=>'<div class="issue-item"><strong>'+text(x.competition)+' · '+text(x.year)+'</strong><p>'+x.games+' resultados disponíveis · '+x.wins+' V / '+x.draws+' E / '+x.losses+' D</p></div>').join(""):'<p>Sem competições vinculadas.</p>')+'<p class="small muted">'+t.unknown+' resultado(s) sem competição confirmada. Não é tabela oficial.</p></details><details><summary>Memória histórica ('+t.archive.length+')</summary>'+(t.archive.length?t.archive.slice().reverse().map(x=>'<div class="issue-item"><small>'+date(x.date)+'</small><h3>'+text(x.title)+'</h3><p>'+text(x.text)+'</p></div>').join(""):'<p>Nenhum marco atingido nos registros disponíveis.</p>')+'</details>')+'</section>';
}
function relationshipPanel(compact=false){
 const h=handoffData(),r=h.reputation;if(!r)return "";
 const trend=v=>v>0?"em alta":v<0?"em queda":"estável";
 const signed=v=>(v>0?"+":"")+num(v,2);
 const people=(h.relationships||[]).filter(x=>x.interactions||(h.cases||[]).some(c=>c.actor?.id===x.id));
 return '<section class="panel relationship-panel"><div class="panel-title"><h2>Reputação e relações</h2>'+badge("SIMULAÇÃO","proposal")+'</div>'+
 '<div class="reputation-summary"><strong>'+text(r.standing)+'</strong><span>'+signed(r.score)+' / 5 · '+trend(r.trend)+'</span><meter min="-5" max="5" value="'+text(r.score)+'" aria-label="Reputação simulada"></meter><small>'+r.fulfilled+' de '+r.evaluated+' compromissos avaliados cumpridos</small></div>'+
 '<p class="footnote">Projeção a partir dos resultados disponíveis e escolhas explícitas. Não é sentimento real, indicador oficial ou previsão de emprego.</p>'+
 (compact?link("Ver relações e conversas","bastidores","secondary small"):people.length?'<details><summary>Interlocutores e memória individual ('+people.length+')</summary><div class="relationship-list">'+people.map(a=>'<div class="issue-item"><strong>'+text(a.name)+'</strong><small>'+text(a.role)+(a.established?' · pessoa estabelecida na carreira; diálogo simulado':' · interlocutor simulado')+'</small><p>'+text(a.style)+'</p><p>'+text(a.standing)+' · '+signed(a.score)+' / 2 · '+trend(a.trend)+'</p><small>'+a.interactions+' registro(s) de interação ou avaliação'+(a.last?' · '+date(a.last):'')+'</small></div>').join("")+'</div></details>':'<p class="muted">As relações surgem conforme as conversas e decisões da carreira.</p>')+'</section>';
}
function handoffCases(){
 const h=handoffData(), cases=h.cases,disabled=handoffBusy||data.integrity.mode!=="lab_verified";
 return '<section class="panel"><h2>Acompanhamento do treinador</h2><p>Conversas simuladas geradas a partir de registros da carreira. Escolhas e respostas persistem no sandbox.</p>'+
 (h.error?'<p class="callout">'+text(h.error)+'</p>':cases.length?cases.map(c=>'<div class="issue-item"><span class="small muted">'+text(c.audience)+'</span>'+(c.actor?'<div class="conversation-speaker"><strong>'+text(c.actor.name)+'</strong><small>'+text(c.actor.role)+(c.actor.established?' · pessoa estabelecida na carreira; diálogo simulado':' · interlocutor simulado')+'</small></div>':'')+'<h3>'+text(c.title)+'</h3><p>'+text(c.detail)+'</p>'+(c.editorial_source==='qwen_prose'?'<small>Redação Qwen · diálogo simulado</small>':'')+
 (c.context?'<p class="small muted">'+text(c.context)+'</p>':'')+(c.personality?'<p class="small">'+text(c.personality)+'</p>':'')+
 (c.severity!==undefined?'<p class="small muted">Gravidade '+num(c.severity,2)+' / 3 · meia-vida '+c.half_life+' dias</p>':'')+
 (c.status==="open"?(c.question?'<p>'+text(c.question)+'</p>':'')+'<label for="'+text(handoffInput(c.id))+'">Resposta do treinador (opcional com uma escolha; obrigatória na resposta livre).'+(c.kind==="dialogue"&&!c.parent?" A meta explícita de vencer uma das próximas duas partidas pode ser acompanhada automaticamente.":" Nesta conversa não se cria uma nova meta automática.")+'</label><textarea id="'+text(handoffInput(c.id))+'" data-handoff-answer="'+text(c.id)+'" maxlength="1000" rows="3">'+text(handoffDrafts[c.id]||"")+'</textarea><div class="story-choices">'+Object.entries(c.choices).map(([k,v])=>'<button class="story-choice" data-handoff-case="'+text(c.id)+'" data-handoff-choice="'+text(k)+'" '+(disabled?"disabled":"")+'>'+text(v)+'</button>').join("")+'</div>':'<p>'+badge(c.status==="monitoring"?"EM ACOMPANHAMENTO":"SEM PAUTA ATUAL","analysis-tone")+' '+text(c.decision)+'</p>'+(c.answer?'<blockquote>'+text(c.answer)+'</blockquote>':'')+(c.progress?'<p>'+text(c.progress)+'</p>':''))+'</div>').join(""):'<p>Nenhuma nova decisão complementar necessária.</p>')+
 '<p role="status" id="handoff-status">'+text(handoffMessage)+'</p></section>';
}
function preparationView(){
 const h=handoffData(),c=calendarData(),n=c.next;
 return '<div class="two-col"><div class="stack"><section class="panel"><h2>Preparação da próxima partida</h2>'+
 (n?'<div class="next-name">'+text(n.opponent)+'</div><p>'+date(n.date)+' · '+text(venueLabels[n.venue]||"Mando a conferir")+' · '+text(n.competition||"Competição a conferir")+'</p><small>'+text(n.display_status)+'</small>':'<p>Sem próxima partida registrada na agenda. Não é necessário preencher o calendário para continuar jogando.</p>')+
 '<p>O calendário orienta a preparação, mas a carreira só avança com novas evidências. Não há escalação ou recuperação presumida.</p><div class="actions">'+link("Importar resultado quando jogar","importacoes")+link("Conferir calendário","agenda","secondary")+'</div></section>'+calendarLinkPanel()+handoffCases()+'</div><div class="stack"><section class="panel"><h2>Condições a conferir no PES</h2>'+
 (h.availability.length?h.availability.map(p=>'<div class="issue-item"><strong>'+text(p.player)+'</strong><p>'+text(p.status)+'</p></div>').join(""):'<p>Nenhum impedimento ou chegada pendente nos registros atuais. Isso não confirma disponibilidade do elenco.</p>')+
 link("Ver elenco","elenco","secondary small")+'</section><section class="panel"><h2>Mercado e janela</h2>'+
 (h.windows.length?h.windows.map(w=>'<p>'+text(w.code)+' · '+date(w.date)+' a '+date(w.end)+'</p>').join(""):'<p>Sem janela observada para a próxima data.</p>')+
 '<small>Nenhuma negociação é efetivada automaticamente.</small>'+link("Ver mercado","mercado","secondary small")+'</section>'+targetCard()+trajectoryPanel(true)+boardObjectives()+relationshipPanel()+marketPending()+squadPending()+'</div></div>';
}
async function saveHandoff(c,k){
 if(handoffBusy||!data.handoff||data.handoff.error)return;
 const answer=String($("#"+handoffInput(c))?.value||handoffDrafts[c]||"").trim();handoffDrafts[c]=answer;
 if(k==="free"&&!answer){handoffMessage="Escreva sua resposta livre antes de publicar.";render();return}
 handoffBusy=true;handoffMessage="Guardando decisão…";render();
 try{
  const r=await fetch("/api/handoff",{method:"POST",headers:{"Content-Type":"application/json","X-MLU-Handoff":"1"},body:JSON.stringify({expected:data.handoff.revision,case:c,choice:k,answer})});
  const b=await r.json();if(!r.ok)throw Error(b.error);data.handoff=b;delete handoffDrafts[c];handoffMessage="Decisão guardada e conferida no sandbox.";
 }catch(e){handoffMessage=e.message}finally{handoffBusy=false;render()}
}
function calendarLinkPanel(){
 const rows=calendarData().link_suggestions||[];
 if(!rows.length)return "";
 return '<section class="panel"><h2>Vincular resultado à agenda</h2><p>Data, adversário e mando coincidem. Confirme apenas se for o mesmo compromisso no PES. A competição não é presumida.</p>'+rows.slice().reverse().map(x=>'<div class="issue-item"><strong>'+text(x.row.opponent)+' · '+date(x.row.date)+'</strong><p>'+text(x.row.competition)+' · '+text(venueLabels[x.row.venue])+'</p><button class="btn secondary small" data-calendar-link="'+text(x.fixture_id)+'" '+(agendaBusy?"disabled":"")+'>Confirmar vínculo</button></div>').join("")+'<p role="status">'+text(agendaMessage)+'</p></section>';
}
async function confirmCalendarLink(id){
 if(agendaBusy||data.integrity.mode!=="lab_verified")return;
 const c=calendarData(),suggestion=(c.link_suggestions||[]).find(x=>x.fixture_id===id);
 if(!suggestion)return;
 agendaBusy=true;agendaMessage="Confirmando vínculo…";render();
 try{
   const r=await fetch("/api/calendar",{method:"POST",headers:{"Content-Type":"application/json","X-MLU-Calendar":"1"},body:JSON.stringify({expected:c.revision,row:suggestion.row})});
   const b=await r.json();if(!r.ok)throw Error(b.error);
   data.calendar=b;agendaMessage="Resultado vinculado. Agenda e acompanhamento atualizados.";await loadView(false);
 }catch(e){agendaMessage="Não foi possível confirmar: "+e.message}
 finally{agendaBusy=false;render()}
}
function nextPreparation(){
 const h=handoffData(),c=calendarData(),n=c.next;
 if(continuous().batches.some(b=>["review","blocked","waiting","queued"].includes(b.status)))return ["Conferir lote pendente","importacoes","Há capturas a acompanhar antes de usar o próximo resultado."];
 if(c.link_suggestions?.length)return ["Conferir vínculo da agenda","preparacao","Há um resultado compatível com um compromisso; confirme com um clique, se for o mesmo jogo."];
 if(h.cases.some(x=>x.status==="open"&&x.kind!=="prep"))return ["Responder pauta do clube","preparacao","Há uma reunião complementar contextualizada. Pode jogar normalmente."];
 if(n&&h.cases.some(x=>x.kind==="prep"&&x.status==="open"))return ["Preparar "+n.opponent,"preparacao","Revise a agenda e as condições registradas antes do próximo jogo."];
 return ["Importar / acompanhar","importacoes",n?"Preparação disponível; importe o resultado quando jogar naturalmente.":"Aguardando nova partida real; a agenda é opcional."];
}

let agendaEdit=null,agendaMessage="",agendaBusy=false,auxOCR=null,auxFor="",auxChoice="",auxMessage="",auxBusy=false;
const calendarData=()=>data?.calendar||{rows:[],fixtures:[],windows:[],known:[],next:null};
const auxReference=()=>auxOCR?"sha256:"+auxOCR.sha256:"";
const inferredDate=()=>auxOCR?.candidates?.date||"";
const venueLabels={home:"Casa",away:"Fora",unknown:"Não informado"};
function calendarSummary(){
 const c=calendarData(),n=c.next;
 return '<section class="panel"><h2>Agenda da carreira</h2>'+(n?'<strong>'+text(n.opponent)+'</strong><p>'+date(n.date)+' · '+text(venueLabels[n.venue])+' · '+text(n.competition||"Competição a confirmar")+'</p><small>'+text(n.display_status)+'</small>':'<p>Nenhum próximo jogo confirmado na agenda.</p>')+
 (c.fixtures.some(x=>x.status==="postponed")?'<p class="small">Há compromisso adiado para conferir.</p>':'')+link("Preparar próximo jogo","preparacao","secondary small")+link("Calendário e capturas","agenda","secondary small")+'</section>';
}
function calendarHistory(){
 const rows=calendarData().rows;
 return rows.length?'<section class="panel"><h2>Alterações observadas na agenda</h2>'+rows.slice().reverse().map(r=>'<div class="issue-item"><strong>'+text(r.kind==="window"?r.code:r.opponent+" · "+r.competition)+'</strong><p>'+text(r.status==="postponed"?"Adiado · sem nova data":r.date+(r.end?" até "+r.end:""))+'</p><small>Observado em '+date(r.observed)+' · '+text(r.source)+'</small></div>').join("")+'</section>':'';
}
function auxPanel(){
 return '<section class="panel"><h2>Ler captura complementar</h2><p>OCR local de calendário, mercado ou elenco. Escolha o destino; o layout ainda exige revisão. Nenhum fato é gravado pela leitura.</p><input id="aux-capture" type="file" accept="image/png,image/jpeg,image/webp"><button class="btn secondary" id="aux-read" '+(auxBusy||data.integrity.mode!=="lab_verified"?"disabled":"")+'>Ler captura</button><p id="aux-status" role="status">'+text(auxMessage)+'</p>'+
 (auxOCR?'<p>Data candidata: '+text(inferredDate()||"Ambígua ou ausente")+' · '+(auxOCR.cached?"Leitura reutilizada":"Leitura nova")+'</p><label>Selecionar texto lido<select id="aux-line"><option value="">Escolher somente se pertinente</option>'+auxOCR.lines.map((l,i)=>'<option value="'+i+'">'+text(l.text)+' · '+Math.round(l.confidence*100)+'%</option>').join("")+'</select></label><div class="actions"><button class="btn secondary small" id="aux-agenda">Usar no calendário</button><button class="btn secondary small" id="aux-market">Usar no mercado</button><button class="btn secondary small" id="aux-squad">Usar no elenco</button></div><details><summary>Leituras brutas ('+auxOCR.lines.length+')</summary><p>'+auxOCR.lines.map(l=>text(l.text)+" ("+Math.round(l.confidence*100)+"%)").join(" · ")+'</p><small>'+text(auxReference())+'</small></details>':'')+'</section>';
}
async function readAux(){
 const file=$("#aux-capture")?.files?.[0];if(!file||auxBusy)return;
 auxBusy=true;$("#aux-read").disabled=true;$("#aux-status").textContent="Lendo com RapidOCR local…";
 try{const r=await fetch("/api/aux-ocr",{method:"POST",headers:{"Content-Type":"application/octet-stream","X-MLU-Aux":"1"},body:file});const b=await r.json();if(!r.ok)throw Error(b.error);auxOCR=b;auxFor="";auxChoice="";auxMessage="Confira os candidatos antes de vincular."}catch(e){auxOCR=null;auxFor="";auxMessage=e.message}finally{auxBusy=false;render()}
}
function chooseAux(dest){
 const i=$("#aux-line").value;auxChoice=i===""?"":auxOCR.lines[Number(i)]?.text||"";auxFor=dest;agendaEdit=null;squadPlayer="";marketSelected=null;
 if(route===dest)render();else location.hash=dest;
}
function agendaView(){
 const c=calendarData(),r=c.rows.find(x=>x.id===agendaEdit)||{},w=data.integrity.mode==="lab_verified"&&!!data.calendar&&!c.error;
 const input=(id,label,v,type="text")=>'<label>'+label+'<input id="agenda-'+id+'" type="'+type+'" value="'+text(v??"")+'"></label>';
 const sel=(id,label,opts,v)=>'<label>'+label+'<select id="agenda-'+id+'">'+Object.entries(opts).map(([k,n])=>'<option value="'+text(k)+'" '+(k===v?"selected":"")+'>'+text(n)+'</option>').join("")+'</select></label>';
 return '<div class="two-col"><div class="stack">'+calendarLinkPanel()+auxPanel()+'<section class="panel"><h2>Registrar ou atualizar agenda</h2><p>Use um código estável por compromisso (ex.: rodada da competição). Reutilize o código ao adiar ou remarcar. A data observada é a data do PES em que a informação foi conferida.</p>'+
 (c.error?'<p>'+text(c.error)+'</p>':'')+'<div class="market-fields stack">'+sel("kind","Tipo",{fixture:"Partida",window:"Janela de transferências"},r.kind)+input("code","Código único (inclua o ano, ex.: 2028-R1)",r.code)+input("competition","Competição (partida)",r.competition)+input("opponent","Adversário (partida)",r.opponent||(auxFor==="agenda"?auxChoice:""))+sel("venue","Mando",venueLabels,r.venue||"unknown")+sel("status","Estado",{scheduled:"Agendada",postponed:"Adiada sem data",window:"Janela observada"},r.status)+input("date","Data da partida / início da janela",r.date||(auxFor==="agenda"?inferredDate():""),"date")+input("end","Fim da janela",r.end,"date")+input("observed","Data da observação no PES",r.observed,"date")+input("source","Evidência",auxFor==="agenda"?auxReference():"")+sel("match","Resultado ou agenda existente (opcional)",Object.fromEntries([["","Não vincular"],...c.known.map(m=>[m.id,"R"+m.round+" · "+m.date+" · "+m.opponent])]),r.match_ref||"")+'</div><button class="btn" id="agenda-save" '+(!w||agendaBusy?"disabled":"")+'>Confirmar registro</button> <button class="btn secondary small" id="agenda-new">Novo</button><p id="agenda-status" role="status">'+text(agendaMessage)+'</p></section>'+calendarHistory()+'</div><div class="stack"><section class="panel"><h2>Partidas e compromissos</h2>'+c.fixtures.map(x=>'<div class="issue-item"><strong>'+text(x.opponent)+'</strong><p>'+text(x.date?date(x.date):"Sem nova data")+' · '+text(x.competition||"Competição a confirmar")+' · '+text(venueLabels[x.venue])+'</p><small>'+text(x.display_status)+'</small>'+(x.kind==="fixture"?'<button class="btn secondary small" data-agenda-edit="'+text(x.id)+'">Atualizar</button>':'')+'</div>').join("")+'</section><section class="panel"><h2>Janelas observadas</h2>'+(c.windows.length?c.windows.map(x=>'<div class="issue-item"><strong>'+text(x.code)+'</strong><p>'+date(x.date)+' a '+date(x.end)+'</p><button class="btn secondary small" data-agenda-edit="'+text(x.id)+'">Atualizar</button></div>').join(""):'<p>Sem intervalo comprovado.</p>')+'<small>Uma janela registrada não confirma uma transferência nem avanço da carreira.</small></section></div></div>';
}
async function saveAgenda(){
 if(agendaBusy||!data.calendar||data.calendar.error)return;
 const get=k=>$("#agenda-"+k).value.trim(),win=get("kind")==="window",status=win?"window":get("status");
 const row={kind:get("kind"),code:get("code"),competition:win?"":get("competition"),opponent:win?"":get("opponent"),venue:win?"unknown":get("venue"),status,date:status==="postponed"?null:get("date"),end:win?get("end"):null,observed:get("observed"),source:get("source"),match_ref:win?null:get("match")||null};
 agendaBusy=true;$("#agenda-save").disabled=true;
 try{const r=await fetch("/api/calendar",{method:"POST",headers:{"Content-Type":"application/json","X-MLU-Calendar":"1"},body:JSON.stringify({expected:data.calendar.revision,row})});const b=await r.json();if(!r.ok)throw Error(b.error);data.calendar=b;agendaEdit=null;auxFor="";agendaMessage="Agenda conferida e atualizada no sandbox.";await loadView(false)}catch(e){$("#agenda-status").textContent=e.message}finally{agendaBusy=false;if($("#agenda-save"))$("#agenda-save").disabled=false}
}
function observedNotes(){
 const o=data?.observations||{observations:[],review:[]};
 return '<section class="panel"><h2>Notas nas evidências de partidas</h2><p>Notas visíveis não comprovam titularidade, disponibilidade ou escalação.</p>'+o.observations.slice().reverse().map(x=>'<div class="issue-item"><strong>'+text(x.player)+' · '+num(x.rating,1)+'</strong><small>R'+x.round+' · '+text(x.kind==="transcricao_visual"?"Transcrição visual existente":"Candidato OCR concordante")+'</small></div>').join("")+(o.review.length?'<details><summary>Revisão necessária ('+o.review.length+')</summary>'+o.review.map(x=>'<p>R'+x.round+' · '+text(x.reason)+'</p>').join("")+'</details>':'')+'</section>';
}

let marketMessage="",marketBusy=false,marketSelected=null;
const marketLabels={inquiry:"Sondagem",proposal:"Proposta",negotiation:"Negociação",refused:"Recusa",confirmed:"Acordo confirmado",effective:"Chegada/saída efetiva"};
const marketData=()=>data?.market||{rows:[],latest:[],feed:[],pending:[],revision:null};
function marketPending(){
 const m=marketData();
 if(!m.pending.length)return "";
 return '<section class="panel"><h2>Pendências de mercado</h2>'+m.pending.map(p=>'<div class="issue-item"><strong>'+text(p.player)+" · "+text(p.status)+'</strong><p>'+text(p.text)+'</p><small>'+text(p.priority==="alta"?"Prioridade alta":"Acompanhamento")+' · '+p.age+' dias desde o registro</small></div>').join("")+link("Ver mercado","mercado","secondary small")+'</section>';
}
function chooseMarket(){
 marketSelected=$("#market-deal").value||null;marketMessage="";render();
}
function marketView(){
 const m=marketData(),r=m.latest.find(x=>x.deal===marketSelected)||{},canWrite=data.integrity.mode==="lab_verified"&&!m.error&&!!data.market;
 const input=(id,label,value,type="text")=>'<label>'+label+'<input id="market-'+id+'" type="'+type+'" value="'+text(value??"")+'"></label>';
 const select=(id,label,options,value)=>'<label>'+label+'<select id="market-'+id+'">'+Object.entries(options).map(([k,v])=>'<option value="'+text(k)+'" '+(k===value?"selected":"")+'>'+text(v)+'</option>').join("")+'</select></label>';
 const allowed={inquiry:["proposal","negotiation","refused","confirmed"],proposal:["negotiation","refused","confirmed"],negotiation:["proposal","refused","confirmed"],confirmed:["effective"],refused:[],effective:[]};
 const statuses=r.status?Object.fromEntries((allowed[r.status]||[]).map(k=>[k,marketLabels[k]])):marketLabels;
 return '<div class="two-col"><div class="stack"><section class="panel"><h2>Registrar movimentação do PES</h2><p>Transcreva o que o jogo mostra, sem presumir conclusão ou disponibilidade. O registro não altera o elenco oficial. Para uma chegada ou saída efetiva, confirme que ocorreu em janela aberta.</p>'+
 link("Ler captura ou conferir janela","agenda","secondary small")+(calendarData().windows.length?'<p class="small">Janelas observadas: '+calendarData().windows.map(x=>text(x.code)+" · "+date(x.date)+" a "+date(x.end)).join(" | ")+'</p>':"")+(m.error?'<p class="callout">'+text(m.error)+'</p>':"")+
 '<label>Negociação existente<select id="market-deal"><option value="">Nova negociação</option>'+m.latest.map(x=>'<option value="'+text(x.deal)+'" '+(marketSelected===x.deal?"selected":"")+'>'+text(x.player+" · "+x.club+" · "+marketLabels[x.status])+'</option>').join("")+'</select></label><button type="button" class="btn secondary small" id="market-select" '+(marketBusy?"disabled":"")+'>Carregar seleção</button>'+
 '<div class="market-fields stack">'+input("player","Jogador",r.player||(auxFor==="mercado"?auxChoice:""))+input("club","Outro clube",r.club)+select("direction","Direção",{in:"Entrada",out:"Saída"},r.direction)+select("type","Modalidade",{transfer:"Transferência",loan:"Empréstimo"},r.type)+select("status","Etapa",statuses,undefined)+input("date","Data no PES (conferir candidato)",auxFor==="mercado"?inferredDate():"","date")+select("window","Janela na data registrada",{unknown:"Não comprovada",closed:"Fechada",open:"Aberta (conferida no PES)"},"unknown")+input("source","Referência da evidência (ex.: nome do print)",auxFor==="mercado"?auxReference():"")+select("importance","Importância informada",{unknown:"Não informada",regular:"Regular",key:"Peça importante"},r.importance||"unknown")+input("need","Necessidade do elenco (opcional)",r.need)+input("fee","Valor em R$ inteiros (opcional)",r.fee,"number")+input("budget","Orçamento em R$ inteiros (opcional)",r.budget,"number")+'</div>'+
 '<p class="small muted">Acordo confirmado não disponibiliza o jogador. Chegada registrada também não comprova condição física ou escalação.</p><button type="button" id="market-save" class="btn" '+(!canWrite||marketBusy||!Object.keys(statuses).length?"disabled":"")+'>Registrar evidência</button><p role="status">'+text(marketMessage||(!canWrite?"Gravação disponível apenas no laboratório verificado.":""))+'</p></section>'+marketPending()+'</div><div class="stack"><section class="panel"><h2>Última etapa por negociação</h2>'+
 (m.latest.length?m.latest.slice().reverse().map(x=>'<div class="issue-item"><strong>'+text(x.player)+'</strong><p>'+text(marketLabels[x.status]+" · "+x.club)+'</p><small>'+date(x.date)+' · '+text(x.status==="effective"?"Movimentação registrada":x.status==="confirmed"?"Aguardando efetivação":"Sem movimentação confirmada")+'</small></div>').join(""):'<p>Nenhuma movimentação registrada.</p>')+'</section>'+m.feed.filter(x=>x.marketSource).slice().reverse().map(editorialCard).join("")+'</div></div>';
}
async function saveMarket(){
 if(marketBusy||!data.market||data.market.error)return;
 const get=k=>$("#market-"+k).value.trim();
 const number=k=>get(k)===""?null:Number(get(k));
 const row={player:get("player"),club:get("club"),direction:get("direction"),type:get("type"),status:get("status"),date:get("date"),window:get("window"),source:get("source"),importance:get("importance"),need:get("need"),fee:number("fee"),budget:number("budget")};
 if(!row.player||!row.club||!row.date||!row.source){marketMessage="Preencha jogador, clube, data e referência da evidência.";$("#market-save").nextElementSibling.textContent=marketMessage;return}
 marketBusy=true;$("#market-save").disabled=true;
 try{
   const r=await fetch("/api/market",{method:"POST",credentials:"same-origin",headers:{"Content-Type":"application/json","X-MLU-Market":"1"},body:JSON.stringify({expected:data.market.revision,deal:marketSelected,row})});
   const b=await r.json();if(!r.ok)throw Error(b.error||"Registro recusado.");
   if(data)data.market=b;marketMessage="Movimentação registrada e conferida no sandbox.";marketSelected=null;auxFor="";await loadView(false);
 }catch(e){marketMessage=e.message;if($("#market-save"))$("#market-save").nextElementSibling.textContent=marketMessage;return}
 finally{marketBusy=false;if($("#market-save"))$("#market-save").disabled=false}
 render();
}
let squadMessage="",squadBusy=false,squadPlayer="";
const squadData=()=>data?.squad||{players:[],matches:[],feed:[],pending:[],revision:null};
const squadActions={profile:"Perfil no elenco",injury:"Lesão registrada",recovered:"Recuperação confirmada",suspension:"Suspensão registrada",cleared:"Fim da suspensão",available:"Disponível no PES",participation:"Participação em partida"};
function squadPending(){
 const p=squadData().pending;if(!p.length)return "";
 return '<section class="panel"><h2>Elenco em acompanhamento</h2>'+p.map(x=>'<div class="issue-item"><strong>'+text(x.player+" · "+x.title)+'</strong><p>'+text(x.text)+'</p><small>Desde '+date(x.since)+' · narrativa simulada</small></div>').join("")+link("Ver elenco","elenco","secondary small")+'</section>';
}
function squadView(){
 const s=squadData(),p=s.players.find(x=>x.player===squadPlayer)||{},w=data.integrity.mode==="lab_verified"&&!!data.squad&&!s.error;
 const input=(id,label,v,type="text")=>'<label>'+label+'<input id="squad-'+id+'" type="'+type+'" value="'+text(v??"")+'"></label>';
 const select=(id,label,options,value)=>'<label>'+label+'<select id="squad-'+id+'">'+options.map(([k,v])=>'<option value="'+text(k)+'" '+(k===value?"selected":"")+'>'+text(v)+'</option>').join("")+'</select></label>';
 return '<div class="two-col"><div class="stack"><section class="panel"><h2>Registrar evidência do elenco</h2><p>Use o nome exato e a referência da captura. Em caso de homônimos, use nomes distintos. A data é do PES, não do Windows.</p>'+
 link("Ler captura de elenco","agenda","secondary small")+(s.error?'<p class="callout">'+text(s.error)+'</p>':"")+
 '<div class="market-fields stack">'+select("select","Jogador conhecido",[["","Novo jogador"],...s.players.map(x=>[x.player,x.player])],squadPlayer)+'<button class="btn secondary small" id="squad-edit" type="button">Carregar seleção</button>'+
 input("player","Jogador",p.player||(auxFor==="elenco"?auxChoice:""))+select("action","Tipo de registro",Object.entries(squadActions),"profile")+input("date","Data no PES (perfil ou condição)",auxFor==="elenco"?inferredDate():"","date")+input("source","Referência do print ou registro",auxFor==="elenco"?auxReference():"")+input("position","Posição (somente perfil)",p.position)+select("importance","Importância (somente perfil)",[["unknown","Não informada"],["regular","Regular"],["key","Peça importante"]],p.importance||"unknown")+
 select("match","Partida (somente participação)",[["","Selecione"],...s.matches.map(m=>[m.id,"R"+m.round+" · "+m.date+" · "+m.home+" × "+m.away])],"")+select("participation","Participação registrada",[["starter","Titular"],["substitute","Entrou como reserva"],["not_played","Não entrou"]],"starter")+input("rating","Nota de desempenho (opcional, 0–10)",undefined,"number")+'</div>'+
 '<p class="small muted">Lesão e suspensão permanecem em acompanhamento até confirmação explícita do fim. Sem dado de participação, não se presume ausência. O perfil não comprova condição de jogo.</p><button class="btn" type="button" id="squad-save" '+(!w||squadBusy?"disabled":"")+'>Registrar evidência</button><p role="status">'+text(squadMessage||(!w?"Gravação disponível no laboratório verificado.":""))+'</p></section>'+squadPending()+'</div><div class="stack"><section class="panel"><h2>Jogadores acompanhados</h2><p class="small muted">Apenas registros fornecidos; não é uma escalação completa.</p>'+
 (s.players.length?s.players.map(x=>'<div class="issue-item"><strong>'+text(x.player)+(x.position?" · "+text(x.position):"")+'</strong><p>'+text(x.availability)+'</p><small>'+x.starts+' titular(es) · '+x.subs+' entrou · '+x.unused+' não entrou · nota média '+(x.average===null?"sem registro":num(x.average,2))+' · recorte observado</small></div>').join(""):'<p>Nenhum jogador registrado.</p>')+'</section>'+observedNotes()+s.feed.map(editorialCard).join("")+'</div></div>';
}
async function saveSquad(){
 if(squadBusy||!data.squad||data.squad.error)return;
 const get=k=>$("#squad-"+k).value.trim(),action=get("action"),part=action==="participation",profile=action==="profile",m=squadData().matches.find(x=>x.id===get("match"));
 const row={player:get("player"),action,date:part?m?.date||"":get("date"),source:get("source"),position:profile?get("position"):"",importance:profile?get("importance"):"unknown",match:part?m?.id||null:null,participation:part?get("participation"):null,rating:part&&get("rating")!==""?Number(get("rating")):null};
 if(!row.player||!row.date||!row.source){squadMessage="Preencha jogador, data/partida e referência.";$("#squad-save").nextElementSibling.textContent=squadMessage;return}
 squadBusy=true;$("#squad-save").disabled=true;
 try{
   const r=await fetch("/api/squad",{method:"POST",credentials:"same-origin",headers:{"Content-Type":"application/json","X-MLU-Squad":"1"},body:JSON.stringify({expected:data.squad.revision,row})});
   const b=await r.json();if(!r.ok)throw Error(b.error||"Registro recusado.");
   if(data)data.squad=b;squadMessage="Registro conferido no sandbox.";squadPlayer=row.player;auxFor="";await loadView(false);
 }catch(e){squadMessage=e.message;if($("#squad-save"))$("#squad-save").nextElementSibling.textContent=squadMessage;return}
 finally{squadBusy=false;if($("#squad-save"))$("#squad-save").disabled=false}
 render();
}
function editorialItems(){
 // The factual array is never mutated. Re-publishing replaces the same stable ID.
 const all=[...data.editorial.items.filter(x=>!session.response||x.id!==data.flow.question_id),data.flow.analysis];
 if(session.response)all.push(responseItem());
 return [...publicStatements().feed,...handoffData().feed.filter(x=>!x.private),...squadData().feed,...marketData().feed,...cycleItems(),...(data.editorial.qwen_items||[]),...laterEditorial(),...[r16Fact(),r16ResponseItem()||r16Question()].filter(Boolean),...storyReactions(),...storyFeedItems(),...all];
}
function sessionTimeline(){
 return [...publicStatements().feed,...handoffData().feed,...squadData().feed,...marketData().feed,...(storyModel?.log||[]).slice().reverse(),...storyReactions(),...cycleItems(),...(data.editorial.qwen_items||[]),...laterMatches().map(m=>laterResponse(m)||laterQuestion(m)),r16ResponseItem()||r16Question(),responseItem(),planItem()].filter(Boolean);
}
function spotlight(){
 if(!session.reviewSeen)return ["Revisar o pós-jogo da R15","partidas/r15"];
 if(!session.response&&!session.deferred)return ["Ir para a coletiva","coletiva"];
 return ["Preparar o próximo jogo","partidas"];
}
function continuationSteps(){
 const m=r16Match(),e=storyModel?.active?.[0];
 if((fileConflict||memoryConflict||memoryDirty)&&!filePending)return {label:"Conferir memória narrativa",route:"bastidores",detail:"Há alterações sem confirmação. Confira o diário antes de publicar novas declarações.",steps:[["Memória","Conferir diário","bastidores",false],["Importar","Disponível separadamente","importacoes",false]]};
 const latest=laterMatches().at(-1),next=nextPreparation();
 if(latest&&!storySuspended){
   const answered=!!laterResponse(latest);
   return {label:!answered?"Responder coletiva":e?.status==="open"?"Decidir em bastidores":next[0],route:!answered?collectiveRoute(latest):e?.status==="open"?"bastidores":next[1],detail:!answered||e?.status==="open"?"Nova partida em prévia, continuidade narrativa atualizada.":next[2],steps:[["Pós-jogo R"+latest.round,"Prévia OCR",batchRoute(latest),true],["Coletiva",answered?"Publicada":"Uma pergunta",collectiveRoute(latest),answered],["Bastidores",e?.status==="open"?"Decisão pendente":e?.status==="monitoring"?"Em acompanhamento":"Sem pendência ativa","bastidores",e?.status!=="open"],["Próximo jogo",calendarData().next?.opponent||"Aguardando evidência real","preparacao",false]]};
 }
 if(!m)return null;
 if(storySuspended)return {label:"Verificar memória narrativa",route:"bastidores",detail:"Recupere as evidências antes de avançar a narrativa.",steps:[["R16","Prévia parcial","partidas/r16",true],["Memória","Suspensa","bastidores",false]]};
 const answered=!!r16ResponseItem();
 const target=e?.status==="monitoring"?e.decision.target:e?.status==="open"?"Escolher uma decisão":"Nenhuma pendência ativa";
 const steps=[["Pós-jogo R16","Prévia parcial","partidas/r16",true],["Coletiva R16",answered?"Publicada":"Uma pergunta","coletiva/r16",answered],["Bastidores",target,"bastidores",!!e&&e.status==="monitoring"],["Próximo jogo",calendarData().next?.opponent||"Aguardando evidência real","preparacao",false]];
 if(!answered)return {label:"Responder coletiva R16",route:"coletiva/r16",detail:"Uma pergunta; não altera o resultado.",steps};
 if(e?.status==="open")return {label:"Decidir em bastidores",route:"bastidores",detail:"Escolha uma resposta para a pauta atual.",steps};
 return {label:next[0],route:next[1],detail:next[2],steps};
}
function continueCareerLink(){
 const step=continuationSteps();
 return step?link(step.label,step.route):link("Preparar próximo jogo","preparacao");
}
function memoryQuickStatus(){
 const active=storyPersist&&!storySuspended&&!memoryDirty&&!fileConflict&&!memoryConflict&&!filePending;
 return '<div class="beta-memory"><span>'+badge(memoryState(),active?"applied":"pending")+'</span>'+
 (active?'<small>Decisões e coletivas guardadas'+(fileActive?' no diário local.':' neste navegador.')+'</small>':link("Conferir memória narrativa","bastidores","secondary small"))+'</div>';
}
function journey(){
 const newer=continuationSteps();
 const go=newer?[newer.label,newer.route]:spotlight(), o=data.flow.ocr;
 const steps=newer?newer.steps:[
  ["Pós-jogo R15",session.reviewSeen?"Consultado":"Resultado comprovado","partidas/r15",session.reviewSeen],
  ["Coletiva",session.response?"Resposta na narrativa":session.deferred?"Adiada":"Uma pergunta","coletiva",!!session.response],
  ["Pré-jogo R16",partial()?"Captura lida":session.plan?"Plano na narrativa":"Agenda a confirmar",partial()?"partidas/r16":"partidas",!!partial()||!!session.plan],
  ["Capturas R16",o.files.length+"/6 • "+(o.status==="candidates"?"revisar candidatos":o.status==="visual_review"?"revisão visual":o.status==="partial_review"?"prévia parcial":"sem resultado"),partial()?"partidas/r16":"partidas",false]
 ];
 return '<section class="panel journey"><div class="panel-title"><div><h2>Continuidade da carreira</h2><p class="next-action-label">Próxima ação do treinador</p><p class="card-subtitle">'+text(newer?.detail||"Avance a experiência sem aplicar partidas ao motor.")+'</p></div>'+link(go[0],go[1],"primary next-action")+'</div><div class="journey-steps">'+steps.map(([label,state,target,done])=>'<a href="#'+target+'" class="journey-step '+(done?"done":"")+'"><span class="step-dot" aria-hidden="true"></span><strong>'+text(label)+'</strong><small>'+text(state)+'</small></a>').join("")+'</div>'+memoryQuickStatus()+'</section>';
}
const partial=()=>data?.flow?.ocr?.partial||null;
let reviewSession={sha:null,decisions:{},actions:0};
function syncReview(){
 const sha=partial()?.report_sha256||null;
 if(reviewSession.sha!==sha)reviewSession={sha,decisions:{},actions:0};
}
function formatCandidate(v,kind){
 if(v===null||v===undefined)return "Sem leitura";
 if(kind==="venue")return v==="away"?"Fora de casa":v==="home"?"Em casa":String(v);
 if(kind==="date"&&typeof v==="string")return v.split("-").reverse().join("/");
 if(kind==="rating"&&typeof v==="number")return num(v,1);
 if(Array.isArray(v))return v[0]+" ("+v[1]+")";
 if(typeof v==="object")return JSON.stringify(v);
 return String(v);
}
function rawText(raw){return typeof raw==="string"?raw:JSON.stringify(raw??null)}
function rawEvidence(f){
 const colors=(f.kind==="form"||f.key?.endsWith(".form"))?storyEngine.rgbSwatches(f.raw):null;
 if(!colors)return '<code class="raw-value">'+text(rawText(f.raw))+'</code>';
 return '<div class="form-swatches" aria-label="Cinco cores observadas, sem classificação automática">'+colors.map((c,i)=>'<span class="form-swatch" data-rgb="'+c.join(",")+'" title="Marcador '+(i+1)+' · RGB '+c.join(", ")+'"></span>').join("")+'</div><p class="small muted">Sequência visual; categoria não confirmada.</p><details><summary>Ver RGB bruto</summary><code class="raw-value">'+text(rawText(f.raw))+'</code></details>';
}

function partialFields(p){return p.sections.flatMap(s=>s.fields)}
function requiredReview(p,f){return f.critical||p.issues.some(i=>!i.recovered&&i.field_id===f.id)}
function pendingCount(p){return p.review_fields.filter(f=>requiredReview(p,f)&&(!reviewSession.decisions[f.id]||reviewSession.decisions[f.id].value===null)).length+p.issues.filter(i=>!i.recovered&&!i.field_id).length}
function partialLabel(p){return pendingCount(p)+" a revisar • "+p.recovered_fields.length+" recuperados";}
function r16Hero(p,compact=false){
 const c=p.context,score=p.score, m=p.mvp, title=(score&&p.identity_ok)?score.home+" – "+score.away:"Placar a conferir";
 return '<section class="panel '+(compact?'next-hero':'screen-hero')+'"><div class="hero-top"><span class="match-label">RODADA 16 / OCR REAL</span>'+badge("PRÉVIA PARCIAL","pending neutral")+'</div>'+
 '<h2>'+text(c.home||"Mandante a conferir")+' × '+text(c.away||"Visitante a conferir")+'</h2><div class="r16-score">'+text(title)+'</div>'+
 '<p class="screen-meta">'+text([c.date?formatCandidate(c.date,"date"):null,c.kickoff,c.venue?formatCandidate(c.venue,"venue"):null].filter(Boolean).join(" • ")||"Contexto a conferir")+'</p>'+
 (m?'<p class="mvp-inline">MVP candidato: '+text(m.name)+' · '+num(m.rating,1)+'</p>':'<p class="muted">MVP a conferir.</p>')+
 '<p class="footnote">Não aplicada ao motor. '+text(partialLabel(p))+'</p>'+
 (compact?link("Revisar diagnóstico R16","partidas/r16"):r16Match()?link("Abrir coletiva R16","coletiva/r16","secondary"):'')+'</section>';
}
function reviewCard(f){
 const decision=reviewSession.decisions[f.id];
 const options=f.options||[], selected=decision?options.findIndex(x=>JSON.stringify(x)===JSON.stringify(decision.value)):-1;
 const conf=typeof f.confidence==="number"?num(f.confidence*100)+"%":"Visual";
 return '<article class="r16-review-row" data-field-id="'+text(f.id)+'"><div class="review-row-heading"><div><strong>'+text(f.label)+'</strong><p class="small muted">'+text(f.reason||"Candidato ambíguo")+'</p></div>'+badge(decision?(decision.value===null?(requiredReview(partial(),f)?"SEM VALOR · CRÍTICO":"SEM EVIDÊNCIA"):"CONFERIDO NA ABA"):requiredReview(partial(),f)?"OBRIGATÓRIO":"REVISAR",decision&&decision.value!==null?"applied":"pending")+'</div>'+
 '<div class="review-raw"><span class="small muted">Leitura bruta · '+text(conf)+'</span>'+rawEvidence(f)+'</div>'+
 '<div class="review-value"><span class="small muted">Candidato OCR</span><strong>'+text(formatCandidate(f.normalized,f.kind))+'</strong></div>'+
 (decision?'<p class="small green">Decisão da sessão: '+text(formatCandidate(decision.value,f.kind))+'</p>':'')+
 '<div class="actions"><button type="button" class="btn secondary small" data-r16-crop="'+text(f.id)+'">Ver recorte</button>'+
 (options.length?'<label class="review-choice"><span class="small muted">Confirmar candidato</span><select data-review-select="'+text(f.id)+'" aria-label="'+text(f.label)+' — candidato">'+
 '<option value="">Selecione</option>'+options.map((x,i)=>'<option value="'+i+'" '+((selected===i||(!decision&&options.length===1))?"selected":"")+'>'+text(formatCandidate(x,f.kind))+'</option>').join("")+'</select></label><button type="button" class="btn small" data-r16-confirm="'+text(f.id)+'">Confirmar</button>':'')+
 '<button type="button" class="btn secondary small" data-r16-null="'+text(f.id)+'">Sem evidência</button>'+
 (decision?'<button type="button" class="btn secondary small" data-r16-undo="'+text(f.id)+'">Desfazer</button>':'')+'</div></article>';
}
function rawDetails(p){
 return '<section class="panel"><h2>Leituras originais</h2><p class="card-subtitle">Todos os campos continuam disponíveis, sem exigir conferência individual dos candidatos coerentes.</p>'+
 p.sections.map(s=>'<details class="r16-section"><summary>'+text(s.label)+' · '+s.fields.length+' campos</summary><div class="table-wrap"><table aria-label="'+text(s.label)+'"><thead><tr><th>Campo</th><th>Bruto</th><th>Candidato em prévia</th><th>Estado</th></tr></thead><tbody>'+
 s.fields.map(f=>'<tr><td>'+text(f.label)+'</td><td class="raw-value">'+rawEvidence(f)+'</td><td>'+text(formatCandidate(f.value,f.kind))+'</td><td>'+text(f.level==="recovered"?"Recuperado":f.level==="review"?"Revisar":"Candidato")+' <button class="text-button small" type="button" data-r16-crop="'+text(f.id)+'">Fonte</button></td></tr>').join("")+'</tbody></table></div></details>').join("")+'</section>';
}
function partialView(){
 const p=partial(),o=data.flow.ocr;
 if(!p)return '<section class="panel"><h2>Diagnóstico parcial indisponível</h2><p>'+text(o.message)+'</p><button class="btn secondary" type="button" id="refresh-ocr">Atualizar diagnóstico</button></section>'+diagnosticCard();
 const context=p.recovered_fields, issues=p.issues, pending=pendingCount(p);
 const critical=p.review_fields.filter(f=>requiredReview(p,f));
 const optional=p.review_fields.filter(f=>!critical.includes(f));
 const keys={"goals":"Autores dos gols","goal_minutes":"Minutos dos gols","assists":"Assistências","substitutions":"Substituições","expected_points":"Expectativa","lineups":"Escalações","starting_eleven":"Titulares","captains":"Capitães","formations":"Formações","tactical_plan":"Plano tático"};
 const counters='<div class="r16-metrics">'+[[p.capture_count+"/6","Capturas"],[p.field_count,"Campos"],[p.ocr_calls,"Leituras"],[reviewSession.actions,"Cliques na revisão"]].map(([v,l])=>'<div><strong '+(l==="Cliques na revisão"?'data-r16-action-count':'')+'>'+text(v)+'</strong><span class="small muted">'+text(l)+'</span></div>').join("")+'</div>';
 return matchesTabs("partidas/r16")+r16Hero(p)+
 '<div class="two-col r16-layout"><div class="stack"><section class="panel"><div class="panel-title"><div><h2>Revisão visual</h2><p class="card-subtitle">Só os campos ambíguos exigem ação. O restante é candidato OCR, não canônico.</p></div>'+badge(pending+" pendentes",pending?"pending":"applied")+'</div>'+
 (critical.length?critical.map(reviewCard).join(""):'<p class="green">Nenhuma pendência crítica de campo nesta projeção.</p>')+
 (issues.some(i=>!i.recovered&&!i.field_id)?'<p class="callout">Há ressalva de tela sem campo associado. Consulte a lista original e a captura; nenhuma identidade será assumida.</p>':'')+
 (optional.length?'<details class="r16-optional"><summary>'+optional.length+' campos complementares ambíguos</summary><p class="card-subtitle">Podem permanecer sem valor na prévia parcial.</p>'+optional.map(reviewCard).join("")+'</details>':'')+
 '<p class="footnote">As decisões ficam somente nesta aba. Não modificam o JSON, nem reaplicam ou validam a partida. A contagem registra cliques reais nesta tela; não equivale ao total de ações do fluxo de importação.</p></section>'+
 '<section class="panel"><h2>Estatísticas candidatas</h2><div class="table-wrap"><table aria-label="Estatísticas OCR"><thead><tr><th>'+text(p.context.home||"Mandante")+'</th><th>Estatística</th><th>'+text(p.context.away||"Visitante")+'</th></tr></thead><tbody>'+p.stats.map(s=>'<tr><td>'+text(formatCandidate(s.home))+'</td><td>'+text(s.label)+'</td><td>'+text(formatCandidate(s.away))+'</td></tr>').join("")+'</tbody></table></div></section>'+
 '<section class="panel"><h2>Classificação do save · candidata</h2><div class="table-wrap"><table><thead><tr><th>Clube</th><th>Pos</th><th>Pts</th><th>JG</th><th>V</th><th>E</th><th>D</th><th>GF</th><th>GA</th><th>SG</th></tr></thead><tbody>'+p.standings.map(s=>'<tr>'+["team","position","points","played","w","d","l","gf","ga","gd"].map(k=>'<td>'+text(s[k])+'</td>').join("")+'</tr>').join("")+'</tbody></table></div></section>'+
 '<section class="panel"><details><summary>Notas visíveis · não são escalações</summary><div class="two-col">'+["home","away"].map(side=>'<div><h3>'+text(p.context[side]||side)+'</h3><div class="table-wrap"><table><thead><tr><th>Nº</th><th>Jogador</th><th>Nota</th></tr></thead><tbody>'+p.players[side].map(x=>'<tr><td>'+text(x.shirt)+'</td><td>'+text(x.name)+'</td><td>'+text(formatCandidate(x.rating,"rating"))+'</td></tr>').join("")+'</tbody></table></div></div>').join("")+'</div></details></section>'+
 rawDetails(p)+'</div><div class="stack"><section class="panel"><h2>Diagnóstico local</h2>'+counters+'<p class="small muted">'+text(o.report.filename)+'</p><div class="hash">SHA-256 do relatório: '+text(o.report.sha256)+'</div><p class="green">Revisão 4 · 2 jogos · nenhuma aplicação oficial · OCR R16: 0 Ollama</p><button class="btn secondary" type="button" id="refresh-ocr">Atualizar diagnóstico</button></section>'+
 '<section class="panel"><h2>Recuperados do OCR</h2>'+ (context.length?context.map(f=>'<div class="recovered-row"><div><span class="small muted">'+text(f.label)+'</span><strong>'+text(formatCandidate(f.value,f.kind))+'</strong></div>'+badge("RECUPERADO","applied")+'<details><summary>Leitura bruta e recorte</summary><p class="small">Original: '+text(rawText(f.raw))+'</p><p class="small">Faixa ampliada: '+text(rawText(f.recovery?.raw||f.wide?.raw))+' · '+text(f.recovery?.source||num(f.wide?.confidence*100,1)+"%")+'</p><button class="text-button small" data-r16-crop="'+text(f.id)+'" type="button">Ver recorte ampliado</button></details></div>').join(""):'<p class="muted">Nenhuma recuperação automática inequívoca.</p>')+'</section>'+
 '<section class="panel"><h2>Ressalvas do relatório ('+issues.length+')</h2>'+issues.map(i=>'<div class="issue-item"><div class="review-row-heading"><strong>'+i.number+'. '+text(i.label)+'</strong>'+badge(i.recovered?"RECUPERADA":"REVISAR",i.recovered?"applied":"pending")+'</div><p>'+text(i.reason)+'</p><p class="small muted">'+text(i.role)+(i.field?" · "+text(i.field):"")+'</p>'+(i.field_id?'<button class="text-button small" type="button" data-r16-crop="'+text(i.field_id)+'">Ver evidência</button>':'<button class="text-button small" type="button" data-r16-screen="'+text(i.role)+'">Ver captura</button>')+'</div>').join("")+'</section>'+
 '<section class="panel"><h2>Informações ausentes</h2><ul class="missing-list">'+Object.keys(p.missing_fields).map(k=>'<li><span>'+text(keys[k]||k)+'</span><code>null</code></li>').join("")+'</ul><p class="footnote">Não reconstruídas a partir das notas ou de outras partidas.</p></section>'+
 '<section class="panel"><h2>Capturas originais</h2><div class="r16-evidence">'+o.files.map(f=>'<button class="evidence" type="button" data-r16-screen="'+text(f.role)+'"><img loading="lazy" alt="'+text(f.role)+'" src="/r16-evidencias/'+text(f.role)+'"><span>'+text(p.sections.find(s=>s.role===f.role)?.label||f.role)+'</span></button>').join("")+'</div></section>'+
 officialIndicators()+'</div></div><div class="return-row">'+link("Voltar à Central","central")+'</div>';
}
function r16Modal(role,field=null){
 const p=partial(), sc=p?.sections.find(s=>s.role===role);
 if(!sc)return;
 const f=field&&partialFields(p).find(x=>x.id===field), box=f?(f.recovery?.box||f.wide?.box||f.box):null;
 const file=data.flow.ocr.files.find(x=>x.role===role);
 if(!modal.open)modalReturn=document.activeElement;
 modalIndex=-2;
 $("#modal-title").textContent=sc.label+(f?" · "+f.label:"")+" · R16";
 $("#modal-body").innerHTML='<div class="r16-image-wrap"><img class="modal-image" src="/r16-evidencias/'+text(role)+'" alt="'+text(sc.label)+' — print original da R16">'+
 (Array.isArray(box)&&box.length===4?'<span aria-hidden="true" class="r16-roi" data-roi="'+text(box.join(","))+'"></span>':'')+'</div><div class="modal-meta"><p class="hash">SHA-256: '+text(file.sha256)+'</p>'+
 (f?'<p><strong>Bruto:</strong> '+text(rawText(f.raw))+'</p><p><strong>Normalizado:</strong> '+text(formatCandidate(f.normalized,f.kind))+'</p>'+
 (f.wide?'<p><strong>Faixa ampliada:</strong> '+text(rawText(f.wide.raw))+'</p>':'')+
 '<details><summary>Todas as tentativas do OCR</summary><pre class="raw-value">'+text(JSON.stringify(f.attempts,null,2))+'</pre></details>':'')+'</div>';
 if(!modal.open)modal.showModal();
 applyGeometry();modal.scrollTop=0;$("#close-modal").focus();
}
function sessionNotice(){
 return notice?'<p class="session-notice" role="status">'+text(notice)+'</p>':"";
}
function diagnosticCard(){
 const o=data.flow.ocr, roles=["Central pré-jogo","Escalação inicial","Plano de jogo","Estatísticas do fim de jogo","Notas e MVP","Classificação pós-jogo"];
 const stems=["01_central","02_escalacao","03_plano","04_estatisticas","05_notas","06_classificacao"];
 return '<section class="panel diagnostic-card"><div class="panel-title"><div><h2>Capturas e OCR da R16</h2><p class="card-subtitle">Leitura do retorno externo do MLU_OCR; esta Central não chama OCR.</p></div>'+badge(o.files.length+"/6 arquivos","pending neutral")+'</div><ul class="checklist">'+roles.map((r,i)=>{
 const f=o.files.find(x=>x.role===stems[i]); return '<li><span class="pending-square '+(f?"present":"")+'" aria-hidden="true"></span><span>'+text(r)+'</span><span class="state">'+(f?"Arquivo presente":"Pendente")+'</span></li>';
 }).join("")+'</ul><div class="diagnostic-status"><strong>'+text(o.label)+'</strong><p>'+text(o.message)+'</p>'+(o.report?'<p class="small muted">Relatório '+text(o.report.filename)+' · saída '+text(o.report.exit_code)+' · integridade OK</p>':"")+'</div>'+
 (o.files.length?'<details><summary>Ver hashes do lote atual</summary><ul class="file-hashes">'+o.files.map(f=>'<li><strong>'+text(f.name)+'</strong><div class="hash">'+text(f.sha256)+'</div></li>').join("")+'</ul></details>':"")+
 '<div class="actions"><button class="btn secondary" id="refresh-ocr" type="button">Atualizar diagnóstico</button></div><p class="footnote">O diagnóstico não altera o resultado, os indicadores nem a expectativa. O pré-jogo continua sem dados da R16 validados.</p></section>';
}
const view=$("#view"), modal=$("#modal");
function header(title,sub,nav){
 $("#page-title").textContent=title;$("#page-subtitle").textContent=sub;document.title=title+" — MLU Studio";
 document.querySelectorAll("[data-nav]").forEach(a=>{if(a.dataset.nav===nav)a.setAttribute("aria-current","page");else a.removeAttribute("aria-current")});
}
function integrityLabels(){
 $("#club-label").textContent=data.career.club;$("#manager-label").textContent=data.career.manager;
 $("#season-label").textContent=data.career.club.toUpperCase()+" / "+(data.handoff?.trajectory?.year&&String(data.career.season)!==data.handoff.trajectory.year?"ANO OBSERVADO "+data.handoff.trajectory.year:"TEMPORADA "+data.career.season);
 $("#rail-revision").textContent="Revisão "+data.integrity.revision+" • "+data.integrity.applied_matches+" jogos";
 $("#rail-editorial").textContent="Qwen opcional · "+editorialCycle().attempts+" tentativa(s) novas";
 $("#source-label").textContent=data.integrity.label+" · verificado nesta navegação";
}
function officialIndicators(){
 return '<section class="panel indicator-panel" aria-labelledby="indicator-title"><h2 id="indicator-title">Indicadores oficiais</h2><p class="card-subtitle">Revisão '+data.integrity.revision+'  •  escala −5 a +5</p>'+
 data.factual.indicators.map(v=>'<div class="indicator" data-indicator="'+text(v.id)+'"><div class="indicator-label"><span>'+text(v.label)+'</span><strong class="indicator-value">'+text(num(v.value,2).replace("-","−"))+'</strong></div><div class="indicator-track" role="meter" aria-label="'+text(v.label)+'" aria-valuemin="-5" aria-valuemax="5" aria-valuenow="'+v.value+'"><span class="dot" data-marker="'+((v.value+5)*10)+'"></span></div></div>').join("")+
 '<p class="footnote">Valores não incluem R15, R16 nem narrativa.</p></section>';
}
function latestStandings(latest,p,fallback){
 const standings=latest?latest.diagnostic?.standings?.find(row=>row.side===latest.venue):p?.identity_ok?p.standings.find(row=>row.side==="away"):null;
 const row=latest||p?.identity_ok?standings:fallback;
 const label=latest?"R"+latest.round+" OCR":p?.identity_ok?"R16 OCR":"R15 · SAVE";
 const values=[["POSIÇÃO",row?.position==null?null:row.position+"º"],["PONTOS",row?.points],["JOGOS",row?.played],["SALDO",row?.gd]];
 return '<section class="panel kpis" aria-label="Classificação candidata '+text(label)+'">'+values.map(([title,value])=>'<div class="kpi"><small>'+text(title+" · "+label)+'</small><strong>'+text(value)+'</strong></div>').join("")+'</section>';
}
function recentMatches(){
 const rows=[...data.factual.history,data.factual.pending_match].map(m=>({round:m.round,home:m.home,away:m.away,result:m.result,route:"partidas/r"+m.round,status:m.status==="review"?"EM REVISÃO":m.mode==="simulated"?"SIMULADA / APLICADA":"APLICADA",pending:m.status==="review"}));
 const p=r16Match();
 if(p)rows.push({round:p.round,home:p.home,away:p.away,result:{final_score:{home:p.homeGoals,away:p.awayGoals}},route:"partidas/r16",status:"PRÉVIA PARCIAL",pending:true});
 for(const m of laterMatches())rows.push({...m,route:batchRoute(m),status:"PRÉVIA OCR",pending:true});
 return '<section class="panel history-mini"><div class="panel-title"><h3>Histórico recente</h3>'+link("Ver histórico","historico","secondary small")+'</div><div class="mini-grid">'+rows.slice(-4).reverse().map(m=>'<a class="mini-match" href="#'+text(m.route)+'"><small>R'+m.round+'</small><strong>'+text(abbr[m.home]||m.home)+' '+text(score(m))+' '+text(abbr[m.away]||m.away)+'</strong><span class="mini-state '+(m.pending?"pending":"")+'">'+m.status+'</span></a>').join("")+'</div></section>';
}
function mainView(){
 const r=data.factual.pending_match,n=data.factual.next_match,s=r.standings,f=data.editorial.items[0],q=data.editorial.items[1],p=partial();
 const latest=laterMatches().at(-1), match=latest?storyFor(latest):r16Match();
 const files=latest?latest.files:data.flow.ocr.files, coverRole=["04_estatisticas","05_notas","01_central"].find(role=>files?.some(f=>f.role===role));
 const image=coverRole?(latest?"/carreira-evidencias/"+latest.batch+"/":"/r16-evidencias/")+coverRole:null;
 const cover=globalThis.MLUMatchday?.cover(match,"Última partida · prévia OCR",image,latest?"#"+batchRoute(latest):"#partidas/r16")||"";
 return cover+(match?journey()+latestStandings(latest,p,s):'')+(match?'<details class="panel hub-support"><summary>Revisões anteriores e diagnóstico</summary>':'')+'<div class="two-col hero-grid">'+
 '<section class="panel result-hero" aria-label="Resultado da R15 em revisão"><div class="hero-top"><span class="match-label">RODADA '+r.round+' / FIM DE JOGO</span>'+badge("EM REVISÃO","pending neutral")+'</div><h2>Inter empata em casa</h2><div class="score numeric" aria-label="Placar '+text(score(r))+'">'+text(score(r))+'</div><div class="match-teams">'+text(r.home)+' × '+text(r.away)+'</div><div class="match-date">'+date(r.date)+'  •  resultado confirmado pelos prints</div><div class="hero-foot">'+link("Revisar partida","partidas/r15")+'<span class="mvp-inline">MVP &nbsp; '+text(r.mvp.name)+' &nbsp; '+num(r.mvp.rating,1)+'</span></div></section>'+
 (p?r16Hero(p,true):'<section class="panel next-hero" aria-label="Próximo jogo"><div class="panel-title"><h2>Próximo jogo</h2>'+badge("FORA DE CASA","away")+'</div><div class="next-name">'+text(n.home)+'</div><div class="next-opponent">× '+text(n.away)+'</div><p class="next-time">'+date(n.date)+'  •  '+text(n.time.replace(":00","h"))+'  •  Rodada '+n.round+'</p><p class="next-note">Agenda R15; confirmar na Central da R16.</p>'+link("Ver pré-jogo","partidas")+'</section>')+'</div>'+
 (match?'</details>':latestStandings(latest,p,s)+journey())+
 '<div class="two-col"><div class="stack"><div><h2 class="section-title">O clube hoje</h2><p class="section-subtitle">Notícias, vozes e decisões da jornada.</p></div>'+
 (globalThis.MLUMatchday?.highlights?editorialEdition(globalThis.MLUMatchday.highlights(editorialItems()),image)+link("Todas as notícias","imprensa","secondary small"):
( cycleItems().filter(x=>x.class==="qwen_editorial").slice(0,1).map(cycleNewsCard).join("")+
 cycleItems().filter(x=>x.class==="editorial_reaction").slice(0,1).map(cycleNewsCard).join("")+
 (latest?laterPressCard(laterFact(latest))+laterPressCard(laterResponse(latest)||laterQuestion(latest)):"")+
 (r16Fact()?'<article class="panel news-card">'+badge("PRÉVIA OCR · R16","analysis-tone")+'<h3>'+text(r16Fact().title)+'</h3><p>'+text(r16Fact().text)+'</p><div class="actions">'+link("Revisar R16","partidas/r16","secondary small")+link(r16ResponseItem()?"Rever coletiva R16":"Coletiva R16","coletiva/r16","secondary small")+'</div></article>':"")+
 (r16ResponseItem()?'<article class="panel news-card">'+badge("COLETIVA R16 • FICÇÃO","proposal")+'<h3>'+text(r16ResponseItem().title)+'</h3><p class="quote-text">“'+text(r16ResponseItem().text)+'”</p>'+link("Ver coletiva R16","coletiva/r16","secondary small")+'</article>':"")+
 '<article class="panel news-card">'+badge("FATO • PRINT","fact")+'<h3>'+text(f.title)+'</h3><p>'+text(f.text)+'</p><div class="source">21 jun • R15 • autores dos gols não informados</div></article>'+
 '<article class="panel news-card">'+badge("ANÁLISE • INTERPRETAÇÃO","analysis-tone")+'<h3>'+text(data.flow.analysis.title)+'</h3><p>'+text(data.flow.analysis.text)+'</p><div class="actions">'+link("Ver estatísticas","partidas/r15","secondary small")+'</div></article>'+
 (session.response?'<article class="panel news-card">'+badge("COLETIVA • FICÇÃO DA SESSÃO","proposal")+'<h3>'+text(responseItem().title)+'</h3><p class="quote-text">“'+text(responseItem().text)+'”</p><div class="actions">'+link("Ver coletiva","coletiva")+link("Ver imprensa","imprensa","secondary small")+'</div></article>':
 '<article class="panel news-card">'+badge("PAUTA • NÃO REGISTRADA","proposal")+'<h3>'+text(q.title)+'</h3><p>'+text(q.text)+'</p><div class="actions">'+link("Ver coletiva","coletiva")+'</div></article>')))+
 recentMatches()+'</div>'+
 '<div class="stack hub-side">'+calendarSummary()+storySummary()+targetCard()+trajectoryPanel(true)+relationshipPanel(true)+boardObjectives()+squadPending()+narrativeIndicators()+'<details class="panel hub-details"><summary>Dados oficiais e diagnósticos</summary><div class="stack">'+continuousPanel()+cyclePanel()+officialIndicators()+'</div></details>'+'</div></div>';
}
function matchesTabs(active){
 return '<nav class="tabs" aria-label="Partidas">'+[[partial()?"partidas/r16":"partidas",partial()?"Revisão R16":"Pré-jogo R16"],["partidas/r15","Revisão R15"],["historico","Histórico"]].map(([r,l])=>'<a class="tab" href="#'+r+'" '+(active===r?'aria-current="page"':"")+'>'+l+'</a>').join("")+'</nav>';
}
function preView(){
 if(partial())return partialView();
 const n=data.factual.next_match,r=data.factual.pending_match,focus=allowedFocus();
 return '<section class="panel screen-hero"><div class="hero-top"><span class="match-label">RODADA '+n.round+' / PRÓXIMO JOGO</span>'+badge("FORA DE CASA","away")+'</div><h2>'+text(n.home)+' × '+text(n.away)+'</h2><h3>'+date(n.date)+' • '+text(n.time.replace(":00","h"))+' • agenda da R15</h3><p class="muted">Expectativa pré-jogo: não congelada.</p>'+badge("AGUARDANDO EVIDÊNCIA","pending neutral")+'</section>'+
 '<div class="two-col"><div class="stack"><section class="panel"><h2>Plano para a próxima partida</h2>'+(storySuspended?'<p class="callout">A memória narrativa está suspensa. ' +link("Verificar memória","bastidores","secondary small")+'</p>':"")+'<p class="card-subtitle">Sua intenção tática na narrativa, não uma alteração no Gogosz.</p><div class="focus-options" role="group" aria-label="Foco tático">'+focus.map(f=>'<button type="button" class="focus-option" data-focus="'+text(f.id)+'" aria-pressed="'+(planChoice===f.id)+'">'+text(f.label)+'</button>').join("")+'</div><label class="small muted" for="plan-note">Observação opcional (não é fato do jogo)</label><textarea id="plan-note" maxlength="800" placeholder="Ex.: como pretende organizar a equipe?">'+text(planNote)+'</textarea><div class="actions"><button class="btn" id="save-plan" type="button" '+(!planChoice?"disabled":"")+'>'+(session.plan?"Atualizar plano":"Registrar plano na sessão")+'</button><button class="btn secondary" id="clear-plan" type="button" '+(!session.plan&&!planChoice&&!planNote?"disabled":"")+'>Limpar</button></div>'+sessionNotice()+
 (session.plan?'<div class="draft-preview" data-event-id="'+text(data.flow.plan_id)+'"><strong>'+text(session.plan.label)+'</strong>'+(session.plan.note?'<p>'+text(session.plan.note)+'</p>':"")+'<span class="small muted">Plano narrativo temporário. Não congela expectativa.</span></div>':"")+'</section>'+
 '<section class="panel info-panel"><h2>O que sabemos antes do jogo</h2><p>Último resultado disponível: '+text(r.home)+' '+text(score(r))+' '+text(r.away)+'. A R15 permanece em revisão.</p><p>Classificação conhecida do save após a R15: '+r.standings.position+'º, '+r.standings.points+' pontos.</p><p>Não há escalação, condição de elenco ou classificação do adversário confirmada para a R16.</p>'+link("Rever R15","partidas/r15","secondary")+'</section></div><div class="stack">'+diagnosticCard()+officialIndicators()+'</div></div>'+
 '<div class="return-row actions">'+link("Voltar à Central","central")+link("Ver última partida","partidas/r15","secondary")+'</div>';
}
function statRows(m){
 const labels={"possession_pct":"Posse de bola","shots":"Finalizações","shots_on_target":"Chutes a gol","fouls":"Faltas","offsides":"Impedimentos","corners":"Escanteios","passes":"Passes tentados","passes_completed":"Passes certos","pass_accuracy_pct":"Passes certos (%)","free_kicks":"Cobranças de falta","crosses":"Cruzamentos","interceptions":"Interceptações","tackles":"Desarmes","saves":"Defesas"};
 const stats={...(m.stats||{})};
 if(m.extra_stats)Object.entries(m.extra_stats).forEach(([k,v])=>{if(k!=="source_ref")stats[k]=v});
 if(stats.passes&&stats.passes_completed)stats.pass_accuracy_pct={home:stats.passes_completed.home/stats.passes.home*100,away:stats.passes_completed.away/stats.passes.away*100};
 if(!Object.keys(stats).length)return '<p class="muted">Estatísticas não disponíveis nesta partida. Nenhum valor foi estimado.</p>';
 return '<div class="stats-title"><span>'+text(m.home)+'</span><span>Estatísticas</span><span>'+text(m.away)+'</span></div>'+
 Object.entries(labels).filter(([key])=>stats[key]&&Number.isFinite(stats[key].home)&&Number.isFinite(stats[key].away)).map(([k,l])=>{
   const v=stats[k],den=v.home+v.away,p=den?100*v.home/den:0,q=den?100*v.away/den:0;
   const f=n=>k==="possession_pct"?num(n)+"%":k==="pass_accuracy_pct"?num(n,2)+"%":num(n);
   return '<div class="stat-row"><div class="stat-label"><strong>'+f(v.home)+'</strong><span>'+l+'</span><strong>'+f(v.away)+'</strong></div><div class="stat-bars" aria-hidden="true"><div class="stat-segment"><span data-width="'+p+'"></span></div><div class="stat-segment"><span data-width="'+q+'"></span></div></div></div>';
 }).join("");
}
function evidenceCards(){
 const e=data.factual.pending_match.evidence;
 return '<div class="evidence-grid">'+e.map((v,i)=>'<button class="evidence" data-evidence="'+i+'" type="button"><img src="'+text(v.url)+'" alt="'+text(v.label)+' — captura original da R15" loading="lazy" width="'+v.width+'" height="'+v.height+'"><span>'+text(v.label)+'</span></button>').join("")+'</div>';
}
function playerTables(m){
 return '<p class="card-subtitle">22 notas visíveis; lista parcial. Nenhum gol, assistência ou minuto inferido.</p><div class="two-col">'+["home","away"].map(side=>'<div><h3>'+text(m[side])+'</h3><div class="table-wrap"><table aria-label="Notas '+text(m[side])+'"><thead><tr><th>Nº</th><th>Jogador</th><th class="rating">Nota</th></tr></thead><tbody>'+m.players[side].map(([no,name,rating])=>'<tr><td>'+no+'</td><td>'+text(name)+(side==="home"&&name===m.mvp.name?' <span class="highlight">MVP</span>':"")+'</td><td class="rating '+(side==="home"&&name===m.mvp.name?"highlight":"")+'">'+num(rating,1)+'</td></tr>').join("")+'</tbody></table></div></div>').join("")+'</div>';
}
function standingsTable(m){
 return '<p class="card-subtitle">Primeiros cinco clubes visíveis no print pós-R15. Tabela do save, não histórico calculado pelo MLU.</p><div class="table-wrap"><table aria-label="Classificação do save"><thead><tr><th>Pos</th><th>Clube</th><th>Pts</th><th>J</th><th>V</th><th>E</th><th>D</th><th>GP</th><th>GC</th><th>SG</th></tr></thead><tbody>'+m.standings_detail.clubs.map(c=>'<tr class="'+(c.team==="Internacional"?"club-row":"")+'"><td>'+c.position+'º</td><td>'+text(c.team)+'</td><td><strong>'+c.points+'</strong></td><td>'+c.played+'</td><td>'+c.w+'</td><td>'+c.d+'</td><td>'+c.l+'</td><td>'+c.gf+'</td><td>'+c.ga+'</td><td>'+c.gd+'</td></tr>').join("")+'</tbody></table></div>';
}
function r15View(){
 const r=data.factual.pending_match;
 return matchesTabs("partidas/r15")+
 '<section class="panel screen-hero"><div class="hero-top"><span class="match-label">RODADA 15 / FIM DE JOGO</span>'+badge("EM REVISÃO","pending neutral")+'</div><h2>'+text(r.home)+'  '+text(score(r))+'  '+text(r.away)+'</h2><p class="screen-meta">'+date(r.date)+' • em casa • MVP '+text(r.mvp.name)+' ('+num(r.mvp.rating,1)+')</p><p class="amber">Autores, assistências e minutos dos gols: não informados.</p><p class="footnote">R15 permanece fora do histórico oficial.</p></section>'+
 '<div class="two-col"><div class="stack"><section class="panel"><h2>Estatísticas da partida</h2>'+statRows(r)+'<p class="card-subtitle">Defesas e chutes a gol transcritos como exibidos; não usados para deduzir eventos de gol.</p></section>'+
 '<section class="panel"><h2>Pontuação dos jogadores</h2>'+playerTables(r)+'</section></div>'+
 '<div class="stack"><section class="panel info-panel"><h2>Fontes e ressalvas</h2><p>Placar e dados da tabela: prints originais da R15.</p><p>Expectativa <strong>'+num(r.expectation.points_expected,4)+'</strong>: reconstrução pós-jogo, não pré-jogo congelado.</p><div class="detail-grid"><div class="detail-pair"><span class="label">Inter pré-jogo</span><strong>'+r.pre_match.home_position+'º · '+r.pre_match.home_points+' pts</strong></div><div class="detail-pair"><span class="label">Ferroviária pré-jogo</span><strong>'+r.pre_match.away_position+'º · '+r.pre_match.away_points+' pts</strong></div><div class="detail-pair"><span class="label">Capitão Inter</span><strong>'+text(r.captains.home)+'</strong></div><div class="detail-pair"><span class="label">Capitão visitante</span><strong>'+text(r.captains.away)+'</strong></div></div><p class="green">Indicadores oficiais permanecem na revisão 4.</p>'+link("Abrir coletiva","coletiva")+'</section>'+
 officialIndicators()+'</div></div>'+
 '<section class="panel"><div class="panel-title"><div><h2>Classificação após a R15</h2></div>'+badge("FATO • SAVE","fact")+'</div>'+standingsTable(r)+'</section>' +
 '<section class="panel evidence-section"><div class="panel-title"><div><h2>Evidências originais</h2><p class="card-subtitle">Seis capturas reais · visualização e hashes SHA-256.</p></div></div>'+evidenceCards()+'</section><div class="return-row">'+link("Voltar à Central","central")+'</div>';
}
function officialMatchView(m){
 const sim=m.mode==="simulated";
 return '<section class="panel screen-hero"><div class="hero-top">'+badge("APLICADA","applied")+'<span class="match-label">RODADA '+m.round+'</span></div><h2>'+text(m.home)+' '+text(score(m))+' '+text(m.away)+'</h2><p class="screen-meta">'+date(m.date)+' • '+(m.venue==="away"?"fora de casa":"em casa")+' • '+(sim?"simulada no jogo (registro existente)":"jogada")+'</p><p class="muted">Registro canônico do motor. Nenhuma partida foi reaplicada.</p></section>'+
 '<div class="two-col"><section class="panel"><h2>Estatísticas oficiais</h2>'+statRows(m)+'</section><section class="panel info-panel"><h2>Registro da carreira</h2><p>Expectativa pré-jogo registrada: '+num(m.expectation.points,4)+' pontos.</p><p>Autores e minutos dos gols: '+(m.goals===null?"não informados.":"constam no registro canônico.")+'</p><p>Jogadores no registro: '+(m.player_count===null?"não informados.":m.player_count)+'</p><p class="green">Partida já aplicada no histórico oficial.</p><details><summary>Referências do registro</summary><ul>'+m.sources.map(s=>'<li class="small">'+text(s.id)+'</li>').join("")+'</ul></details></section></div>'+
 '<div class="return-row actions">'+link("Voltar ao histórico","historico")+link("Voltar à Central","central","secondary")+'</div>';
}
function collectiveView(){
 if(storySuspended)return narrativeBlocked();
 const r=data.factual.pending_match,q=data.editorial.items.find(x=>x.id===data.flow.question_id);
 return '<section class="panel screen-hero"><div class="hero-top"><span class="match-label">RODADA 15 / COLETIVA</span>'+badge("PRÉVIA NARRATIVA","proposal")+'</div><h2>'+text(r.home)+' '+text(score(r))+' '+text(r.away)+'</h2><p class="screen-meta">'+date(r.date)+' • em casa • MVP '+text(r.mvp.name)+' ('+num(r.mvp.rating,1)+')</p><p class="footnote">Uma pergunta baseada nas estatísticas confirmadas. R15 não aplicada.</p></section>'+
 '<div class="two-col"><section class="panel question-panel">'+badge("PAUTA EDITORIAL • FICÇÃO","proposal")+'<h2>'+text(q.title)+'</h2><p class="muted">Você responde como Fábio Matias; a publicação aparecerá no feed narrativo.</p><label class="small muted" for="answer">Sua resposta</label><textarea id="answer" maxlength="2000" placeholder="Escreva a resposta do treinador…">'+text(draft)+'</textarea><div class="hero-foot"><div class="actions"><button class="btn" id="publish-answer" type="button" '+(!draft.trim()?"disabled":"")+'>'+(session.response?"Atualizar no feed":"Publicar no feed da sessão")+'</button><button class="btn secondary" id="preview-answer" type="button" '+(!draft.trim()?"disabled":"")+'>Pré-visualizar resposta</button><button class="btn secondary" id="clear-answer" type="button" '+(!draft&&!preview?"disabled":"")+'>Limpar rascunho</button></div><span id="char-count" class="small muted">'+draft.length+'/2000</span></div><p class="small muted">Não envia ao servidor, não muda os indicadores. '+(storyPersist?"Memória ativa: "+memoryState()+".":"A publicação fica somente nesta aba.")+'</p>'+sessionNotice()+
 (preview!==null?'<div class="draft-preview" id="draft-preview" tabindex="-1"><strong>Rascunho da resposta • não publicado</strong><p>'+text(preview)+'</p></div>':"")+
 (session.response?'<div class="draft-preview published" data-event-id="'+text(data.flow.response_id)+'"><strong>Declaração fictícia do treinador • publicada na sessão</strong><p>'+text(session.response.text)+'</p><div class="actions">'+link("Abrir imprensa","imprensa","secondary small")+'<button class="btn secondary small" id="withdraw-answer" type="button">Retirar do feed</button></div></div>':"")+'</section>'+
 '<div class="stack"><section class="panel info-panel"><h2>Contexto da pergunta</h2>'+badge("ANÁLISE • INTERPRETAÇÃO","analysis-tone")+'<p>'+text(data.flow.analysis.text)+'</p><p class="green">Indicadores oficiais permanecem na revisão 4.</p>'+link("Ver evidências da partida","partidas/r15","secondary")+'</section>'+officialIndicators()+'</div></div>'+
 '<div class="return-row actions">'+link("Preparar a R16","partidas")+'<button class="btn secondary" id="defer-answer" type="button" '+(session.response?"disabled":"")+'>Deixar coletiva para depois</button>'+link("Voltar à Central","central","secondary")+'</div>';
}
function filterControls(which,items,active){
 return '<div class="filter-group" role="group" aria-label="Filtros">'+items.map(([id,label])=>'<button type="button" data-filter="'+which+'" data-value="'+id+'" aria-pressed="'+(active===id)+'">'+label+'</button>').join("")+'</div>';
}
function pressView(){
 const rawItems=editorialItems();
 const items=(globalThis.MLUMatchday?.chronology(rawItems)||rawItems).filter(x=>feedFilter==="all"||x.class===feedFilter||(feedFilter==="fact"&&["ocr_fact","continuous_fact"].includes(x.class))||(feedFilter==="editorial_proposal"&&["r16_question","continuous_question","qwen_editorial"].includes(x.class))||(feedFilter==="session_response"&&["r16_response","continuous_response","dialogue_response"].includes(x.class))||(feedFilter==="storylet"&&x.class==="reaction")||(feedFilter==="torcida"&&x.class==="editorial_reaction")||(feedFilter==="diretoria"&&globalThis.MLUMatchday?.kind(x)==="board")||(feedFilter==="mercado"&&globalThis.MLUMatchday?.kind(x)==="market")||(feedFilter==="elenco"&&!!x.squadPlayer));
 const page=archivePage("feed",items),used=new Set();
 return filterControls("feed",[["all","Todos"],["fact","Fatos"],["analysis","Análise"],["editorial_proposal","Pautas"],["session_response","Coletiva"],["storylet","Bastidores"],["torcida","Torcida"],["diretoria","Diretoria"],...(rawItems.some(x=>x.squadPlayer)?[["elenco","Elenco"]]:[]),...(rawItems.some(x=>globalThis.MLUMatchday?.kind(x)==="market")?[["mercado","Mercado"]]:[])],feedFilter)+
 '<div class="feed-list">'+(page.rows.length?page.rows.map(item=>globalThis.MLUMatchday?.evidenceRole?editorialCard(item,used):["qwen_editorial","editorial_reaction"].includes(item.class)?cycleNewsCard(item):item.class.startsWith("continuous_")?laterPressCard(item):item.class==="reaction"?'<article class="panel news-card" data-event-id="'+text(item.id)+'">'+badge("REPERCUSSÃO • FICÇÃO","proposal")+'<h2>'+text(item.title)+'</h2><p>'+text(item.text)+'</p><p class="small muted">Critério narrativo: '+text(item.target)+'</p><div class="source">'+date(item.date)+' • consequência da decisão</div>'+link("Ver bastidores","bastidores","secondary small")+'</article>':item.class==="storylet"?'<article class="panel news-card" data-event-id="'+text(item.id)+'">'+badge("BASTIDORES • FICÇÃO","proposal")+'<h2>'+text(item.title)+'</h2><p>'+text(item.text)+'</p><div class="source">'+date(item.date)+' · '+text(narrativeStatus(item.story))+'</div>'+link("Ver acontecimento","bastidores","secondary small")+'</article>':item.class==="ocr_fact"?'<article class="panel feed-feature" data-event-id="'+text(item.id)+'"><button type="button" class="feed-img" data-r16-screen="04_estatisticas" aria-label="Abrir estatísticas R16"><img src="/r16-evidencias/04_estatisticas" alt="Captura real das estatísticas R16"></button><div class="feed-content">'+badge("PRÉVIA OCR • NÃO APLICADA","analysis-tone")+'<h2>'+text(item.title)+'</h2><p>'+text(item.text)+'</p>'+link("Ver partida","partidas/r16","secondary small")+'</div></article>':["r16_question","r16_response"].includes(item.class)?'<article class="panel news-card" data-event-id="'+text(item.id)+'">'+badge(item.class==="r16_question"?"PAUTA EDITORIAL R16":"COLETIVA R16 • FICÇÃO","proposal")+'<h2>'+text(item.title)+'</h2><p>'+text(item.text)+'</p>'+link("Ver coletiva R16","coletiva/r16","secondary small")+'</article>':item.class==="fact"?
 '<article class="panel feed-feature" data-event-id="'+text(item.id)+'"><button type="button" class="feed-img" data-evidence="4" aria-label="Abrir print das notas"><img src="/evidencias/notas.webp" alt="Captura original das notas da R15"></button><div class="feed-content">'+badge("FATO • PRINT","fact")+'<h2>'+text(item.title)+'</h2><p>'+text(item.text)+'</p><div class="source">'+date(item.date)+' • R15 • imagem de evidência</div><div class="actions">'+link("Ver partida","partidas/r15","secondary small")+'</div></div></article>':
 '<article class="panel news-card" data-event-id="'+text(item.id)+'">'+badge(item.class==="analysis"?"ANÁLISE • INTERPRETAÇÃO":item.class==="session_response"?"COLETIVA • FICÇÃO DA SESSÃO":session.response?"PAUTA RESPONDIDA NA SESSÃO":session.deferred?"PAUTA ADIADA":"PAUTA EDITORIAL • PRÉVIA",item.class==="analysis"?"analysis-tone":"proposal")+'<h2>'+text(item.title)+'</h2><p class="quote-text">'+(item.class==="session_response"?"“"+text(item.text)+"”":text(item.text))+'</p>'+
 (item.class==="session_response"?'<p class="small muted">Resposta escrita pelo operador na função de treinador. '+text(item.question)+'</p>':"")+'<div class="actions">'+link(item.class==="analysis"?"Ver estatísticas":item.class==="session_response"||session.response?"Rever coletiva":"Responder na coletiva",item.class==="analysis"?"partidas/r15":"coletiva",item.class==="analysis"?"secondary":"")+'</div></article>').join(""):'<div class="panel empty-state"><h2>Nenhum item neste filtro</h2><p>As publicações aparecem quando há conteúdo para esta categoria.</p>'+link("Abrir coletiva","coletiva","secondary")+'</div>')+'</div>'+archiveNav("feed",page)+
 '<div class="return-row actions">'+link("Voltar à Central","central","secondary")+link(r16Match()?"Acompanhar continuidade":"Preparar próximo jogo",r16Match()?"bastidores":"partidas")+'</div>';
}
function sessionHistory(){
 const events=sessionTimeline();
 const records=globalThis.MLUMatchday?.chronology(events)||events.sort((a,b)=>String(b.date).localeCompare(String(a.date)));
 const page=archivePage("timeline",records);
 const groups=globalThis.MLUMatchday?.groups(page.rows)||[{date:"",rows:page.rows}];
 return '<section class="panel session-history"><div class="panel-title"><div><h2>Linha do tempo narrativa</h2><p class="card-subtitle">Registros de mercado informados pelo jogador e situações fictícias, independentes do histórico oficial.</p></div>'+badge(storyPersist?"FICÇÃO / MEMÓRIA LOCAL":"FICÇÃO / SESSÃO","proposal")+'</div>'+
 (records.length?'<div class="session-records md-timeline">'+groups.map(g=>'<h3 class="md-day">'+text(g.date?date(g.date):"Registros")+'</h3>'+g.rows.map(x=>'<article class="session-record md-event" data-format="'+globalThis.MLUMatchday.format(x)+'" data-kind="'+(globalThis.MLUMatchday?.kind(x)||"news")+'" data-event-id="'+text(x.id)+'"><div><small>'+date(x.date)+' • '+text(globalThis.MLUMatchday.desk(x).section+" · "+globalThis.MLUMatchday.desk(x).source+(x.actor?" · "+x.actor.name+" (simulado)":""))+'</small><h3>'+text(x.title)+'</h3><p class="'+(/response/.test(x.class||"")?"quote-text":"md-event-text")+'">'+text(x.text)+'</p>'+(x.note?'<p class="small muted">'+text(x.note)+'</p>':"")+'</div>'+link("Rever",x.handoff?"preparacao":x.squadPlayer?"elenco":x.marketSource||x.marketDeal?"mercado":["storylet","reaction"].includes(x.class)?"bastidores":["continuous_response","continuous_question"].includes(x.class)?"coletiva/lote/"+x.batch:["r16_response","r16_question"].includes(x.class)?"coletiva/r16":x.class==="session_plan"?"partidas":["qwen_editorial","editorial_reaction"].includes(x.class)?"imprensa":"coletiva","secondary small")+'</article>').join("")).join("")+'</div>':'<p class="muted">Nenhuma declaração ou plano registrado nesta sessão.</p>')+archiveNav("timeline",page)+'</section>';
}
function consequencePanel(){
 const r=storyReactions()[0];if(!r)return "";
 return '<section class="panel reaction-panel"><div class="panel-title"><h2>Repercussão da decisão</h2>'+badge("FICÇÃO","proposal")+'</div><h3>'+text(r.title)+'</h3><p>'+text(r.text)+'</p><div class="actions">'+link("Ver imprensa","imprensa","secondary small")+'</div></section>';
}
function nextEvidencePanel(){
 const m=storyModel?.latest,e=storyModel?.active?.[0];
 if(!m)return "";
 const last=(storyModel.log||[]).filter(x=>["followup","reopened","expired"].includes(x.phase)).at(-1);
 return '<section class="panel next-evidence-panel"><h2>Próxima pauta</h2><div class="next-evidence-body"><span class="small muted">Última evidência disponível</span><strong>'+text("R"+m.round+" · "+m.homeGoals+"–"+m.awayGoals+" · "+date(m.date))+'</strong>'+
 (e?.status==="monitoring"?'<div class="story-decision"><span class="small muted">Critério registrado</span><p><strong>'+text(e.decision.target)+'</strong></p>'+commitmentProgress(e)+'<p>Aguardando o próximo resultado com evidência.</p></div>':e?.status==="open"?'<p>Responda à pauta atual. Uma nova partida pode alterar a prioridade ou retomá-la.</p>':'<p>Nenhuma nova pauta é criada até chegar outra partida real.</p>')+
 (last?'<p class="small muted">'+text(last.title+" — "+last.text)+'</p>':"")+
 '<p class="footnote">Não há agenda, resultado ou data futura presumida. Nenhum clique avança o calendário.</p><p class="footnote">Use Importar / acompanhar na Central para ler a próxima partida real.</p></div></section>';
}
async function showReplayAudit(){
 const el=$("#replay-audit");if(!el)return;
 try{
   const r=await fetch("/api/continuity/audit",{cache:"no-store"}),a=await r.json();
   if(!r.ok)throw Error(a.error||"Auditoria indisponível");
   if(!$("#replay-audit"))return;
   $("#replay-audit").textContent=a.status==="verified"?"Replay confirmado no servidor · "+a.decisions+" decisões · "+a.evaluations.length+" avaliações · "+a.pending_refs+" novas referências a anexar":a.status==="disabled"?"Diário não ativado.":a.reason||"Replay bloqueado.";
 }catch(e){el.textContent=e.message;}
}
function backstageView(){
 const model=storyModel, active=model?.active||[], closed=model?.closed||[];
 return '<div class="two-col"><div class="stack">'+(active.length?active.map(storyEventCard).join(""):'<section class="panel empty-state">'+badge("FICÇÃO · SANDBOX","proposal")+'<h2>'+(storySuspended?"Memória narrativa suspensa":"Nenhum acontecimento ativo")+'</h2><p>'+(storySuspended?text(storyNotice):"A regra não força um acontecimento a cada partida. O sistema reavalia quando novas evidências reais chegam.")+'</p></section>')+
 (closed.length?'<section class="panel"><details><summary>Pautas encerradas ('+closed.length+')</summary>'+closed.map(e=>'<div class="issue-item"><strong>'+text(e.title)+'</strong><p>'+text(narrativeStatus(e))+' · '+date(e.lastDate)+'</p></div>').join("")+'</details></section>':'')+
 targetCard()+consequencePanel()+handoffCases()+marketPending()+squadPending()+sessionHistory()+'</div><div class="stack">'+calendarSummary()+trajectoryPanel()+relationshipPanel()+boardObjectives()+nextEvidencePanel()+storyMemoryCard()+'<section class="panel"><h2>Validação da continuidade</h2><p id="replay-audit" role="status">Consultando replay do diário…</p></section>'+'<section class="panel"><h2>Regras de continuidade</h2><p>Uma pauta de decisão ativa por vez; a diretoria pode acompanhar metas sem criar outra decisão. Repetição limitada pelo intervalo de cada pauta. A prioridade diminui com os dias da carreira; novas partidas comprovadas resolvem ou reabrem pendências.</p><p class="footnote">As metas e consequências seguem regras locais; Qwen pode redigir perguntas e opiniões fictícias em uma única edição por partida. A data do Windows e cliques não avançam a carreira.</p></section>'+officialIndicators()+narrativeIndicators()+'</div></div>';
}
function historyView(){
 const matches=[...data.factual.history,data.factual.pending_match].reverse().filter(m=>historyFilter==="all"||m.status===historyFilter),p=partial();
 const resultRows=[...(historyFilter!=="applied"?laterMatches().slice().reverse().map(m=>'<a class="history-row" href="#'+batchRoute(m)+'"><span class="row-round">Rodada '+m.round+'</span><div class="row-head"><strong>'+text(m.home)+' × '+text(m.away)+'</strong><span class="muted small">'+date(m.date)+' · Lote '+text(m.batch)+' · não aplicada</span></div><div class="row-result"><span>'+text(score(m))+'</span>'+badge("PRÉVIA OCR","pending")+'</div></a>'):[]),...[(p&&historyFilter!=="applied"?'<a class="history-row" href="#partidas/r16"><span class="row-round">Rodada 16</span><div class="row-head"><strong>'+text(p.context.home||"Mandante a conferir")+' × '+text(p.context.away||"Visitante a conferir")+'</strong><span class="muted small">Diagnóstico OCR parcial · não aplicada</span></div><div class="row-result"><span>'+text(p.score?p.score.home+" – "+p.score.away:"A conferir")+'</span>'+badge("PRÉVIA PARCIAL","pending")+'</div></a>':"")].filter(Boolean),...matches.map(m=>'<a class="history-row" data-match-id="'+text(m.match_id)+'" href="#partidas/r'+m.round+'"><span class="row-round">Rodada '+m.round+'</span><div class="row-head"><strong>'+text(m.home)+' × '+text(m.away)+'</strong><span class="muted small">'+date(m.date)+' • '+(m.venue==="away"?"Fora":"Casa")+' • '+(m.mode==="simulated"?"Simulada no jogo":"Jogo disputado")+'</span></div><div class="row-result"><span>'+text(score(m))+'</span>'+badge(m.status==="applied"?"APLICADA":"EM REVISÃO",m.status==="applied"?"applied":"pending")+'</div></a>')];
 const page=archivePage("history",resultRows);
 return filterControls("history",[["all","Todas"],["applied","Aplicadas (2)"],["review","Em revisão ("+(1+Number(!!p)+laterMatches().length)+")"]],historyFilter)+
  '<div class="history-list">'+page.rows.join("")+'</div>'+archiveNav("history",page)+

 '<p class="callout return-row">A R15 é um resultado real comprovado, mas ainda não está aplicada. A R16 e as novas partidas são prévias OCR separadas, não aplicadas.</p>'+calendarHistory()+sessionHistory();
}
function applyGeometry(){
 document.querySelectorAll("[data-rgb]").forEach(x=>{const c=x.dataset.rgb.split(",").map(Number);if(c.length===3&&c.every(v=>Number.isInteger(v)&&v>=0&&v<=255))x.style.backgroundColor="rgb("+c.join(",")+")"});
 document.querySelectorAll("[data-marker]").forEach(x=>{x.style.left=Math.min(100,Math.max(0,Number(x.dataset.marker)))+"%"});
 document.querySelectorAll("[data-roi]").forEach(x=>{const b=x.dataset.roi.split(",").map(Number);if(b.length===4&&b.every(Number.isFinite)){x.style.left=100*b[0]/1920+"%";x.style.top=100*b[1]/1080+"%";x.style.width=100*(b[2]-b[0])/1920+"%";x.style.height=100*(b[3]-b[1])/1080+"%";}});
 document.querySelectorAll("[data-width]").forEach(x=>{x.style.width=Math.min(100,Math.max(0,Number(x.dataset.width)))+"%"});
}
function normalizedRoute(){
 const raw=location.hash.slice(1);
 if(/^(?:partidas|coletiva)\/lote\/(?:[0-9]{3}|[1-9][0-9]{3,11})$/.test(raw)||raw==="importacoes")return raw;
 return ["central","partidas","partidas/r13","partidas/r14","partidas/r15","partidas/r16","imprensa","coletiva","coletiva/r16","bastidores","historico","mercado","elenco","agenda","preparacao"].includes(raw)?raw:"central";
}
function render(){
 if(!data)return;
 route=normalizedRoute();
 if(route==="importacoes"){header("Importações","Capturas reais · diagnóstico separado · sem commit.","importacoes");view.innerHTML=importsView();void refreshQueue();}
 else if(route.includes("/lote/")){
   const m=laterByBatch(route.split("/").at(-1));const collective=route.startsWith("coletiva");
   header(m?(collective?"Coletiva da Rodada ":"Revisão da Rodada ")+m.round:"Lote indisponível","Prévia OCR · sandbox",collective?"imprensa":"partidas");
   view.innerHTML=m?(collective?laterCollectiveView(m):laterMatchView(m)):'<section class="panel"><p>Não há prévia coerente neste lote.</p>'+link("Ver importações","importacoes")+'</section>';
 }else if(route==="coletiva/r16"){
   header("Coletiva da Rodada 16","Pergunta editorial • ficção da sessão.","imprensa");view.innerHTML=r16CollectiveView();
 }else if(route==="partidas/r16"||(route==="partidas"&&partial())){
   header("Revisão da Rodada 16","Diagnóstico parcial real • sem compromisso oficial.","partidas");view.innerHTML=partialView();
 }else if(route.startsWith("partidas/r")){
   const round=Number(route.slice(-2)),m=round===15?data.factual.pending_match:data.factual.history.find(x=>x.round===round);
   if(!m){header("Partida não encontrada","Nenhuma partida foi inventada.","partidas");view.innerHTML='<div class="panel">Registro indisponível.</div>';return;}
   if(round===15)session.reviewSeen=true;
   header(round===15?"Revisão da Rodada 15":"Rodada "+round,round===15?"Resultado confirmado • prévia não aplicada.":"Registro oficial existente • somente leitura.","partidas");
   view.innerHTML=round===15?r15View():officialMatchView(m);
 }else{
   header(...titles[route]);
   const renderers={central:mainView,preparacao:preparationView,agenda:agendaView,elenco:squadView,mercado:marketView,partidas:preView,imprensa:pressView,coletiva:collectiveView,bastidores:backstageView,historico:historyView};
   view.innerHTML=renderers[route]();
 }
 applyGeometry();
 if(route==="bastidores")void showReplayAudit();
}
async function loadView(navigate=true){
 const seq=++generation;
 try{
   const response=await fetch("/api/career",{cache:"no-store",credentials:"same-origin"});
   const body=await response.json();
   if(!response.ok)throw Error(body.error||"Falha de integridade.");
   if(seq!==generation)return;
   data=body;await readFileMemory();if(seq!==generation)return;syncReview();storySync();integrityLabels();render();
   // Opt-in already recorded by the existing diary; anchor an appended source
   // exactly once, without changing pre-existing choices or replies.
   if(fileActive&&!filePending&&!fileConflict&&!storySuspended&&!memoryDirty&&fileRaw){
     const saved=JSON.parse(fileRaw);
     if(saved.refs.length<currentContext().refs.length&&memoryEngine.compatible(saved,currentContext()))await writeFileMemory(rawCurrent());
   }
   if(navigate){window.scrollTo(0,0);$("#conteudo").focus({preventScroll:true});}
 }catch(err){
   if(seq!==generation)return;
   data=null;$("#rail-revision").textContent="Integridade não confirmada";$("#source-label").textContent="Falha na leitura";
   header("Central bloqueada","Nenhum dado será apresentado sem a validação da base.","central");
   view.innerHTML='<section class="panel error-panel" role="alert"><h2>Integridade não confirmada</h2><p>'+text(err.message)+'</p><p>Confira os arquivos congelados. Nenhum commit foi realizado.</p><div><button type="button" class="btn secondary" data-retry>Revalidar</button></div></section>';
 }
}
function evidenceModal(i){
 const es=data.factual.pending_match.evidence;
 if(!Number.isInteger(i)||!es[i])return;
 const e=es[i];modalIndex=i;
 if(!modal.open)modalReturn=document.activeElement;
 $("#modal-title").textContent=e.label+" · R15";
 $("#modal-body").innerHTML='<img class="modal-image" src="'+text(e.url)+'" alt="'+text(e.label)+' — R15" width="'+e.width+'" height="'+e.height+'"><div class="modal-meta"><p class="small">'+text(e.filename)+' • '+e.width+'×'+e.height+'</p><div class="hash">SHA-256: '+text(e.sha256)+'</div><p class="small muted">Captura original fornecida pelo usuário; transcrição visual, não OCR desta versão.</p></div><div class="modal-nav"><button class="btn secondary small" type="button" data-evidence="'+(i-1)+'" '+(i===0?"disabled":"")+'>Anterior</button><span class="small muted">'+(i+1)+' de '+es.length+'</span><button class="btn secondary small" type="button" data-evidence="'+(i+1)+'" '+(i===es.length-1?"disabled":"")+'>Próxima</button></div>';
 if(!modal.open)modal.showModal();
 modal.scrollTop=0;$("#close-modal").focus();
}
async function viewIntegrity(){
 modalReturn=document.activeElement;modalIndex=-1;
 $("#modal-title").textContent="Integridade local";$("#modal-body").innerHTML='<p>Conferindo hashes…</p>';if(!modal.open)modal.showModal();
 try{
   const r=await fetch("/api/career",{cache:"no-store"}),b=await r.json();
   if(!r.ok)throw Error(b.error);
   const i=b.integrity;
   if(!modal.open||modalIndex!==-1)return;
   $("#modal-body").innerHTML='<p class="green">'+text(i.label)+'</p><div class="table-wrap"><table class="integrity-table"><tbody><tr><td>Revisão</td><td>'+i.revision+'</td></tr><tr><td>Jogos aplicados</td><td>'+i.applied_matches+'</td></tr><tr><td>Fontes conferidas</td><td>'+text(i.checked.join(" • "))+'</td></tr><tr><td>SHA-256 referência</td><td class="hash">'+text(i.reference_sha256)+'</td></tr><tr><td>SHA-256 oficial local</td><td class="hash">'+text(i.official_sha256||"Não verificado neste modo")+'</td></tr><tr><td>Operações de escrita de estado</td><td>Desabilitadas</td></tr><tr><td>OCR / Ollama</td><td>OCR sob solicitação / Qwen opcional por prévia aceita, sem retry</td></tr></tbody></table></div><p class="small muted">Hashes detectam alteração persistente nos arquivos protegidos; não são auditoria de todas as escritas do sistema operacional.</p>';
 }catch(err){$("#modal-body").textContent="Bloqueado: "+err.message; await loadView(false);}
}
document.addEventListener("click",e=>{
 if(partial()&&(route==="partidas/r16"||route==="partidas")&&e.isTrusted&&e.target.closest("button,a,summary,select")){
   reviewSession.actions++;
   document.querySelectorAll("[data-r16-action-count]").forEach(el=>{el.textContent=reviewSession.actions});
 }
 const skip=e.target.closest("a.skip-link");
 if(skip){e.preventDefault();$("#conteudo").focus();return;}
 const btn=e.target.closest("button");
 if(!btn||btn.disabled)return;
 if(btn.dataset.handoffCase&&btn.dataset.handoffChoice){void saveHandoff(btn.dataset.handoffCase,btn.dataset.handoffChoice);return}
 if(btn.id==="aux-read"){void readAux();return}
 if(["aux-agenda","aux-market","aux-squad"].includes(btn.id)){chooseAux({"aux-agenda":"agenda","aux-market":"mercado","aux-squad":"elenco"}[btn.id]);return}
 if(btn.dataset.calendarLink){void confirmCalendarLink(btn.dataset.calendarLink);return}
 if(btn.id==="agenda-save"){void saveAgenda();return}
 if(btn.id==="agenda-new"||btn.dataset.agendaEdit){agendaEdit=btn.dataset.agendaEdit||null;auxFor="";agendaMessage="";render();return}
 if(btn.id==="squad-save"){void saveSquad();return}
 if(btn.id==="squad-edit"){squadPlayer=$("#squad-select").value;render();return}
 if(btn.id==="market-save"){void saveMarket();return}
 if(btn.id==="market-select"){chooseMarket();return}
 if(btn.id==="refresh-ocr"){loadView(false);return}
 if(btn.id==="save-captures"||btn.id==="save-process"){void saveCaptures(btn.id==="save-process");return}
 if(btn.id==="process-captures"){void processCaptures();return}
 if(btn.id==="confirm-core"){void confirmCore(btn.dataset.batch);return}
 if(btn.hasAttribute("data-retry")){loadView();return}
 if(btn.id==="close-modal"){modal.close();return}
 if(btn.id==="integrity-link"){viewIntegrity();return}
 if(!data)return;
 const memoryMutation=btn.dataset.storyEvent||btn.dataset.focus||btn.dataset.r16Statement!==undefined||["file-memory","retry-file-memory","verify-file-memory","disable-file-memory","story-memory","legacy-memory","discard-memory","publish-next","withdraw-next","publish-r16","withdraw-r16","publish-answer","withdraw-answer","defer-answer","save-plan","clear-plan"].includes(btn.id);
 if(memoryMutation&&(filePending||fileConflict))return;
 if(btn.id==="file-memory"||btn.id==="retry-file-memory"){activateFileMemory();return}
 if(btn.id==="verify-file-memory"){void verifyFileMemory();return}
 if(btn.id==="disable-file-memory"){void writeFileMemory(null,"disable");return}
 if(btn.dataset.storyEvent&&btn.dataset.storyChoice){chooseStory(btn.dataset.storyEvent,btn.dataset.storyChoice);return}
 if(btn.id==="story-memory"){changeStoryMemory();return}
 if(btn.id==="legacy-memory"){recoverLegacy();return}
 if(btn.id==="discard-memory"){discardMemory();return}
 if(btn.id==="cancel-discard"){discardArmed=false;render();return}
 if(storySuspended&&(btn.dataset.r16Statement!==undefined||btn.dataset.focus||["publish-r16","withdraw-r16","publish-answer","withdraw-answer","defer-answer","save-plan","clear-plan"].includes(btn.id)))return;
 if((btn.id==="publish-next"||btn.id==="withdraw-next")&&!storySuspended&&!filePending){
   const m=laterByBatch(btn.dataset.batch);if(!m)return;
   if(btn.id==="publish-next"){
     const value=String(nextDrafts[m.match_id]||"").trim();if(!value)return;
     nextResponses=[...nextResponses.filter(x=>x.match!==m.match_id),{match:m.match_id,text:value}];
     storyNotice="Coletiva publicada no sandbox.";
   }else{nextResponses=nextResponses.filter(x=>x.match!==m.match_id);storyNotice="Coletiva retirada da narrativa.";}
   saveStory();render();return;
 }
 if(btn.dataset.r16Statement!==undefined&&r16Match()){
   const options=["Vamos priorizar a organização da equipe e trabalhar para melhorar no próximo jogo.","Quero valorizar o trabalho coletivo e manter a concentração.","Vamos avaliar o desempenho com calma antes de tomar decisões."];
   const selected=options[Number(btn.dataset.r16Statement)];if(selected){r16Draft=selected;render()}return
 }
 if(btn.id==="publish-r16"&&r16Match()&&r16Draft.trim()){
   r16Response={match:r16Match().id,text:r16Draft.trim()};storyNotice="Coletiva publicada na narrativa.";saveStory();render();return
 }
 if(btn.id==="withdraw-r16"){r16Response=null;storyNotice="Declaração R16 retirada do feed narrativo.";saveStory();render();return}
 if(partial()){
   const p=partial();
   const id=btn.dataset.r16Crop||btn.dataset.r16Confirm||btn.dataset.r16Null||btn.dataset.r16Undo;
   const f=id&&partialFields(p).find(x=>x.id===id);
   if(btn.dataset.r16Screen){r16Modal(btn.dataset.r16Screen);return}
   if(f&&btn.dataset.r16Crop){r16Modal(f.role,f.id);return}
   if(f&&p.review_fields.some(x=>x.id===id)){
     if(btn.dataset.r16Undo){delete reviewSession.decisions[id];render();return}
     if(btn.dataset.r16Null){reviewSession.decisions[id]={value:null};render();return}
     if(btn.dataset.r16Confirm){
       const sel=btn.closest(".r16-review-row")?.querySelector("select");
       if(sel&&sel.value!==""&&Number.isInteger(Number(sel.value))&&f.options[Number(sel.value)]!==undefined){
         reviewSession.decisions[id]={value:f.options[Number(sel.value)]};render();
       }else if(sel){sel.focus();}return;
     }
   }
 }
 if(btn.hasAttribute("data-evidence")){evidenceModal(Number(btn.dataset.evidence));return}
 if(btn.dataset.archive&&Object.hasOwn(archivePages,btn.dataset.archive)){archivePages[btn.dataset.archive]=Math.max(0,Number(btn.dataset.page)||0);render();document.querySelector('[data-archive="'+btn.dataset.archive+'"]')?.focus();return}
 if(btn.dataset.filter==="feed"&&["all","fact","analysis","editorial_proposal","session_response","storylet","torcida","diretoria","mercado","elenco"].includes(btn.dataset.value)){feedFilter=btn.dataset.value;archivePages.feed=0;render();document.querySelector('[data-filter="feed"][data-value="'+feedFilter+'"]')?.focus();return}
 if(btn.dataset.filter==="history"&&["all","applied","review"].includes(btn.dataset.value)){historyFilter=btn.dataset.value;archivePages.history=0;render();document.querySelector('[data-filter="history"][data-value="'+historyFilter+'"]')?.focus();return}
 if(btn.id==="preview-answer"&&draft.trim()){preview=draft.trim();render();$("#draft-preview")?.focus();return}
 if(btn.id==="clear-answer"){draft="";preview=null;notice="Rascunho limpo; a publicação anterior, se houver, continua no feed.";render();$("#answer")?.focus();return}
 if(btn.id==="publish-answer"&&draft.trim()){
   session.response={text:draft.trim(),id:data.flow.response_id};session.deferred=false;session.reviewSeen=true;preview=null;notice="Resposta publicada no feed e na linha do tempo narrativa.";saveStory();render();$("#publish-answer")?.focus();return
 }
 if(btn.id==="withdraw-answer"){session.response=null;notice="Publicação retirada da narrativa.";saveStory();render();$("#answer")?.focus();return}
 if(btn.id==="defer-answer"&&!session.response){session.deferred=true;session.reviewSeen=true;saveStory();location.hash="#partidas";return}
 if(btn.dataset.focus&&allowedFocus().some(x=>x.id===btn.dataset.focus)){planChoice=btn.dataset.focus;notice="";render();document.querySelector('[data-focus="'+planChoice+'"]')?.focus();return}
 if(btn.id==="save-plan"){const f=allowedFocus().find(x=>x.id===planChoice);if(!f)return;session.plan={id:data.flow.plan_id,label:f.label,focus:f.id,note:planNote.trim()};notice="Plano registrado na linha do tempo narrativa. Nenhum efeito no jogo.";saveStory();render();$("#save-plan")?.focus();return}
 if(btn.id==="clear-plan"){session.plan=null;planChoice="";planNote="";notice="Plano removido da narrativa.";saveStory();render();return}
});
document.addEventListener("input",e=>{
 if(e.target.dataset?.handoffAnswer)handoffDrafts[e.target.dataset.handoffAnswer]=e.target.value.slice(0,1000);
 if(e.target.id==="qwen-import"){useQwen=!!e.target.checked;}
 if(e.target.id==="capture-bulk"){fillNamedCaptures();}
 if(e.target.id==="next-answer"){const m=laterByBatch(route.split("/").at(-1));if(m){nextDrafts[m.match_id]=e.target.value.slice(0,1000);$("#publish-next").disabled=!nextDrafts[m.match_id].trim()||filePending;}}
 if(e.target.id==="r16-answer"){r16Draft=e.target.value.slice(0,1000);$("#publish-r16").disabled=!r16Draft.trim()}
 if(e.target.id==="answer"){
   draft=e.target.value.slice(0,2000);
   if(preview!==null){preview=null;$("#draft-preview")?.remove?.();}

   $("#char-count").textContent=draft.length+"/2000";$("#preview-answer").disabled=!draft.trim();$("#publish-answer").disabled=!draft.trim();$("#clear-answer").disabled=!draft&&!preview;
 }
 if(e.target.id==="plan-note"){planNote=e.target.value.slice(0,800);$("#clear-plan").disabled=!session.plan&&!planChoice&&!planNote;}
});
modal.addEventListener("close",()=>{modalIndex=-1;modalReturn?.focus();modalReturn=null;});
window.addEventListener("storage",e=>{
 if(!data||fileActive||fileRevision!==null||e.key!==storyKey()||e.newValue===memoryRaw)return;
 memoryConflict=true;storyNotice="Outra aba alterou a memória. Nenhum conteúdo será sobrescrito; reabra a Central para recuperar o diário salvo.";render();
});
window.addEventListener("beforeunload",e=>{if(filePending||fileActive&&memoryDirty){e.preventDefault();e.returnValue="";}});
window.addEventListener("hashchange",()=>{if(modal.open)modal.close();notice="";loadView()});
loadView(false);
