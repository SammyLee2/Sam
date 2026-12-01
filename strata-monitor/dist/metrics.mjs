export const labels = {healthy:'Healthy', watch:'Watch', action:'Action needed', insufficient:'Low volume', missing:'No data', immature:'Provisional', planned:'Planned'};
const rank = {planned:0, healthy:1, insufficient:2, immature:2.5, missing:3, watch:4, action:5};
const quarterPattern = /^\d{4}-Q[1-4]$/;
const finitePositive = n => Number.isFinite(n) && n > 0;
export function validate(config, facts) {
  const assert = (condition, message) => { if (!condition) throw new Error(message); };
  assert(config.schemaVersion === 1 && facts.schemaVersion === 1 && config.snapshotId && facts.snapshotId === config.snapshotId, 'Snapshot or schema versions differ.');
  assert(JSON.stringify(facts.columns) === '["modelId","quarter","bucket","weight","actual","expected"]', 'Unexpected fact columns.');
  assert(Array.isArray(config.quarters) && config.quarters.length && config.quarters.every((q,i,a)=>quarterPattern.test(q) && (!i || a[i-1]<q)), 'Monitoring quarters must be unique and ordered.');
  const r=config.rules;
  assert(r && finitePositive(r.watchDeviation) && r.watchDeviation<r.actionDeviation && r.actionDeviation<1 && finitePositive(r.watchPSI) && r.watchPSI<r.actionPSI && Number.isFinite(r.actionPSI) && [r.minExpectedClaims,r.minSeverityClaims,r.psiSmoothing].every(finitePositive),'Invalid monitoring rules.');
  const nodes = new Map(config.nodes.map(n=>[n.id,n]));
  assert(nodes.size === config.nodes.length,'Duplicate node ID.');
  for (const n of nodes.values()) {
    assert(['Active','Planned'].includes(n.state) && typeof n.name==='string','Invalid hierarchy node.');
    const seen=new Set([n.id]);
    for(let p=n.parent;p!==null;p=nodes.get(p).parent){
      assert(nodes.has(p) && !seen.has(p),'Invalid hierarchy parent or cycle.');
      seen.add(p);
    }
  }
  const models = new Map(config.models.map(m=>[m.id,m]));
  assert(models.size===config.models.length,'Duplicate model version ID.');
  const periods=new Map();
  for(const m of models.values()){
    assert(nodes.has(m.node) && nodes.get(m.node).state==='Active' && ['frequency','severity'].includes(m.kind),'Invalid model registration.');
    assert(quarterPattern.test(m.effective) && quarterPattern.test(m.through) && m.effective<=m.through,'Invalid release window.');
    assert(Array.isArray(m.baseline) && m.baseline.length && new Set(m.baseline).size===m.baseline.length && m.baseline.every(q=>quarterPattern.test(q) && q<m.effective),'Invalid baseline.');
    assert(m.scoreUpperBounds.length===9 && m.scoreUpperBounds.every((x,i,a)=>finitePositive(x) && (!i || x>a[i-1])),'Expected nine frozen, ordered score cuts.');
    if(m.developmentHolds !== undefined){
      assert(m.developmentHolds && typeof m.developmentHolds==='object' && !Array.isArray(m.developmentHolds) &&
        Object.entries(m.developmentHolds).every(([q,why])=>config.quarters.includes(q) && m.effective<=q && q<=m.through && typeof why==='string' && why.trim()),
        'Development holds require a monitored release quarter and a reason.');
    }
    for(const other of models.values()){
      if(other.id!==m.id && other.kind===m.kind && other.node===m.node) assert(m.through<other.effective || other.through<m.effective,'Release windows overlap within a model series.');
    }
  }
  const rows=facts.rows.map(raw=>{
    assert(Array.isArray(raw) && raw.length===6,'Malformed observation.');
    const [modelId,quarter,bucket,weight,actual,expected]=raw, m=models.get(modelId);
    assert(m && (m.baseline.includes(quarter) || (config.quarters.includes(quarter) && m.effective<=quarter && quarter<=m.through)), 'Observation outside model window.');
    assert(Number.isInteger(bucket) && bucket>=1 && bucket<=10 && [weight,actual,expected].every(n=>Number.isFinite(n) && n>=0),'Invalid bucket or negative amount.');
    assert(weight>0 || (actual===0 && expected===0),'Nonzero totals with zero weight.');
    assert(m.kind==='frequency'?Number.isInteger(actual):Number.isInteger(weight),'Claim counts must be integers.');
    const key=modelId+'|'+quarter;
    if(!periods.has(key)) periods.set(key,new Set());
    assert(!periods.get(key).has(bucket),'Duplicate model/quarter/bucket.');
    periods.get(key).add(bucket);
    return {modelId,quarter,bucket,weight,actual,expected};
  });
  for(const buckets of periods.values()) assert(buckets.size===10,'Include all ten buckets, using zero rows for empty buckets.');
  for(const m of models.values()) assert(m.baseline.every(q=>periods.has(m.id+'|'+q)),'Missing training baseline.');
  return rows;
}
export const total = rows => rows.reduce((a,b)=>({weight:a.weight+b.weight,actual:a.actual+b.actual,expected:a.expected+b.expected}),{weight:0,actual:0,expected:0});
export const ratio = t => t.expected>0 ? t.actual/t.expected : null;
export const worst = states => states.reduce((a,b)=>rank[a]>=rank[b]?a:b,'planned');
export const active = (m,q)=>m.effective<=q && q<=m.through;
export function bucketTotals(rows){
  return Array.from({length:10},(_,i)=>total(rows.filter(row=>row.bucket===i+1)));
}
export function psi(current,baseline,smoothing){
  const sum = t=>t.reduce((s,r)=>s+r.weight,0);
  const n=sum(current), b=sum(baseline);
  if(!n || !b) return null;
  return current.reduce((s,r,i)=>{
    const p=(r.weight+smoothing)/(n+10*smoothing), q=(baseline[i].weight+smoothing)/(b+10*smoothing);
    return s+(p-q)*Math.log(p/q);
  },0);
}
// Allow only floating point representation error at inclusive numeric boundaries.
export function signalLevel(value, watch, action){
  const v=value+4*Number.EPSILON*Math.max(1,Math.abs(value));
  return v>=action?'action':v>=watch?'watch':'healthy';
}
export function diagnose(m,rows,quarter,rules){
  const series=rows.filter(row=>row.modelId===m.id);
  const now=series.filter(row=>row.quarter===quarter), baseline=series.filter(row=>m.baseline.includes(row.quarter));
  const latest=total(now), training=total(baseline), ae=ratio(latest);
  const buckets=bucketTotals(now), baseBuckets=bucketTotals(baseline), drift=psi(buckets,baseBuckets,rules.psiSmoothing);
  const hold=m.developmentHolds?.[quarter];
  const low=m.kind==='frequency'?latest.expected<rules.minExpectedClaims:latest.weight<rules.minSeverityClaims;
  const aeState=ae===null?'missing':hold?'immature':low?'insufficient':signalLevel(Math.abs(ae-1),rules.watchDeviation,rules.actionDeviation);
  const psiState=drift===null?'missing':low?'insufficient':signalLevel(drift,rules.watchPSI,rules.actionPSI);
  const reasons=[];
  if(aeState==='watch'||aeState==='action') reasons.push('A/E · '+labels[aeState]+' · '+(100*Math.abs(ae-1)).toFixed(1)+'% '+(ae>=1?'above':'below')+' expected.');
  if(aeState==='missing') reasons.push('A/E · No usable expected denominator.');
  if(hold) reasons.push('Development · '+hold);
  if(low && now.length) reasons.push('Volume · Below the '+(m.kind==='frequency'?rules.minExpectedClaims+' expected':rules.minSeverityClaims+' observed')+' claim minimum.');
  if(psiState==='watch'||psiState==='action') reasons.push('PSI · '+labels[psiState]+' · Score mix PSI is '+drift.toFixed(3)+'.');
  if(psiState==='missing') reasons.push('PSI · No usable current or training weights.');
  if(!reasons.length) reasons.push('A/E and score mix are within the monitoring thresholds.');
  const state=worst([aeState,psiState]);
  return {model:m,latest,training,ae,baseAE:ratio(training),drift,buckets,baseBuckets,state,aeState,psiState,reasons};
}
export function descendants(nodes,id){
  const ids=new Set([id]);
  for(let size=-1;size!==ids.size;){
    size=ids.size;
    for(const n of nodes) if(ids.has(n.parent)) ids.add(n.id);
  }
  return ids;
}
export function portfolioAE(models,rows,quarter,kind){
  const selected=models.filter(m=>active(m,quarter) && m.kind===kind);
  if(!selected.length) return null;
  const ids=new Set(selected.map(m=>m.id)), eligible=rows.filter(r=>ids.has(r.modelId) && r.quarter===quarter);
  if(new Set(eligible.map(r=>r.modelId)).size!==ids.size) return null;
  return ratio(total(eligible));
}
