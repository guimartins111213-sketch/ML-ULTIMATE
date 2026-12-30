"use strict";
const A=require("node:assert/strict"),vm=require("node:vm"),fs=require("node:fs"),path=require("node:path"),base=path.resolve(__dirname,".."),[url,staged]=process.argv.slice(2);
const scripts=["storylets.js","narrative_memory.js","matchday.js","app.js"].map(n=>fs.readFileSync(path.join(base,"web",n),"utf8"));
async function get(){return await(await fetch(url+"/api/career")).json()}
async function post(kind,body){const r=await fetch(url+"/api/"+kind,{method:"POST",headers:{"Content-Type":"application/json","Origin":url,["X-MLU-"+kind[0].toUpperCase()+kind.slice(1)]:"1"},body:JSON.stringify(body)});const b=await r.json();A.ok(r.ok,JSON.stringify(b));return b}
const delay=()=>new Promise(r=>setTimeout(r,15));
async function boot(initial="central"){
 const els=new Map(),h={},location={hash:"#"+initial};
 const el=s=>{if(!els.has(s))els.set(s,{style:{},dataset:{},innerHTML:"",textContent:"",value:"",disabled:false,open:false,focus(){},setAttribute(){},removeAttribute(){},addEventListener(k,f){h[k]=f}});return els.get(s)};
 const document={querySelector:el,querySelectorAll:()=>[],addEventListener(k,f){h[k]=f}};
 const window={scrollTo(){},addEventListener(k,f){h[k]=f},get localStorage(){throw Error("blocked")}};
 const ctx=vm.createContext({document,window,location,console,Blob,TextEncoder,Uint8Array,DataView,fetch:(p,o={})=>fetch(url+p,{...o,headers:{...o.headers,...(o.method?{Origin:url}:{})}})});
 scripts.forEach(s=>vm.runInContext(s,ctx));const run=s=>vm.runInContext(s,ctx);
 async function wait(f){for(let i=0;i<400;i++){if(f())return;await delay()}throw Error("Timeout: "+el("#view").innerHTML.slice(0,500))}
 await wait(()=>run("!!storyModel||storySuspended"));
 const click=(id,dataset={})=>h.click({target:{closest:s=>s==="button"?{id,dataset,disabled:false,hasAttribute:()=>false}:null}});
 const go=async r=>{location.hash="#"+r;h.hashchange();await wait(()=>run("route")===r)};
 return {el,run,click,go,wait,html:()=>el("#view").innerHTML,input:(id,value)=>h.input({target:{id,value}})};
}
(async()=>{
 const b=await boot();A.match(b.html(),/GUARDADA NO SANDBOX/);A.equal(b.run("useQwen"),false);
 A.match(fs.readFileSync(path.join(base,"web/index.html"),"utf8"),/data-nav="importacoes"/);
 // Pre-game schedule and board context: user only confirms source facts.
 const fixture={kind:"fixture",code:"R17",competition:"Série B TESTE",opponent:"Clube fictício",venue:"home",status:"scheduled",date:"2027-07-02",end:null,observed:"2027-06-26",source:"TESTE",match_ref:null};
 await post("calendar",{expected:null,row:fixture});
 await post("market",{expected:null,deal:null,row:{player:"Jogador teste",club:"Clube teste",direction:"in",type:"loan",status:"confirmed",date:"2027-06-26",window:"closed",source:"TESTE",importance:"key",need:"Defesa",fee:null,budget:null}});
 await b.go("preparacao");A.match(b.html(),/Clube fictício/);A.match(b.html(),/Avaliação da diretoria/);
 for(const [kind,choice] of [["market","review"],["prep","balance"]]){
   const id=b.run("handoffData().cases.find(c=>c.kind==='"+kind+"').id");b.click("",{handoffCase:id,handoffChoice:choice});await b.wait(()=>b.run("handoffData().cases.some(c=>c.id==='"+id+"'&&c.status==='monitoring')"));
 }
 await b.go("imprensa");for(const category of ["diretoria","mercado","elenco","all"]){b.click("",{filter:"feed",value:category});A.equal(b.run("feedFilter"),category);A.ok(b.html().includes('data-value="'+category+'" aria-pressed="true"')||category==="elenco");}
 // Same three original synthetic bytes uploaded twice: one batch only.
 await b.go("importacoes");A.ok(!b.html().includes('id="qwen-import" type="checkbox" checked'));
 const fill=()=>{for(const role of ["01_central","04_estatisticas","05_notas"])b.el("#capture-"+role).files=[new Blob([fs.readFileSync(path.join(staged,role+".png"))],{type:"image/png"})]};
 fill();await b.run("saveCaptures(false)");fill();await b.run("saveCaptures(false)");
 let v=await get();A.equal(v.flow.continuous.batches.length,1);A.equal(v.flow.continuous.matches.length,0);
 // Simulated boundary only: existing core parser + real deterministic editorial.
 for(const role of ["01_central","04_estatisticas","05_notas"])b.el("#capture-"+role).files=[];
 await b.run("processCaptures()");await b.run("loadView(false)");await b.wait(()=>b.run("laterMatches().length===1&&!filePending"));
 A.match(b.html(),/Última prévia aceita/);A.match(b.html(),/Responder coletiva/);
 v=await get();A.equal(v.flow.editorial_cycle?.attempts??b.run("editorialCycle().attempts"),0);
 await post("calendar",{expected:v.calendar.revision,row:{...fixture,observed:"2027-07-02",match_ref:v.flow.continuous.matches[0].match_id}});
 await b.go("coletiva/lote/001");A.match(b.html(),/meta defensiva foi atingida/);b.input("next-answer","TESTE: vamos manter a organização.");b.click("publish-next",{batch:"001"});await b.wait(()=>b.run("!filePending&&!memoryDirty&&nextResponses.length===1"));
 A.match(b.html(),/Declaração publicada/);A.match(b.html(),/beta-next/);
 const fresh=await boot("central");A.match(fresh.html(),/GUARDADA NO SANDBOX/);A.equal(fresh.run("nextResponses.length"),1);A.equal(fresh.run("storyJournal.decisions.length"),1);
 A.match(fresh.html(),/Continuidade da carreira/);A.match(fresh.html(),/Próxima ação do treinador/);A.match(fresh.html(),/Reputação e relações/);A.match(fresh.html(),/Trajetória da carreira/);A.match(fresh.html(),/Dados oficiais e diagnósticos/);A.ok(!fresh.html().includes("Responder coletiva</a>"));
 await fresh.go("historico");const ids=fresh.run("sessionTimeline().map(x=>x.id)");A.equal(ids.length,new Set(ids).size);A.match(fresh.html(),/Acompanhamento concluído/);A.match(fresh.html(),/Entrevista · Ficção · sandbox/);
 await fresh.go("imprensa");A.match(fresh.html(),/Sala de Imprensa/);A.match(fresh.html(),/Voz da Arquibancada/);A.match(fresh.html(),/Jornal da Jornada/);A.equal(fresh.run("editorialItems().filter(x=>x.class==='continuous_response').length"),1);
 await fresh.go("preparacao");A.match(fresh.html(),/Importar resultado quando jogar/);
 A.equal(fresh.run("data.integrity.revision"),4);A.equal(fresh.run("data.integrity.applied_matches"),2);
 // Read-only filters stay usable even if a separate tab has a memory conflict.
 fresh.run("fileConflict=true");await fresh.go("imprensa");fresh.click("",{filter:"feed",value:"diretoria"});A.equal(fresh.run("feedFilter"),"diretoria");
 console.log("BETA JORNADA OK | preparação, upload dedup, recibo OCR sintético, editorial local, meta, coletiva, F5, imprensa, nova preparação");
})().catch(e=>{console.error(e);process.exitCode=1})
