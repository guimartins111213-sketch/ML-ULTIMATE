"use strict";
// Real match facts, not manufactured match scenarios. R16 is transcribed
// from the user's original screenshots/confirmation; this is NOT an OCR report.
const assert=require("node:assert/strict"),{execFileSync}=require("node:child_process"),path=require("node:path");
const E=require("../web/storylets.js"),base=path.resolve(__dirname,"..");
const py=process.env.MLU_PYTHON||(process.platform==="win32"?"python":"python3");
const D=JSON.parse(execFileSync(py,["-B","-c","import central,json;print(json.dumps(central.project_reference(),ensure_ascii=True))"],{cwd:base,encoding:"utf8"}));
const serialized=JSON.stringify(D),career="Internacional:2027";
let checks=0;
const check=(n,fn)=>{fn();checks++;console.log("OK",n)};
const known=E.snapshots(D).filter(m=>m.round<16),r15=known.at(-1);
const actualR16=E.makeMatch({...D.factual.next_match,status:"review",result:{final_score:{home:2,away:2}},mvp:{name:"Alerrandro",rating:7.7,side:"away"}},"Internacional");
const observed=[...known,actualR16];
check("base real R13/R14/R15, placares na perspectiva do Inter",()=>{
 assert.deepEqual(known.map(m=>[m.round,m.gf,m.ga]),[[13,2,1],[14,1,1],[15,3,3]]);
 assert.equal(r15.origin,"review");assert.ok(!known[1].played)
});
check("agenda não vira partida nem expectativa",()=>{
 const d=structuredClone(D);d.flow.ocr={partial:null};assert.equal(E.snapshots(d).length,3);assert.equal(d.factual.next_match.result,null);
});
check("trava de integridade e mando",()=>{
 const bad=structuredClone(D);bad.integrity.state_write_enabled=true;assert.deepEqual(E.snapshots(bad),[]);
 assert.equal(E.makeMatch({...D.factual.pending_match,venue:"away"},"Internacional"),null);
});
check("R16 real transcrita, visitante e empate",()=>{
 assert.equal(actualR16.side,"away");assert.equal(actualR16.gf,2);assert.equal(actualR16.ga,2);assert.equal(actualR16.mvp.rating,7.7)
});
const j=E.fresh(known),first=E.replay(known,j,career),e=first.active[0];
check("mesmo acontecimento e mesmo ID em recargas",()=>{
 assert.equal(first.active.length,1);assert.equal(e.template,"draw_sequence");
 assert.deepEqual(first,E.replay(known,JSON.parse(JSON.stringify(j)),career));assert.equal(first.log.length,1)
});
const chosen=E.decide(known,j,e.id,"target_win",career);
check("escolha registra acompanhamento sem duplicar",()=>{
 assert.ok(chosen);const m=E.replay(known,chosen,career);
 assert.equal(m.active[0].status,"monitoring");assert.equal(m.log.length,2);
 assert.equal(E.decide(known,chosen,e.id,"target_win",career),null);
});
check("empate real da R16 reabre meta de vitória, mesmo ID",()=>{
 const m=E.replay(observed,chosen,career);assert.equal(m.active.length,1);
 assert.equal(m.active[0].id,e.id);assert.equal(m.active[0].cycle,2);assert.equal(m.active[0].status,"open");
 assert.equal(m.log.length,3);assert.equal(m.invalidDecisions,0);
 assert.equal(new Set(m.log.map(x=>x.id)).size,m.log.length)
});
check("alternativa de estabilidade se resolve com empate da R16",()=>{
 const ch=E.decide(known,j,e.id,"stability",career);
 const m=E.replay(observed,ch,career);assert.equal(m.closed[0].status,"resolved");assert.equal(m.active.length,0)
});
check("meia-vida avança com a data real, não com atualização",()=>{
 const m=E.replay(observed,j,career);
 assert.equal(m.active[0].id,e.id);assert.ok(m.active[0].severity<e.severity);assert.ok(m.active[0].severity>0);
 assert.deepEqual(m,E.replay(observed,j,career))
});
check("início da sessão no último resultado real não cria partidas",()=>{
 const m=E.replay(observed,E.fresh(observed),career);assert.equal(m.latest.round,16);
 assert.ok(m.active.length<=1);assert.ok(m.log.every(x=>x.origin==="fiction"))
});
check("RGB real R16 exibido sem interpretação nem alteração da leitura",()=>{
 const raw={rgb:[[88,167,38],[92,165,38],[215,45,24],[199,193,153],[194,194,153]]};
 const b=JSON.stringify(raw),v=E.rgbSwatches(raw);
 assert.deepEqual(v,raw.rgb);assert.deepEqual(E.rgbSwatches(b),raw.rgb);v[0][0]=0;assert.equal(JSON.stringify(raw),b);
 assert.equal(E.rgbSwatches({rgb:[[0,0,0]]}),null)
});
check("memória inválida não é aceita, ref indisponível",()=>{
 assert.equal(E.validateJournal({...j,start:"ausente"},known),null);
 assert.equal(E.validateJournal({...chosen,decisions:[...chosen.decisions,...chosen.decisions]},known),null)
});
check("fatos, agenda, 5 indicadores intocados",()=>{assert.equal(JSON.stringify(D),serialized);assert.equal(D.factual.indicators.length,5)});
console.log("STORYLETS_OK | "+checks+" verificações; só fatos existentes + R16 transcrita; sem executar OCR, Ollama ou gravação oficial.");
