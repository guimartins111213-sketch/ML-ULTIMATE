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
 return {run,click,go,wait,el,html:()=>el("#view").innerHTML,input:(id,value)=>h.input({target:{id,value}})};
}
(async()=>{
 const b=await boot();
 if(process.argv[3]==="private"){
   await b.go("historico");A.ok(b.html().includes("Conversa interna"));
   A.ok(b.html().includes("Resposta interna de teste"));
   await b.go("imprensa");A.ok(!b.html().includes("Resposta interna de teste"));
   console.log("DIÁLOGO PRIVADO OK | histórico interno, sem publicação");
   return;
 }
 // Recall only the preceding declaration; it is operator text, not a fabricated promise.
 b.run("nextResponses=[{match:laterMatches().at(-2).match_id,text:'Frase anterior do treinador'}]");
 A.ok(b.run("laterQuestion(laterMatches().at(-1)).text.includes('Frase anterior do treinador')"));
 await b.go("preparacao");
 const c=b.run("handoffData().cases.find(x=>x.parent&&x.status==='open')");
 A.ok(c);A.ok(b.html().includes("Retomada do compromisso"));A.ok(b.html().includes(c.actor.name));A.ok(b.html().includes("Reputação e relações"));
 const reply="Sem prometer uma mudança que o jogo ainda não comprovou.";
 b.el("#"+b.run("handoffInput("+JSON.stringify(c.id)+")")).value=reply;
 b.click("",{handoffCase:c.id,handoffChoice:"free"});
 await b.wait(()=>b.run("handoffData().feed.some(x=>x.text.includes('Sem prometer'))"));
 const again=await boot();await again.go("historico");A.ok(again.html().includes(reply));
 await again.go("imprensa");A.ok(again.html().includes(reply));
 A.ok(!again.run("handoffData().cases.some(c=>c.parent&&c.status==='open')"));
 console.log("DIÁLOGO UI OK | resposta livre, recarga, imprensa e histórico");
})().catch(e=>{console.error(e);process.exitCode=1});
