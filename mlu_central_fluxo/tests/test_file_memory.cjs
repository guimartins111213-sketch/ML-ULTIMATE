"use strict";
// Real HTTP + real filesystem + JS contexts. DOM minimal, not Chromium.
// R16 test projection is transcribed from the real screenshots only.
const A=require("node:assert/strict"),vm=require("node:vm"),fs=require("node:fs"),path=require("node:path"),base=path.resolve(__dirname,".."),url=process.argv[2];
const scripts=["storylets.js","narrative_memory.js","app.js"].map(n=>fs.readFileSync(path.join(base,"web",n),"utf8"));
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
 async function wait(f){for(let i=0;i<400;i++){if(f())return;await delay()}throw Error("Timeout: "+el("#view").innerHTML)}
 await wait(()=>run("!!storyModel||storySuspended"));
 const click=(id,dataset={})=>h.click({target:{closest:s=>s==="button"?{id,dataset,disabled:false,hasAttribute:()=>false}:null}});
 const go=async r=>{location.hash="#"+r;h.hashchange();await wait(()=>run("route")===r)};
 return {run,click,go,wait,html:()=>el("#view").innerHTML,input:(id,value)=>h.input({target:{id,value}})};
}
(async()=>{
 const a=await boot();A.equal(a.run("r16Match().round"),16);A.equal((await get()).raw,null);
 a.click("file-memory");await a.wait(()=>a.run("!filePending"));A.match(a.html(),/DIÁRIO CONFIRMADO/);A.ok((await get()).raw);
 const e=a.run("storyModel.active[0]");a.click("",{storyEvent:e.id,storyChoice:e.choices[0].id});await a.wait(()=>a.run("!filePending"));
 await a.go("coletiva/r16");a.click("",{r16Statement:"2"});a.click("publish-r16");await a.wait(()=>a.run("!filePending"));
 const receipt=await get();A.equal(JSON.parse(receipt.raw).journal.decisions.length,1);A.equal(JSON.parse(receipt.raw).entries.response16.text,"Vamos avaliar o desempenho com calma antes de tomar decisões.");
 console.log("OK R16: opt-in + decisão + coletiva em arquivo, localStorage indisponível");
 const b=await boot();A.equal(b.run("storyJournal.decisions.length"),1);A.ok(b.run("r16Response"));A.match(b.html(),/MEMÓRIA RESTAURADA/);
 b.click("verify-file-memory");await b.wait(()=>b.run("!filePending"));A.match(b.html(),/MEMÓRIA OK/);
 A.deepEqual(await get(),receipt);console.log("OK F5/reabertura: 1 decisão, 1 coletiva, registro idêntico sem escrita extra");
 await b.go("imprensa");const ids=b.run("editorialItems().map(x=>x.id)");A.equal(new Set(ids).size,ids.length);A.equal(b.run("storyReactions().length"),1);A.equal(b.run("editorialItems().filter(x=>x.class==='r16_response').length"),1);
 await b.go("historico");A.match(b.html(),/Vamos avaliar o desempenho com calma/);console.log("OK imprensa e histórico sem duplicação");
 await b.go("coletiva/r16");b.input("r16-answer","Publicação atualizada no teste de persistência.");b.click("publish-r16");await b.wait(()=>b.run("!filePending"));const newer=await get();A.notEqual(newer.revision,receipt.revision);
 a.input("r16-answer","Outra aba desatualizada.");a.click("publish-r16");await a.wait(()=>a.run("!filePending"));A.equal(a.run("fileConflict"),true);A.deepEqual(await get(),newer);console.log("OK CAS protege contra outra aba");
 const c=await boot();A.equal(c.run("r16Response.text"),"Publicação atualizada no teste de persistência.");c.click("disable-file-memory");await c.wait(()=>c.run("!filePending"));
 const tombstone=await get();A.equal(tombstone.raw,null);A.ok(tombstone.revision);const d=await boot();A.equal(d.run("storyPersist"),false);A.equal(d.run("storyJournal.decisions.length"),0);console.log("OK desativação explícita não restaura cópia antiga");
})().catch(e=>{console.error(e);process.exitCode=1});
