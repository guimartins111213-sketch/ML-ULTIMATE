"use strict";
// Real HTTP + real filesystem + JS contexts. DOM minimal, not Chromium.
// R16 test projection is transcribed from the real screenshots only.
const A=require("node:assert/strict"),vm=require("node:vm"),fs=require("node:fs"),path=require("node:path"),base=path.resolve(__dirname,".."),url=process.argv[2];
const scripts=["storylets.js","narrative_memory.js","matchday.js","app.js"].map(n=>fs.readFileSync(path.join(base,"web",n),"utf8"));
const get=async()=>await (await fetch(url+"/api/narrative-memory")).json();
const delay=()=>new Promise(r=>setTimeout(r,15));
async function boot(){
 const els=new Map(),h={},location={hash:"#bastidores"};
 const el=s=>{if(!els.has(s))els.set(s,{style:{},dataset:{},innerHTML:"",textContent:"",disabled:false,open:false,focus(){},setAttribute(){},removeAttribute(){},addEventListener(k,f){h[k]=f}});return els.get(s)};
 const document={querySelector:el,querySelectorAll:()=>[],addEventListener(k,f){h[k]=f}};
 const window={scrollTo(){},addEventListener(k,f){h[k]=f},get localStorage(){throw Error("Storage bloqueado no teste")}};
 const ctx=vm.createContext({document,window,location,console,fetch:(p,o={})=>fetch(url+p,{...o,headers:{...o.headers,...(o.method?{Origin:url}:{} )}})});
 scripts.forEach(s=>vm.runInContext(s,ctx));
 const run=s=>vm.runInContext(s,ctx);
 async function wait(f){for(let i=0;i<400;i++){if(f())return;await delay()}throw Error("Timeout: "+el("#view").innerHTML.slice(0,300))}
 await wait(()=>run("!!storyModel||storySuspended"));
 const click=(id,dataset={})=>h.click({target:{closest:s=>s==="button"?{id,dataset,disabled:false,hasAttribute:()=>false}:null}});
 const go=async r=>{location.hash="#"+r;h.hashchange();await wait(()=>run("route")===r)};
 return {run,click,go,wait,html:()=>el("#view").innerHTML,input:(id,value)=>h.input({target:{id,value}})};
}

(async()=>{
 const a=await boot();await a.wait(()=>a.run("!!storyModel&&!filePending&&JSON.parse(fileRaw).refs.length===5"));
 A.equal(a.run("storyJournal.decisions.length"),1);A.ok(a.run("r16Response"));A.equal(a.run("storyModel.active[0].cycle"),2);
 A.ok(a.html().includes("PAUTA REABERTA")); A.ok(a.html().includes("Impacto narrativo")); A.ok(a.run("storyModel.consequences.delta.board < 0"));A.ok(a.html().includes("2 gol(s) sofrido(s)"));
 A.equal(a.run("nextResponses.length"),0);
 await a.go("importacoes");A.ok(a.html().includes("Lote 001"));A.ok(a.html().includes("Ver partida"));
 await a.go("partidas/lote/001");A.ok(a.html().includes("Revisão da Rodada")||a.html().includes("Clube Teste A"));
 await a.go("coletiva/lote/001");
 A.ok(a.html().includes("limite de um gol sofrido"));
 const question=a.run("laterQuestion(laterMatches().at(-1)).title");
 A.ok(a.run("cycleItems().some(x=>x.title.includes('meta em aberto')&&x.text.includes('R16'))"));
 A.ok(a.run("sessionTimeline().some(x=>x.class==='continuous_question')"));
 a.input("next-answer","TESTE - nova coletiva de continuidade.");a.click("publish-next",{batch:"001"});
 await a.wait(()=>a.run("!filePending"));A.ok(a.html().includes("DIÁRIO CONFIRMADO"));
 const receipt=await get(),stored=JSON.parse(receipt.raw);A.equal(stored.refs.length,5);A.equal(stored.entries.responsesNext.length,1);
 const b=await boot();A.equal(b.run("storyJournal.decisions.length"),1);A.equal(b.run("nextResponses.length"),1);A.ok(b.html().includes("MEMÓRIA RESTAURADA"));
 A.ok(b.html().includes("<strong>2</strong><span>Coletivas</span>"));
 await b.go("imprensa");let ids=b.run("editorialItems().map(x=>x.id)");A.equal(new Set(ids).size,ids.length);
 A.equal(b.run("editorialItems().filter(x=>x.class==='continuous_response').length"),1);
 A.equal(b.run("laterQuestion(laterMatches().at(-1)).title"),question);
 A.ok(b.html().includes("meta em aberto"));
 A.ok(b.html().includes('data-kind="match"'));A.ok(b.html().includes('data-kind="press"'));
 A.ok(b.html().includes("editorial-quote"));
 A.ok(b.run("editorialCard(laterFact(laterMatches().at(-1))).includes('/carreira-evidencias/001/04_estatisticas')"));
 A.ok(b.run("!editorialCard(laterResponse(laterMatches().at(-1))).includes('<img')"));
 await b.go("historico");A.ok(b.html().includes("TESTE - nova coletiva de continuidade."));
 await b.go("central");A.ok(b.html().includes("Carreira contínua")); A.ok(b.html().includes("Impacto narrativo")); A.ok(b.html().includes("Indicadores oficiais")); A.ok(b.html().includes("meta em aberto")); A.ok(b.html().includes("TESTE - nova coletiva de continuidade."));
 A.ok(b.html().includes("Todas as notícias"));A.ok((b.html().match(/class="panel news-card md-type editorial-card/g)||[]).length<=5);
 A.ok(b.run("recentMatches().includes('partidas/lote/001')"));
 A.ok(b.run("latestStandings(laterMatches().at(-1),partial(),{}).includes('R19 OCR')"));
 A.ok(b.run("laterPressCard(laterFact(laterMatches().at(-1))).includes('/carreira-evidencias/001/04_estatisticas')"));
A.deepEqual(await get(),receipt);
 console.log("HTTP CONTINUIDADE OK | diário real restaurado, nova referência, nova coletiva, 1/2/0 após reinicialização, sem duplicação");
})().catch(e=>{console.error(String(e).slice(0,500));process.exitCode=1});
