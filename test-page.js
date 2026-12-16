const {readFileSync}=require('node:fs');
const {runInNewContext}=require('node:vm');
const assert=require('node:assert/strict');
const path=process.argv[2]||'index.html';
const html=readFileSync(path,'utf8');
class NodeMock {
  constructor(value=''){this.value=value;this.textContent='';this.disabled=false;this.events={};this.files=[];}
  addEventListener(name,fn){this.events[name]=fn;}
  fire(name){return this.events[name]();}
}
const els=Object.fromEntries([...html.matchAll(/\bid="([^"]+)"/g)].map(([,id])=>[id,new NodeMock()]));
els.example.value='rising'; els.costs.value='20';
const windowMock={document:{getElementById(id){assert.ok(id in els,'defined '+id);return els[id];}}};
for(const m of html.matchAll(/<script>([\s\S]*?)<\/script>/g))runInNewContext(m[1],windowMock);
(async()=>{
 assert.ok(html.includes("connect-src 'none'"));
 assert.equal(els.verdict.textContent,'PAPER LONG');assert.match(els.source.textContent,/Fictional practice data/);assert.match(els.reason.textContent,/Main drivers:/);
 els.run.fire('click');assert.equal(els.verdict.textContent,'PAPER LONG');
 els.example.value='falling';els.load.fire('click');els.run.fire('click');assert.equal(els.verdict.textContent,'PAPER SHORT');
 els.example.value='flat';els.load.fire('click');els.run.fire('click');assert.equal(els.verdict.textContent,'ABSTAIN');
 els.csv.value='date,close\ninvalid,0';els.csv.fire('input');els.run.fire('click');assert.equal(els.verdict.textContent,'—');assert.ok(els.error.textContent);
 const src=runInNewContext("TRMDemo.sample('falling')",windowMock);
 els.file.files=[{size:src.length,text:async()=>src}];await els.file.fire('change');assert.equal(els.run.disabled,false);
 els.run.fire('click');assert.equal(els.verdict.textContent,'PAPER SHORT');assert.match(els.source.textContent,/Your CSV/);
 els.costs.value='500';els.run.fire('click');assert.equal(els.verdict.textContent,'ABSTAIN');
 els.costs.value='';els.run.fire('click');assert.equal(els.verdict.textContent,'—');assert.ok(els.error.textContent);
 console.log('PASS: standalone HTML event handlers, three simulated outcomes, file input, cost guard, invalid input, network disabled.');
})().catch(err=>{console.error(err);process.exitCode=1;});
