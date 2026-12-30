"use strict";
// Teste de contrato e regressão de continuidade. Usa referência R13–R15
// e apenas os fatos R16 já confirmados pelo usuário nos prints reais.
// O marcador de fonte TESTE_R16 não é um relatório OCR, não é entregue à API.
const assert=require("node:assert/strict"),{execFileSync}=require("node:child_process"),path=require("node:path");
const S=require("../web/storylets.js"),M=require("../web/narrative_memory.js"),base=path.resolve(__dirname,"..");
const py=process.env.MLU_PYTHON||(process.platform==="win32"?"python":"python3");
const D=JSON.parse(execFileSync(py,["-B","-c","import central,json;print(json.dumps(central.project_reference(),ensure_ascii=True))"],{cwd:base,encoding:"utf8"}));
const known=S.snapshots(D).filter(x=>x.round<16),career="Internacional:2027",c=M.context(D,known),before=JSON.stringify(D);
const r16base=S.makeMatch({...D.factual.next_match,status:"review",result:{final_score:{home:2,away:2}},mvp:{name:"Alerrandro",rating:7.7,side:"away"}},"Internacional");
const r16={...r16base,origin:"ocr_partial",source:"TESTE_R16_PRINTS_REAIS"}; // somente contrato do diário
const observed=[...known,r16],c16=M.context(D,observed);
const j=S.fresh(known),m=S.replay(known,j,career),id=m.active[0].id,choice=S.decide(known,j,id,"target_win",career);
const entries={reviewSeen:true,deferred:false,response15:{match:c.r15,text:"Precisamos melhorar a organização."},response16:null,plan:{match:c.plan,focus:"defense",note:"Proteger a defesa."}};
const raw=M.encode(c,choice,entries,known,S,career),unpack=(v,ctx=c,ms=known)=>M.decode(v,ctx,ms,S,career);
let checks=0;function check(name,f){f();checks++;console.log("OK",name)}
check("diário guarda apenas referências e escolhas/publicações",()=>{
 const b=JSON.parse(raw);assert.deepEqual(Object.keys(b),["schema","scope","refs","journal","entries"]);assert.ok(!raw.includes("score"));assert.ok(!raw.includes("stats"));assert.ok(!raw.includes("indicator"));
 assert.deepEqual(unpack(raw).entries,entries);assert.deepEqual(unpack(raw).journal,choice);
});
check("recarregar sem gerar nova reação ou nova decisão",()=>{
 const decoded=unpack(raw);const replay=S.replay(known,decoded.journal,career);
 assert.equal(replay.log.length,2);const reactions=S.reactions(replay);assert.equal(reactions.length,1);assert.deepEqual(reactions,S.reactions(S.replay(known,decoded.journal,career)));
 assert.equal(reactions[0].origin,"fiction");assert.equal(reactions[0].decisionId,replay.log[1].id);
});
check("avanço real R15→R16 preserva a decisão e reabre o critério",()=>{
 const decoded=unpack(raw,c16,observed);assert.equal(decoded.status,"ok");
 const replay=S.replay(observed,decoded.journal,career);assert.equal(replay.active[0].id,id);assert.equal(replay.active[0].status,"open");assert.equal(replay.active[0].cycle,2);
 const re=S.reactions(replay);assert.equal(re.length,2);assert.equal(re.filter(r=>r.decisionId).length,1);assert.equal(re.filter(r=>r.matchId===r16.id&&!r.decisionId).length,1);assert.equal(new Set(re.map(r=>r.id)).size,2);
});
const e16={...entries,response16:{match:c16.r16,text:"Vamos avaliar o desempenho com calma antes de tomar decisões."}};
const chosen16=S.decide(observed,choice,id,"stability",career),raw16=M.encode(c16,chosen16,e16,observed,S,career);
check("coletiva real escolhida pelo usuário na R16 persiste em referência de teste",()=>{
 const restored=unpack(raw16,c16,observed);assert.equal(restored.status,"ok");assert.equal(restored.entries.response16.text,e16.response16.text);assert.equal(restored.journal.decisions.length,2);
 const re=S.reactions(S.replay(observed,restored.journal,career));assert.equal(re.length,3);assert.equal(re.filter(r=>r.decisionId).length,2);assert.equal(new Set(re.map(x=>x.id)).size,3);
});
check("fonte R16 ausente suspende sem transformar diário em fato",()=>{assert.equal(unpack(raw16).status,"unavailable")});
check("identidade da fonte alterada suspende",()=>{
 const changed=[...known,{...r16,source:"TESTE_REFERENCIA_DIVERGENTE"}];
 assert.equal(unpack(raw16,M.context(D,changed),changed).status,"unavailable")
});
check("base/temporada ou modo divergente não restaura",()=>{
 const other=structuredClone(c16);other.scope[4]="outro_modo";assert.equal(unpack(raw16,other,observed).status,"unavailable")
});
check("conteúdo inválido não é aceito",()=>{
 for(const bad of ["", "{", "{}", "x".repeat(8000001)])assert.equal(unpack(bad).status,"invalid");
 const tamper=JSON.parse(raw);tamper.extra={score:9};assert.equal(unpack(JSON.stringify(tamper)).status,"invalid");
});
check("coletiva R16 não autorizada pelas referências recusada",()=>{
 const b=JSON.parse(raw16);b.refs=b.refs.slice(0,-1);assert.equal(unpack(JSON.stringify(b),c16,observed).status,"invalid");
});
check("texto e intenção inválidos recusados",()=>{
 for(const e of [{...entries,response15:{match:"errado",text:"x"}},{...entries,response15:{match:c.r15,text:"x".repeat(2001)}},{...entries,plan:{match:c.plan,focus:"inventado",note:""}}])
  assert.throws(()=>M.encode(c,choice,e,known,S,career));
});
check("coletiva adiada sem publicação simultânea",()=>{assert.throws(()=>M.encode(c,choice,{...entries,deferred:true},known,S,career));});
check("legado V1 recuperável só como diário e sem texto novo",()=>{
 const old=M.legacy(JSON.stringify(choice),known,S,career);assert.deepEqual(old,choice);
 assert.equal(M.legacy(JSON.stringify({...choice,start:"inexistente"}),known,S,career),null)
});
check("nenhum lançamento de resultado, nenhuma alteração na API",()=>{assert.equal(JSON.stringify(D),before);assert.equal(D.factual.history.length,2);assert.equal(D.factual.indicators.length,5)});
console.log("NARRATIVE_MEMORY_OK | "+checks+" verificações; fatos R16 transcritos exclusivamente no teste de contrato");
