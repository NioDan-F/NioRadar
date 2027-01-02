// Isolate the local speech queue and ranking from OS voice availability.
const fs = require('fs'),vm=require('vm'),assert=require('assert/strict');
const source = fs.readFileSync('site/personal.js','utf8');
const dummy = {addEventListener(){},textContent:'',dataset:{},hidden:false,replaceChildren(){},lang:''};
let state = {};
const context={
  $:id=>state[id] ||= {...dummy,dataset:{}},
  window:{addEventListener(){}},SpeechSynthesisUtterance:class{constructor(t){this.text=t;}},
  speechSynthesis:{getVoices(){return [{lang:'vi-VN',localService:true}]},speak(x){context.current=x;},cancel(){}},
  Date,sessionStorage:{setItem(k,v){context[k]=v;},getItem(k){return context[k]??null;}},
  saved:[],feed:[],wasRead:new Set(),terms:[],mentions(){},brands:{},matchesWatch:()=>false,heat:()=>1,byHeat:()=>0
};
context.window.speechSynthesis=context.speechSynthesis;
context.window.SpeechSynthesisUtterance=context.SpeechSynthesisUtterance;
vm.runInNewContext(source,context);
assert(context.visitBaseline(['A']).has('A'));
assert(!context.visitBaseline(['A','B']).has('B'));
context.feed=[{id:1,tags:['AI']},{id:2,tags:['Chip']},{id:3,tags:['AI']}];
context.wasRead.add(1);
assert.deepEqual(context.recommend(context.feed).map(x=>x.id),[3,2,1]);
const button={textContent:'Nghe',dataset:{}};
context.listen(button,['Chào','Bạn'],'vi',{});
assert.equal(context.current.text,'Chào');
context.current.onend();
assert.equal(context.current.text,'Bạn');
context.current.onend();
assert.equal(button.textContent,'Nghe');
let status={};
context.listen(button,['Test'],'en',status);
assert.match(status.textContent,/tiếng Anh/);
console.log('PASS: reload, local recommendations, speech playback queue and missing voice');
