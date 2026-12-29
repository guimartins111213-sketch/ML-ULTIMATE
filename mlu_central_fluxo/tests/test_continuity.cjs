"use strict";
const A=require("node:assert/strict"),fs=require("fs"),S=require("../web/storylets.js"),M=require("../web/narrative_memory.js");
const {data,raw,ga}=JSON.parse(fs.readFileSync(0,"utf8")),career="Internacional:2027";
const matches=S.snapshots(data),first=matches.slice(0,-1),c=M.context(data,matches);
A.equal(matches.length,5);A.equal(matches.at(-1).ga,ga);
let old=raw;
if(!old){
 const j=S.fresh(first),model=S.replay(first,j,career),e=model.active[0],chosen=S.decide(first,j,e.id,"review_cover",career);
 old=M.encode(M.context(data,first),chosen,{...M.empty(),response16:{match:first.at(-1).id,text:"Resposta TESTE, não publicada."}},first,S,career);
}
const decoded=M.decode(old,c,matches,S,career);
A.equal(decoded.status,"ok");A.equal(decoded.journal.decisions.length,1);A.ok(decoded.entries.response16);
const model=S.replay(matches,decoded.journal,career),ok=ga<=1;
A.equal(model.invalidDecisions,0);A.equal(model.events[0].status,ok?"resolved":"open");A.equal(model.events[0].cycle,ok?1:2);
const followup=model.log.filter(x=>x.phase==="followup"||x.phase==="reopened");A.equal(followup.length,1);A.equal(followup[0].goalsConceded,ga);
A.deepEqual(model,S.replay(matches,decoded.journal,career));const ids=S.reactions(model).map(x=>x.id);A.equal(new Set(ids).size,ids.length);
const entry={...decoded.entries,responsesNext:[{match:matches.at(-1).id,text:"Coletiva SINTÉTICA só para teste."}]};
const saved=M.encode(c,decoded.journal,entry,matches,S,career);
A.equal(M.decode(saved,c,matches,S,career).status,"ok");
A.equal(M.decode(saved,M.context(data,first),first,S,career).status,"unavailable");
A.equal(M.validEntries({...entry,responsesNext:[...entry.responsesNext,...entry.responsesNext]},c),false);
A.equal(data.integrity.revision,4);A.equal(data.integrity.applied_matches,2);
console.log(JSON.stringify({raw:saved}));
