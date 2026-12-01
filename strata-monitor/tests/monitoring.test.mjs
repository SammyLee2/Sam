import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {active,diagnose,portfolioAE,validate,worst,descendants} from '../dist/metrics.mjs';
const read=name=>JSON.parse(readFileSync(new URL('../dist/data/'+name,import.meta.url)));
const config=read('registry.json'), facts=read(config.factFile), rows=validate(config,facts);
const q=config.quarters.at(-1), rules=config.rules;
const freq=config.models.find(m=>m.kind==='frequency'), sev=config.models.find(m=>m.kind==='severity');
const row=(model,quarter,bucket,weight,actual,expected)=>({modelId:model.id,quarter,bucket,weight,actual,expected});
const mock=(m,actual,expected,weight=200)=>[row(m,q,1,weight,actual,expected),row(m,m.baseline[0],1,weight,expected,expected)];
test('snapshot and hierarchy are internally consistent',()=>{
  assert.ok(config.models.length>0);assert.ok(rows.length>0);
  for(const m of config.models){assert.ok(descendants(config.nodes,m.node).has(m.node));}
});
test('A/E aggregates numerator and denominator instead of averaging model or bucket ratios',()=>{
 const other={...freq,id:'second-frequency'};
 const sample=[row(freq,q,1,1000,50,100),row(other,q,1,250,25,10)];
 assert.equal(portfolioAE([freq,other],sample,q,'frequency'),75/110);
 assert.equal(portfolioAE([freq,other],sample.slice(1),q,'frequency'),null);
 assert.equal(portfolioAE([freq],[],q,'severity'),null);
});
test('severity isolates claim size and uses actual claim count as weight',()=>{
 const d=diagnose(sev,mock(sev,1_190_000,1_000_000,100),q,rules);
 assert.equal(d.ae,1.19);assert.equal(d.latest.actual/d.latest.weight,11900);assert.equal(d.state,'action');
});
test('inclusive two-sided A/E thresholds, volume and missing data',()=>{
 for(const [value,state] of [[100,'healthy'],[105,'watch'],[95,'watch'],[115,'action'],[85,'action']])
   assert.equal(diagnose(freq,mock(freq,value,100),q,rules).state,state);
 assert.equal(diagnose(freq,mock(freq,90,40),q,rules).state,'insufficient');
 assert.equal(diagnose(sev,mock(sev,90000,50000,20),q,rules).state,'insufficient');
 assert.equal(diagnose(freq,mock(freq,10,0),q,rules).state,'missing');
 assert.equal(diagnose(freq,[],q,rules).ae,null);
});
test('score-mix changes can independently trigger review',()=>{
 const sample=[row(freq,freq.baseline[0],1,950,95,95),row(freq,freq.baseline[0],2,50,5,5),
 row(freq,q,1,100,10,10),row(freq,q,2,900,90,90)];
 const d=diagnose(freq,sample,q,rules);assert.equal(d.ae,1);assert.ok(d.drift>rules.actionPSI);assert.equal(d.state,'action');
});
test('new releases are scoped to their own baseline and effective window',()=>{
 const successor={...freq,id:'new-release',effective:'2027-Q1',through:'2028-Q4',baseline:['2025-Q1']};
 const old=row(freq,'2025-Q1',1,100,5000,100), training=row(successor,'2025-Q1',1,100,98,100), recent=row(successor,'2027-Q1',1,100,101,100);
 assert.equal(active(freq,'2027-Q1'),false);assert.equal(active(successor,'2027-Q1'),true);
 assert.equal(diagnose(successor,[old,training,recent],'2027-Q1',rules).baseAE,.98);
 assert.equal(portfolioAE([freq,successor],[old,training,recent],'2027-Q1','frequency'),1.01);
});
test('snapshot guard rejects mixing releases, duplicate buckets and incomplete quarters',()=>{
 assert.throws(()=>validate(config,{...facts,snapshotId:'stale'}),/versions differ/);
 assert.throws(()=>validate(config,{...facts,rows:[...facts.rows,facts.rows[0]]}),/Duplicate/);
 assert.throws(()=>validate(config,{...facts,rows:facts.rows.slice(1)}),/ten buckets/);
});
test('planned sectors stay out of health totals',()=>{
 assert.equal(worst([]),'planned');assert.equal(worst(['healthy','watch','action']),'action');
});
