"use strict";
const A=require("node:assert/strict"),fs=require("node:fs"),vm=require("node:vm"),path=require("node:path");
const source=fs.readFileSync(path.join(__dirname,"../web/app.js"),"utf8");
// Execute the actual UI handlers with a minimal isolated DOM/API adapter.
const functions=source.slice(source.indexOf("function calendarLinkPanel(){"),source.indexOf("\nlet agendaEdit=",source.indexOf("function calendarLinkPanel(){")));
const row={opponent:"Clube fictício",date:"2030-07-01",competition:"Liga fictícia",venue:"home",match_ref:"ficticio-1"};
const data={integrity:{mode:"lab_verified"},calendar:{revision:"rev1",link_suggestions:[{fixture_id:"fixture1",row}]}};
let requests=[],reloaded=0,renders=0,blocked=false;
const ctx=vm.createContext({data,agendaBusy:false,agendaMessage:"",calendarData:()=>data.calendar,
 text:s=>String(s),date:s=>s,venueLabels:{home:"Casa"},handoffData:()=>({cases:[]}),continuous:()=>({batches:[]}),
 render:()=>{renders++},loadView:async()=>{reloaded++},fetch:async(p,o)=>{
    requests.push([p,JSON.parse(o.body)]);return {ok:!blocked,json:async()=>blocked?{error:"Agenda alterada"}:{revision:"rev2",link_suggestions:[]}};
 }});
vm.runInContext(functions,ctx);
(async()=>{
 const run=s=>vm.runInContext(s,ctx);
 A.match(run("calendarLinkPanel()"),/Confirmar vínculo/);
 A.equal(run("nextPreparation()[1]"),"preparacao");
 A.equal(requests.length,0);
 await run("confirmCalendarLink('unknown')");A.equal(requests.length,0);
 blocked=true;await run("confirmCalendarLink('fixture1')");A.match(ctx.agendaMessage,/Agenda alterada/);A.equal(reloaded,0);
 blocked=false;await run("confirmCalendarLink('fixture1')");
 A.deepEqual(requests.at(-1),["/api/calendar",{expected:"rev1",row}]);
 A.equal(reloaded,1);A.equal(run("calendarLinkPanel()"),"");
 A.equal(run("nextPreparation()[1]"),"importacoes");
 await run("confirmCalendarLink('fixture1')");A.equal(requests.length,2);
 A.ok(renders>0);A.match(source,/btn\.dataset\.calendarLink\)\{void confirmCalendarLink/);
 console.log("BETA UI OK | confirmação explícita, conflito, recarga e próxima ação");
})().catch(e=>{console.error(e);process.exitCode=1});
