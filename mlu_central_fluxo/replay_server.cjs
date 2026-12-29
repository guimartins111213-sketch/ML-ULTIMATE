"use strict";
// Single rule engine, shared with the browser. No second implementation of the catalog.
const fs=require("fs"),S=require("./web/storylets.js"),M=require("./web/narrative_memory.js");
const {view,raw}=JSON.parse(fs.readFileSync(0,"utf8"));
const matches=S.snapshots(view),career=view.career.club+":"+view.career.season;
const ctx=M.context(view,matches);
const decoded=M.decode(raw,ctx,matches,S,career);
if(decoded.status!=="ok"){console.log(JSON.stringify({status:decoded.status}));process.exit(0)}
const model=S.replay(matches,decoded.journal,career);
if(model.invalidDecisions){console.log(JSON.stringify({status:"invalid"}));process.exit(0)}
const evaluations=model.log.filter(x=>["followup","reopened"].includes(x.phase)).map(x=>({
 id:x.id,matchId:x.matchId,eventId:x.eventId,phase:x.phase,rule:x.rule,goalsConceded:x.goalsConceded
}));
console.log(JSON.stringify({status:"verified",pending_refs:ctx.refs.length-JSON.parse(raw).refs.length,
 decisions:model.journal.decisions.length,match_count:matches.length,evaluations,
 timeline_ids:model.log.map(x=>x.id),reaction_ids:S.reactions(model).map(x=>x.id)}));
