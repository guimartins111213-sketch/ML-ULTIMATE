/* Memória narrativa, nunca fonte de fatos. Valida referências contra API atual.
   Schema V2 distinto do diário de escolhas V1. Sem I/O neste módulo. */
(function(root,factory){const api=factory();if(typeof module==="object"&&module.exports)module.exports=api;else root.MLUMemory=api})(typeof globalThis!=="undefined"?globalThis:this,function(){
 "use strict";
 const SCHEMA="MLU_NARRATIVE_V2", LIMIT=8000000;
 const obj=x=>x!==null&&typeof x==="object"&&!Array.isArray(x);
 const exact=(x,keys)=>obj(x)&&Object.keys(x).length===keys.length&&keys.every(k=>Object.prototype.hasOwnProperty.call(x,k));
 const clean=(x,max)=>typeof x==="string"&&x.length<=max&&x.trim()===x;
 const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
 function context(data,matches){
   const f=data.factual, i=data.integrity, c=data.career;
   return {scope:[c.club,c.season,i.revision,i.reference_sha256,i.mode],
     refs:matches.map(m=>[m.id,m.source]),
     r15:f.pending_match.match_id,
     r16:matches.find(m=>m.id===f.next_match.match_id&&m.origin==="ocr_partial")?.id||null,
     nextIds:matches.filter(m=>m.origin==="ocr_partial"&&m.id!==f.next_match.match_id).map(m=>m.id),
     plan:f.next_match.match_id,
     focus:data.flow.available_focus.map(x=>x.id)};
 }
 function compatible(previous,current){
   return same(previous.scope,current.scope)&&Array.isArray(previous.refs)&&previous.refs.length<=current.refs.length&&previous.refs.every((ref,i)=>same(ref,current.refs[i]));
 }
 function empty(){return {reviewSeen:false,deferred:false,response15:null,response16:null,plan:null}}
 function validEntries(e,c){
   if(!(exact(e,["reviewSeen","deferred","response15","response16","plan"])||exact(e,["reviewSeen","deferred","response15","response16","plan","responsesNext"]))||typeof e.reviewSeen!=="boolean"||typeof e.deferred!=="boolean")return false;
   if(e.response15!==null&&(!exact(e.response15,["match","text"])||e.response15.match!==c.r15||!clean(e.response15.text,2000)||!e.response15.text||e.deferred))return false;
   if(e.response16!==null&&(!exact(e.response16,["match","text"])||!c.r16||e.response16.match!==c.r16||!clean(e.response16.text,1000)||!e.response16.text))return false;
   if(e.plan!==null&&(!exact(e.plan,["match","focus","note"])||e.plan.match!==c.plan||!c.focus.includes(e.plan.focus)||!clean(e.plan.note,800)))return false;
   if(e.responsesNext!==undefined){
     if(!Array.isArray(e.responsesNext)||e.responsesNext.length>(c.nextIds||[]).length)return false;
     const seen=new Set(), ids=new Set(c.nextIds||[]);
     for(const a of e.responsesNext){
       if(!exact(a,["match","text"])||!ids.has(a.match)||seen.has(a.match)||!clean(a.text,1000)||!a.text)return false;
       seen.add(a.match);
     }
   }
   return true;
 }
 function encode(c,journal,entries,matches,engine,career){
   if(!c.refs.length||!validEntries(entries,c))throw Error("Memória inválida.");
   const j=engine.validateJournal(journal,matches);
   if(!j||engine.replay(matches,j,career).invalidDecisions)throw Error("Diário incompatível.");
   const raw=JSON.stringify({schema:SCHEMA,scope:c.scope,refs:c.refs,journal:j,entries});
   if(raw.length>LIMIT)throw Error("Memória excede o limite.");
   return raw;
 }
 function decode(raw,c,matches,engine,career){
   if(typeof raw!=="string"||raw.length>LIMIT)return {status:"invalid"};
   let b;try{b=JSON.parse(raw)}catch(_){return {status:"invalid"}}
   if(!exact(b,["schema","scope","refs","journal","entries"])||b.schema!==SCHEMA||!Array.isArray(b.scope)||b.scope.length!==5||
      !Array.isArray(b.refs)||!b.refs.length||
      !b.refs.every(r=>Array.isArray(r)&&r.length===2&&r.every(x=>typeof x==="string"&&x.length<=200)))return {status:"invalid"};
   if(!compatible(b,c))return {status:"unavailable"};
   const j=engine.validateJournal(b.journal,matches);
   const ids=new Set(b.refs.map(r=>r[0]));
   if(!j||!ids.has(j.start)||j.decisions.some(x=>!ids.has(x.match))||
      engine.replay(matches,j,career).invalidDecisions||!validEntries(b.entries,c)||
      (b.entries.response15&&!ids.has(b.entries.response15.match))||
      (b.entries.response16&&!ids.has(b.entries.response16.match))||(b.entries.responsesNext||[]).some(a=>!ids.has(a.match)))return {status:"invalid"};
   return {status:"ok",journal:j,entries:b.entries};
 }
 // V1 was not bound to report hashes. Only import after opt-in and validate
 // every decision against present evidence. Does not restore past quotes.
 function legacy(raw,matches,engine,career){
   if(typeof raw!=="string"||raw.length>LIMIT)return null;
   try{const j=engine.validateJournal(JSON.parse(raw),matches);return j&&!engine.replay(matches,j,career).invalidDecisions?j:null}catch(_){return null}
 }
 return Object.freeze({context,compatible,empty,validEntries,encode,decode,legacy});
});
