"use strict";
// Exercita reabertura em dois contextos JS com armazenamento compartilhado.
// DOM mínimo, sem navegador real; nenhuma partida simulada.
const assert=require("node:assert/strict"),vm=require("node:vm"),fs=require("node:fs"),path=require("node:path"),{execFileSync}=require("node:child_process");
const base=path.resolve(__dirname,".."),py=process.env.MLU_PYTHON||(process.platform==="win32"?"python":"python3");
const payload=JSON.parse(execFileSync(py,["-B","-c","import central,json;print(json.dumps(central.project_reference(),ensure_ascii=True))"],{cwd:base,encoding:"utf8"}));
const before=JSON.stringify(payload.factual),files=["storylets.js","narrative_memory.js","app.js"].map(f=>fs.readFileSync(path.join(base,"web",f),"utf8"));
const store=new Map();let writes=0,checks=0;
const tick=()=>new Promise(r=>setImmediate(r));
async function boot(){
 const handlers={},els=new Map(),location={hash:"#central"};
 function el(s){if(!els.has(s))els.set(s,{style:{},dataset:{},innerHTML:"",textContent:"",disabled:false,open:false,focus(){},setAttribute(){},removeAttribute(){},showModal(){this.open=true},close(){this.open=false},addEventListener(k,f){handlers[k]=f}});return els.get(s)}
 const document={querySelector:el,querySelectorAll(){return []},addEventListener(k,f){handlers[k]=f},activeElement:null};
 const window={scrollTo(){},addEventListener(k,f){handlers[k]=f},localStorage:{getItem:k=>store.get(k)??null,setItem(k,v){writes++;store.set(k,v)},removeItem(k){writes++;store.delete(k)}}};
 const ctx=vm.createContext({document,location,window,console,fetch:async (url,opts)=>{if(url==="/api/narrative-memory")return {ok:true,json:async()=>({revision:null,raw:null})};assert.equal(url,"/api/career");assert.ok(!opts.method);return {ok:true,json:async()=>payload}}});
 files.forEach(s=>vm.runInContext(s,ctx));await tick();
 const run=s=>vm.runInContext(s,ctx),go=async h=>{location.hash="#"+h;handlers.hashchange();await tick()};
 const click=(id,dataset={})=>handlers.click({target:{closest:s=>s==="button"?{id,dataset,disabled:false,hasAttribute:()=>false}:null}});
 const input=(id,value)=>handlers.input({target:{id,value}});
 return {run,go,click,input,html:()=>el("#view").innerHTML};
}
function ok(name){checks++;console.log("OK",name)}
(async()=>{
 const a=await boot();await a.go("coletiva");a.input("answer","Continuaremos com calma.");a.click("publish-answer");await a.go("partidas");a.click("",{focus:"defense"});a.input("plan-note","Acompanhar coberturas.");a.click("save-plan");
 await a.go("bastidores");const e=a.run("storyModel.active[0]");a.click("",{storyEvent:e.id,storyChoice:e.choices[0].id});
 assert.equal(writes,0);assert.ok(a.html().includes("Repercussão da decisão"));ok("sem gravação por padrão; reação gerada uma vez");
 a.click("story-memory");const key=[...store.keys()][0],oldKey=key.replace("_V2:","_V1:"),saved=JSON.parse(store.get(key));
 assert.equal(writes,1);assert.equal(saved.entries.response15.text,"Continuaremos com calma.");assert.equal(saved.entries.plan.focus,"defense");assert.equal(saved.journal.decisions.length,1);ok("opt-in guarda narrativa publicada e plano em uma chave");
 const b=await boot();assert.equal(b.run("storyModel.active[0].id"),e.id);assert.equal(b.run("storyReactions().length"),1);assert.equal(b.run("session.response.text"),"Continuaremos com calma.");assert.equal(b.run("session.plan.note"),"Acompanhar coberturas.");assert.equal(writes,1);
 await b.go("historico");assert.ok(b.html().includes("Continuaremos com calma."));assert.ok(b.html().includes("Acompanhar coberturas."));ok("reabertura restaura coletiva, plano e decisão sem duplicar ou escrever");
 await b.go("coletiva");b.input("answer","Texto de rascunho");assert.equal(writes,1);b.click("publish-answer");assert.equal(writes,2);b.click("publish-answer");assert.equal(writes,2);assert.equal(JSON.parse(store.get(key)).entries.response15.text,"Texto de rascunho");ok("publicação autosalva uma vez; rascunho não persiste");
 b.click("withdraw-answer");assert.equal(JSON.parse(store.get(key)).entries.response15,null);ok("retirada persiste");
 // Simula apenas disputa de armazenamento, não cenário de futebol.
 const preserved=store.get(key);store.set(key,JSON.stringify({...JSON.parse(preserved),entries:{...JSON.parse(preserved).entries,response15:{match:payload.factual.pending_match.match_id,text:"Outra aba"}}}));
 const other=store.get(key),priorWrites=writes;b.input("answer","Não sobrescrever a outra aba");b.click("publish-answer");assert.equal(store.get(key),other);assert.equal(writes,priorWrites);assert.equal(b.run("memoryConflict"),true);ok("conflito de duas abas não sobrescreve memória");
 const c=await boot();assert.equal(c.run("session.response.text"),"Outra aba");await c.go("bastidores");c.click("story-memory");assert.equal(store.has(key),false);assert.equal(c.run("session.response.text"),"Outra aba");ok("desativar remove só memória V2 e preserva a sessão");
 store.set(oldKey,JSON.stringify(saved.journal));const d=await boot();await d.go("bastidores");assert.equal(d.run("storyJournal.decisions.length"),0);assert.ok(d.html().includes("Recuperar escolhas"));d.click("legacy-memory");assert.equal(d.run("storyJournal.decisions.length"),1);assert.equal(store.has(key),false);assert.ok(store.has(oldKey));ok("legado V1 recuperado apenas por ação explícita");
 d.click("story-memory");assert.ok(store.has(key));assert.ok(store.has(oldKey));ok("migração não apaga diário V1");
 store.set(key,"{incompleto");const f=await boot();await f.go("bastidores");assert.ok(f.html().includes("Memória narrativa suspensa"));assert.equal(store.get(key),"{incompleto");f.click("discard-memory");assert.equal(store.get(key),"{incompleto");f.click("cancel-discard");assert.equal(store.get(key),"{incompleto");f.click("discard-memory");f.click("discard-memory");assert.equal(store.has(key),false);assert.ok(store.has(oldKey));assert.equal(f.run("storySuspended"),false);ok("memória inválida fica suspensa; recuperação exige confirmação de exclusão");
 assert.equal(JSON.stringify(payload.factual),before);ok("dados oficiais e agenda invariáveis");
 console.log("PERSISTENCE_UI_OK | "+checks+" verificações; reabertura real de contexto JS; DOM mínimo");
})().catch(e=>{console.error(e);process.exitCode=1});
