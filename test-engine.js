const assert=require('node:assert/strict');
const t=require('node:test');
const agent=require('./engine.js');
for(const [mode,want] of [['rising','LONG'],['falling','SHORT'],['flat','ABSTAIN']]) {
  t('synthetic '+mode+' produces '+want,()=>{
    const r=agent.decide(agent.csv(agent.sample(mode)),20);
    assert.equal(r.dir,want);
    assert.ok(r.trainEnds<r.validStarts&&r.validStarts<r.observed);
    assert.equal(r.drivers.length,2);
  });
}
t('the same data and costs give the same answer',()=>{
  let h=agent.csv(agent.sample('rising'));
  assert.deepEqual(agent.decide(h,20),agent.decide(h,20));
});
t('higher explicit costs can block an entry',()=>{
  let h=agent.csv(agent.sample('rising'));
  assert.equal(agent.decide(h,500).dir,'ABSTAIN');
});
t('reject nonnumber cost and out-of-range costs',()=>{
  let h=agent.csv(agent.sample('rising'));
  for(const cost of [NaN,-1,501,Infinity]) assert.throws(()=>agent.decide(h,cost),/costs/);
});
t('reject missing or duplicate days, typed text, zero and bad dates',()=>{
  const ls=agent.sample('rising').split('\n');
  const absent=ls.filter((_,i)=>i!==43).join('\n');
  const duplicate=[...ls.slice(0,43),ls[42],...ls.slice(43)].join('\n');
  for(const s of [absent,duplicate,[ls[0],ls[1].slice(0,10)+',0',...ls.slice(2)].join('\n'),ls.join('\n').replace('2025-01-02','2025-02-31'),'foo,bar\n1,2']){
    assert.throws(()=>agent.csv(s));
  }
});
t('CSV path and generated scenario path match',()=>{
  let text=agent.sample('falling');
  assert.equal(agent.decide(agent.csv('\uFEFF'+text.replace(/\n/g,'\r\n')),20).dir,'SHORT');
});
