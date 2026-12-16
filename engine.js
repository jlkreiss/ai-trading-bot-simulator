/* TRM experimental paper decision demo. No network, wallet, or order access. */
const TRMDemo = (() => {
  const H = 5, DAY = 86400000, NAMES = ['3-day momentum','10-day momentum','20-day momentum','10-day volatility'];
  const mean = x => x.reduce((a,b)=>a+b,0)/x.length;
  const stdev = x => {const a=mean(x);return Math.sqrt(mean(x.map(v=>(v-a)**2)));};
  const dot = (a,b) => a.reduce((s,v,i)=>s+v*b[i],0);
  const endDate = m => new Date(m).toISOString().slice(0,10);
  function csv(s) {
    if(typeof s!=='string'||s.length>500000) throw Error('Use a CSV under 500 KB.');
    const lines=s.replace(/^\uFEFF/,'').trim().split(/\r?\n/);
    if(lines.shift()?.toLowerCase().replace(/ /g,'')!=='date,close') throw Error('The header must be date,close.');
    if(lines.length<120||lines.length>2500) throw Error('Provide 120–2,500 daily closes.');
    let last=null;
    return lines.map((row,j)=>{
      const parts=row.split(',').map(p=>p.trim());
      const [d,c]=parts, t=Date.parse(d+'T00:00:00Z'),v=Number(c);
      if(parts.length!==2||!/^\d{4}-\d{2}-\d{2}$/.test(d)||!Number.isFinite(t)||endDate(t)!==d||!/^\d+(?:\.\d+)?$/.test(c)||!Number.isFinite(v)||v<=0||v>1e12)
        throw Error('Invalid date or close on line '+(j+2)+'.');
      if(last!==null&&t-last!==DAY) throw Error('Daily UTC dates must be consecutive and strictly increasing (line '+(j+2)+').');
      last=t; return {date:d,close:v};
    });
  }
  function sample(mode='rising') {
    if(!['rising','falling','flat'].includes(mode)) throw Error('Unknown example.');
    let seed=741131, price=100; const list=['date,close'];
    for(let i=0;i<230;i++){
      seed=(Math.imul(seed,1664525)+1013904223)>>>0;
      const base = i<205 ? Math.cos(i/13)*.0057+(seed/4294967296-.5)*.003 : (mode==='rising'?.006:mode==='falling'?-.006:Math.sin(i*Math.PI/2)*.0004);
      price*=Math.exp(base);
      list.push(endDate(Date.UTC(2025,0,1)+i*DAY)+','+price.toFixed(5));
    }
    return list.join('\n');
  }
  function features(log,i){
    return [log[i]-log[i-3],log[i]-log[i-10],log[i]-log[i-20],stdev(Array.from({length:10},(_,k)=>log[i-k]-log[i-k-1]))];
  }
  function solve(A,y){
    const W=A.map((r,i)=>[...r,y[i]]),n=y.length;
    for(let j=0;j<n;j++){
      let m=j;for(let i=j+1;i<n;i++) if(Math.abs(W[i][j])>Math.abs(W[m][j]))m=i;
      [W[j],W[m]]=[W[m],W[j]];
      const p=W[j][j];if(Math.abs(p)<1e-12)throw Error('History is too uniform to fit the model.');
      for(let k=j;k<=n;k++)W[j][k]/=p;
      for(let i=0;i<n;i++)if(i!==j){const q=W[i][j];for(let k=j;k<=n;k++)W[i][k]-=q*W[j][k];}
    }
    return W.map(r=>r[n]);
  }
  function fit(xs,ys){
    const u=NAMES.map((_,j)=>mean(xs.map(x=>x[j]))), sd=NAMES.map((_,j)=>Math.max(1e-9,stdev(xs.map(x=>x[j]))));
    const scale=x=>[1,...x.map((v,j)=>Math.max(-5,Math.min(5,(v-u[j])/sd[j])))];
    const z=xs.map(scale),dim=z[0].length;
    const A=Array.from({length:dim},(_,j)=>Array.from({length:dim},(_,k)=>z.reduce((s,w)=>s+w[j]*w[k],0)+(j===k&&j>0?4:0)));
    const b=Array.from({length:dim},(_,j)=>z.reduce((s,w,i)=>s+w[j]*ys[i],0)),w=solve(A,b);
    return {predict:x=>dot(scale(x),w),contrib:x=>scale(x).slice(1).map((v,j)=>v*w[j+1])};
  }
  function decide(rows,costBps){
    if(!Number.isFinite(costBps)||costBps<0||costBps>500)throw Error('Enter estimated round-trip costs from 0 to 500 basis points.');
    if(!Array.isArray(rows)||rows.length<120||rows.some(x=>!Number.isFinite(x.close)||x.close<=0))throw Error('Valid daily history required.');
    const log=rows.map(x=>Math.log(x.close)), last=log.length-1, cut=Math.floor(log.length*.70);
    const xs=[],ys=[];
    // Training labels end strictly before the first calibration observation.
    for(let i=20;i+H<cut;i++){xs.push(features(log,i));ys.push(log[i+H]-log[i]);}
    const model=fit(xs,ys), errs=[];
    // Non-overlapping labels in the later calibration segment, with no refit.
    for(let i=cut;i+H<=last;i+=H)errs.push(Math.abs(model.predict(features(log,i))-(log[i+H]-log[i])));
    errs.sort((a,b)=>a-b);
    const uncertainty=errs[Math.floor(.75*(errs.length-1))];
    const estimate=model.predict(features(log,last));
    const threshold=Math.log1p(costBps/10000)+uncertainty;
    const dir=estimate>threshold?'LONG':estimate<-threshold?'SHORT':'ABSTAIN';
    const drivers=model.contrib(features(log,last)).map((v,i)=>({name:NAMES[i],value:v})).sort((a,b)=>Math.abs(b.value)-Math.abs(a.value)).slice(0,2);
    return {dir,estimate,threshold,uncertainty,drivers,horizon:H,training:xs.length,calibration:errs.length,trainEnds:rows[cut-1].date,validStarts:rows[cut].date,observed:rows[last].date,feeBps:costBps};
  }
  return {csv,sample,decide};
})();
if(typeof module!=='undefined')module.exports=TRMDemo;
