// Exercita o JS original e handlers com dados reais, usando DOM mínimo em memória.
// Não prova renderização visual, CSS, acessibilidade ou comportamento do navegador.
"use strict";
const vm = require("node:vm"), assert = require("node:assert/strict"), fs = require("node:fs"), path = require("node:path");
const base = path.resolve(__dirname,"..");
const {execFileSync}=require("node:child_process");
const python=process.env.MLU_PYTHON || (process.platform==="win32"?"python":"python3");
const payload=JSON.parse(execFileSync(python,["-B","-c","import central,json;print(json.dumps(central.project_reference(),ensure_ascii=True))"],{cwd:base,encoding:"utf8"}));
let responses=0, listeners={}, elements=new Map(), location={hash:"#central"}, error=null;
const factualBefore=JSON.stringify(payload.factual);
const storage=new Map();let localWrites=0;
function el(selector){
 if(!elements.has(selector)) elements.set(selector,{style:{},dataset:{},innerHTML:"",textContent:"",disabled:false,open:false, focus(){},setAttribute(){},removeAttribute(){},showModal(){this.open=true},close(){this.open=false;listeners.close?.()},addEventListener(k,f){listeners[k]=f}});
 return elements.get(selector);
}
const document={querySelector:el,querySelectorAll(){return []},addEventListener(k,f){listeners[k]=f},activeElement:null};
const ctx=vm.createContext({document,location,window:{scrollTo(){},addEventListener(k,f){listeners[k]=f},localStorage:{getItem(k){return storage.get(k)||null},setItem(k,v){localWrites++;storage.set(k,v)},removeItem(k){localWrites++;storage.delete(k)}}},console,fetch:async(url,opts)=>{if(url==="/api/narrative-memory")return {ok:true,json:async()=>({revision:null,raw:null})};assert.equal(url,"/api/career");assert.ok(!opts?.method);responses++;return error?{ok:false,json:async()=>({error})}:{ok:true,json:async()=>payload}}});
vm.runInContext(fs.readFileSync(path.join(base,"web","storylets.js"),"utf8"),ctx);
vm.runInContext(fs.readFileSync(path.join(base,"web","narrative_memory.js"),"utf8"),ctx);
vm.runInContext(fs.readFileSync(path.join(base,"web","app.js"),"utf8"),ctx);
const html=()=>el("#view").innerHTML;
const count=(h,r)=>(h.match(r)||[]).length;
const tick=()=>new Promise(r=>setImmediate(r));
async function navigate(h){location.hash="#"+h;listeners.hashchange();await tick();}
function click(id,dataset={}){const btn={id,dataset,disabled:false,hasAttribute(k){return k==="data-evidence"&&"evidence" in dataset}};listeners.click({target:{closest(sel){return sel==="button"?btn:null}}})}
(async()=>{
 await tick();
 assert.equal(el("#page-title").textContent,"Central da carreira");
 assert.ok(html().includes("3 – 3"));assert.equal(count(html(),/data-indicator=/g),5);
 await navigate("partidas");assert.equal(el("#page-title").textContent,"Pré-jogo da Rodada 16");assert.equal(count(html(),/class="pending-square(?: present)? ?"/g),6);
 assert.ok(html().includes("Expectativa pré-jogo: não congelada."));
 await navigate("partidas/r15");assert.equal(count(html(),/data-evidence=/g),6);assert.equal(count(html(),/data-indicator=/g),5);
 click("",{evidence:"0"});assert.ok(el("#modal").open);assert.ok(el("#modal-body").innerHTML.includes(payload.factual.pending_match.evidence[0].sha256));
 click("",{evidence:"5"});assert.ok(el("#modal-body").innerHTML.includes("6 de 6"));click("close-modal");assert.equal(el("#modal").open,false);
 await navigate("coletiva");
 const draft="Teste de formulário <b>literal</b>";
 listeners.input({target:{id:"answer",value:draft}});click("preview-answer");assert.ok(html().includes("Teste de formulário &lt;b&gt;literal&lt;/b&gt;"));
 await navigate("central");assert.ok(html().includes("−0,07"));await navigate("coletiva");assert.ok(html().includes("&lt;b&gt;literal&lt;/b&gt;"));click("publish-answer");assert.ok(html().includes("publicada na sessão"));assert.ok(html().includes(payload.flow.response_id));
 click("publish-answer");assert.equal(count(html(),/class="draft-preview published"/g),1);
 await navigate("imprensa");assert.equal(count(html(),/<article/g),5);assert.equal(count(html(),/data-event-id="response:/g),1);
 click("",{filter:"feed",value:"session_response"});assert.equal(count(html(),/<article/g),1);assert.ok(html().includes("&lt;b&gt;literal&lt;/b&gt;"));
 await navigate("partidas");click("",{focus:"defense"});listeners.input({target:{id:"plan-note",value:"Teste local <i>literal</i>"}});click("save-plan");assert.ok(html().includes("&lt;i&gt;literal&lt;/i&gt;"));assert.ok(html().includes(payload.flow.plan_id));click("save-plan");assert.equal(count(html(),/data-event-id="plan:/g),1);
 click("refresh-ocr");await tick();assert.ok(html().includes(payload.flow.plan_id));assert.equal(payload.factual.next_match.result,null);
 await navigate("historico");assert.equal(count(html(),/class="history-row"/g),3);assert.equal(count(html(),/class="session-record\b/g),3);
 await navigate("coletiva");click("withdraw-answer");click("clear-answer");assert.ok(!html().includes("Teste de formulário"));
 await navigate("partidas");click("clear-plan");assert.ok(!html().includes("Teste local"));
 await navigate("historico");assert.equal(count(html(),/class="session-record\b/g),1);
 await navigate("imprensa");click("",{filter:"feed",value:"all"});
 await navigate("imprensa");assert.equal(count(html(),/<article/g),4);click("",{filter:"feed",value:"fact"});assert.equal(count(html(),/<article/g),1);click("",{filter:"feed",value:"editorial_proposal"});assert.equal(count(html(),/<article/g),1);
 await navigate("bastidores");assert.ok(html().includes("Decisão do treinador"));assert.equal(count(html(),/data-indicator=/g),5);
 const event=vm.runInContext("storyModel.active[0]",ctx);
 assert.equal(event.status,"open");click("",{storyEvent:event.id,storyChoice:event.choices[0].id});assert.ok(html().includes("EM ACOMPANHAMENTO"));
 await navigate("central");assert.ok(html().includes("EM ACOMPANHAMENTO"));
 await navigate("bastidores");assert.equal(vm.runInContext("storyModel.events.length",ctx),1);assert.equal(vm.runInContext("storyModel.log.length",ctx),2);assert.equal(vm.runInContext("storyReactions().length",ctx),1);
 assert.equal(localWrites,0);click("story-memory");assert.equal(storage.size,1);assert.equal(localWrites,1);
 assert.ok([...storage.keys()][0].startsWith("MLU_C_NARRATIVE_V2:"));assert.equal(JSON.parse([...storage.values()][0]).journal.decisions.length,1);
 click("story-memory");assert.equal(storage.size,0);assert.equal(localWrites,2);
 const visual=vm.runInContext('rawEvidence({kind:"form",raw:{rgb:[[88,167,38],[92,165,38],[215,45,24],[199,193,153],[194,194,153]]}})',ctx);
 assert.equal(count(visual,/class="form-swatch"/g),5);assert.ok(visual.includes("Ver RGB bruto"));assert.ok(visual.includes("categoria não confirmada"));
 await navigate("historico");assert.equal(count(html(),/class="history-row"/g),3);click("",{filter:"history",value:"applied"});assert.equal(count(html(),/class="history-row"/g),2);click("",{filter:"history",value:"review"});assert.equal(count(html(),/class="history-row"/g),1);
 await navigate("partidas/r14");assert.ok(html().includes("Estatísticas não disponíveis"));
 await navigate("partidas/r13");assert.equal(el("#page-title").textContent,"Rodada 13");assert.ok(html().includes("2 – 1"));
 click("integrity-link");await tick();assert.ok(el("#modal-body").innerHTML.includes("Desabilitadas"));click("close-modal");
 error="Teste de bloqueio";await navigate("central");assert.equal(el("#page-title").textContent,"Central bloqueada");assert.ok(!html().includes("3 – 3"));assert.ok(html().includes(error));
 error=null;await navigate("central");assert.equal(count(html(),/data-indicator=/g),5);
 assert.ok(responses>=10);assert.equal(JSON.stringify(payload.factual),factualBefore);
 console.log("FRONTEND_LOGIC_OK | rotas, fluxo R15/R16, publicação/retirada, plano, feed, história narrativa e histórico, 0 mutação factual | DOM mínimo, não navegador");
})().catch(e=>{console.error(e);process.exitCode=1});
