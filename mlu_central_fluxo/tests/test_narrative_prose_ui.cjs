"use strict";
const A=require("node:assert/strict"),M=require("../web/matchday.js");
const games=[{id:"a",date:"2030-01-01",source:"test:a"},{id:"b",date:"2030-01-22",source:"test:b"}];
const first={match:"a",text:"Assumo a responsabilidade pelo resultado."};
const second={match:"b",text:"Reconheço o trabalho do elenco."};
const result=M.statementImpact(games,[first,second,first]);
A.equal(result.feed.length,2);
A.ok(Object.values(result.delta).every(x=>x>0&&x<=.12));
A.deepEqual(result,M.statementImpact(games,[first,second]));
A.equal(M.statementImpact(games,[{...first,text:"Não assumo a responsabilidade pelo resultado."}]).feed.length,0);
A.equal(M.statementImpact(games.slice(0,1),[second]).feed.length,0);
A.ok(M.statementImpact(games,[first]).delta.press<M.statementImpact(games.slice(0,1),[first]).delta.press);
A.equal(M.statementImpact(games,[]).feed.length,0);
console.log("Projeção de declarações: literal, decaimento, deduplicação e reconstrução");
// Execute actual Hub projection against a mocked API response, not a second implementation.
const fs=require("node:fs"),vm=require("node:vm"),path=require("node:path");
const src=fs.readFileSync(path.join(__dirname,"../web/app.js"),"utf8");
const m={id:"a",date:"2030-01-01",origin:"ocr_partial",source:"test:a"};
const api={items:[
 {id:"qwen_editorial:a",title:"Como organizar a equipe?",editorial_source:"qwen_prose",proseText:"Vale discutir a preparação.",source_refs:["test:a"]},
 {id:"editorial_reaction:a",title:"Reação simulada",editorial_source:"qwen_prose",text:"Espero mais equilíbrio."}
],matches:[{match_id:"a",status:"accepted"}],questions:{a:{source:"qwen_prose",text:"Como organizar a próxima partida?"}}};
const ctx=vm.createContext({MLUMatchday:M,storyMatches:[m],editorialCycle:()=>api,laterMatches:()=>[{match_id:"a",batch:"1"}],editorialContext:()=>({text:"Placar observado 2–1.",fan:"Contexto anterior.",source_refs:["test:a"]})});
vm.runInContext(src.slice(src.indexOf("function cycleItems(){"),src.indexOf("const cycleLabels=")),ctx);
const items=vm.runInContext("cycleItems()",ctx);
A.equal(items[0].title,api.items[0].title);
A.equal(items[0].text,"Placar observado 2–1. Vale discutir a preparação.");
A.equal(items[1].text,"Espero mais equilíbrio. Contexto anterior.");
A.equal(items.length,2);
console.log("Hub: redação aprovada integrada a fatos e memória");
