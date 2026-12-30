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
 const b=await boot();
 await b.go("mercado");A.ok(b.html().includes("Teste A"));A.ok(b.html().includes("Chegada/saída efetiva"));A.ok(b.html().includes("Registrar evidência"));
 await b.go("imprensa");A.ok(b.html().includes("REGISTRO DO JOGADOR"));A.ok(b.html().includes('data-kind="market"'));A.ok(b.html().includes("print-teste.png"));
 await b.go("historico");A.ok(b.html().includes("Mercado · registro do jogador"));A.ok(b.html().includes("Teste A"));
 const ids=b.run("editorialItems().map(x=>x.id)");A.equal(ids.length,new Set(ids).size);
 const items=b.run("MLUMatchday.highlights(editorialItems())");A.ok(items.every(x=>x.marketLatest!==false));
 console.log("MERCADO UI OK | rota, imprensa, histórico, origem, destaques");
})().catch(e=>{console.error(e);process.exitCode=1});
