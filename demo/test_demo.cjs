"use strict";
const A=require("node:assert/strict"),vm=require("node:vm"),fs=require("node:fs"),path=require("node:path");
const dist=process.argv[2],scripts=["storylets.js","matchday.js","fixtures.js","demo.js"].map(f=>fs.readFileSync(path.join(dist,f),"utf8"));
const store=new Map();
function boot(hash="#central"){
 const els=new Map(),handlers={},location={hash};
 function element(s){if(!els.has(s))els.set(s,{innerHTML:"",textContent:"",value:""});return els.get(s)}
 const ctx=vm.createContext({location,document:{querySelector:element,querySelectorAll:()=>[],addEventListener:(k,f)=>handlers[k]=f},window:{addEventListener:(k,f)=>handlers[k]=f},localStorage:{getItem:k=>store.get(k),setItem:(k,v)=>store.set(k,v)}});
 scripts.forEach(s=>vm.runInContext(s,ctx));
 return {html:()=>element("#content").innerHTML,run:s=>vm.runInContext(s,ctx),go:h=>{location.hash="#"+h;handlers.hashchange()},click:(id,choice)=>handlers.click({target:{closest:()=>({id,dataset:{choice}})}}),answer:t=>{element("#answer").value=t;handlers.submit({preventDefault(){}})}};
}
const a=boot();A.match(a.html(),/Notícias do clube/);A.match(a.html(),/Clima do clube/);a.go("bastidores");A.match(a.html(),/cover_two/);
a.click("","cover_two");A.match(a.html(),/0\/2 resultados observados/);a.click("advance");A.match(a.html(),/1\/2 resultados observados/);
a.click("advance");A.match(a.html(),/Meta não cumprida/);a.go("imprensa");a.answer("Declaração de exemplo <teste>");a.go("historico");A.match(a.html(),/Declaração de exemplo &lt;teste&gt;/);
const b=boot("#historico");A.equal(b.run("state.count"),4);A.match(b.html(),/Declaração de exemplo &lt;teste&gt;/);
b.go("central");A.match(b.html(),/Notícias do clube/);A.match(b.html(),/Caiu/);
console.log("DEMO OK | 2-game commitment, progression, press, timeline, saved state, trends");
