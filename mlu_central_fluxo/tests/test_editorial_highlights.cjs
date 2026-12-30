const A=require("node:assert/strict"),md=require("../web/matchday.js");
const row=(id,className,date,title,extra={})=>({id,class:className,date,title,...extra});
const items=[
 row("fact","continuous_fact","2027-07-01","Placar",{match_id:"m17"}),
 row("analysis","qwen_editorial","2027-07-01","Meta em aberto",{match_id:"m17"}),
 row("fans","editorial_reaction","2027-07-01","Torcida debate",{match_id:"m17"}),
 row("answer","continuous_response","2027-07-01","Declaração",{match_id:"m17"}),
 row("board","storylet","2027-06-28","Diretoria acompanha",{phase:"board_opened",story:{status:"monitoring"}}),
 row("old","storylet","2027-05-01","Antiga",{story:{status:"expired"}}),
 row("other","editorial_reaction","2027-06-30","Torcida debate"),
 row("story","storylet","2027-06-30","Comissão técnica",{story:{status:"open",id:"s1"}}),
 row("reaction","reaction","2027-06-30","Reação à decisão",{eventId:"s1",target:"Meta"}),
];
const chosen=md.highlights(items);
A.equal(chosen.length,5);
for(const id of ["analysis","answer","board","fans"]) A.ok(chosen.some(x=>x.id===id),id);
A.ok(!chosen.some(x=>["old","fact","other"].includes(x.id)));
A.equal(chosen.filter(x=>x.eventId==="s1"||x.story?.id==="s1").length,1);
A.deepEqual(md.highlights(items),chosen);
A.equal(md.kind({class:"market"}),"market");
A.equal(md.kind({class:"editorial_proposal"}),"press");
A.equal(md.kind({class:"storylet",story:{audience:"Torcida (ficção)"}}),"fans");
const files=["04_estatisticas","05_notas","06_classificacao"].map(role=>({role}));
A.equal(md.evidenceRole({...items[0],text:"MVP candidato"},files),"05_notas");
A.equal(md.evidenceRole({...items[0],title:"Classificação"},files),"06_classificacao");
A.equal(md.evidenceRole(items[1],files),"04_estatisticas");
A.equal(md.evidenceRole(items[0],[{role:"05_notas"}]),"05_notas");
A.equal(md.evidenceRole(items[0],[]),null);
A.equal(md.evidenceRole(items[2],files),null);
A.equal(md.evidenceRole(items[4],files),null);
console.log("DESTAQUES EDITORIAIS OK | diversidade, deduplicação, memória, evidência disponível");
A.equal(md.desk(items[0]).source,"Prévia OCR · não aplicada");
A.equal(md.desk(items[1]).name,"Jornal da Jornada");
A.notEqual(md.desk(items[1]).name,md.desk(items[2]).name);
A.equal(md.desk(items[3]).section,"Entrevista");
A.equal(md.desk(items[4]).section,"Acompanhamento iniciado");
A.equal(md.desk({phase:"reopened",class:"storylet"}).section,"Pauta retomada");
A.equal(md.desk({class:"market",marketSource:"registro"}).section,"Registro do PES");
A.equal(md.desk({private:true,class:"storylet"}).name,"Conversa reservada");
A.equal(md.evidenceRole({...items[1],text:"5 de 9 pontos possíveis; não é a classificação."},files),"04_estatisticas");
// One image per URL within an edition. Prefer relevant alternatives or no image.
A.equal(md.evidenceRole(items[1],files,["04_estatisticas"]),"05_notas");
A.equal(md.evidenceRole(items[1],files,files.map(f=>f.role)),null);
A.equal(md.format(items[2]),"voices");
A.equal(md.format(items[3]),"quote");
A.equal(md.format(items[4]),"bulletin");
A.equal(md.format({...items[4],private:true}),"private");
A.equal(md.format({...items[4],historical:true}),"archive");
A.equal(md.format({class:"market",marketSource:"PES"}),"record");
const many=Array.from({length:340},(_,i)=>i);
const pages=Array.from({length:Math.ceil(many.length/24)},(_,i)=>md.page(many,i).rows).flat();
A.deepEqual(pages,many);
A.equal(md.page(many,999).current,14);
A.equal(md.page([],999).pages,1);
console.log("EDIÇÃO E ARQUIVO OK | imagens sem repetição, formatos distintos, 340 registros acessíveis.");
