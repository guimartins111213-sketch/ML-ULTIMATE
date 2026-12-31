"use strict";
const A=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),M=require("../web/matchday.js");
const used=new Set();
const press=M.illustration({class:"continuous_response"},used);
A.equal(press.file,"editorial-imprensa.webp");
A.match(M.illustrationMarkup(press),/width="720" height="405" loading="lazy" decoding="async"/);
A.match(M.illustrationMarkup(press),/Imagem ilustrativa · gerada por IA · não retrata o acontecimento/);
A.equal(M.illustration({class:"r16_question"},used),null);
const fan=M.illustration({class:"editorial_reaction"},used);
A.equal(fan.file,"editorial-torcida.webp");
const news=M.illustration({class:"qwen_editorial"},used);
A.equal(news.file,"editorial-estadio.webp");
const room=M.illustration({class:"storylet",audience:"Comissão técnica"},used);
A.equal(room.file,"editorial-vestiario.webp");
for(const obj of [
 {class:"fact"}, {class:"ocr_fact"}, {class:"analysis"},{class:"market",marketSource:"PES"},
 {class:"qwen_editorial",historical:true},{class:"dialogue_response",private:true},
 {class:"storylet",audience:"Diretoria"},{class:"storylet",audience:"Desconhecido"},
 {class:"squad",squadSource:"PES"}
])A.equal(M.illustration(obj,new Set()),null);
let bytes=0;
for(const a of [press,fan,news,room]){
 const b=fs.readFileSync(path.join(__dirname,"../web",a.file));
 A.equal(b.toString("ascii",0,4),"RIFF");A.equal(b.toString("ascii",8,12),"WEBP");bytes+=b.length;
}
A.ok(bytes<140000);A.equal(used.size,4);
console.log("ACERVO EDITORIAL OK | 4 WebP, "+bytes+" bytes; origem e contexto, sem repetição, sem imagens de conversas privadas");
