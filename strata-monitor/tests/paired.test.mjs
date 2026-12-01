import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {validate} from '../dist/metrics.mjs';
import {readCells, diagnosticScope, selectTotals, assessment, values, strongest} from '../dist/detail/analytics.mjs';
const read=name=>JSON.parse(readFileSync(new URL('../dist/data/'+name, import.meta.url)));
const config=read('registry.json'), marginal=validate(config,read(config.factFile)), data=read(config.pairedFile);
const cells=readCells(config,data,marginal), model=config.models[0], quarter=config.quarters.at(-1);
const scope=diagnosticScope(config,cells,model,quarter), rules=config.rules;

test('one risk population supports two different loss denominators',()=>{
 const t={exposure:1000,claims:80,count:100,loss:100000,conditional:80000,expected:120000};
 assert.equal(values(t,'frequency').ratio,.8);
 assert.equal(values(t,'severity').ratio,1.25);
 assert.equal(values(t,'pure').ratio,100000/120000);
 assert.equal(values(t,'pure').predicted,120);
});
test('latest, baseline and decile rankings reconcile on earned exposures',()=>{
 const now=selectTotals(scope,'*',[quarter],'frequency');
 const train=selectTotals(scope,'*',scope.baseline,'frequency');
 for(const basis of ['frequency','severity']) {
   const parts=Array.from({length:10},(_,i)=>selectTotals(scope,'*',[quarter],basis,i+1,i+1));
   for(const key of Object.keys(now)) assert.ok(Math.abs(parts.reduce((v,s)=>v+s[key],0)-now[key])<1e-5);
 }
 assert.ok(train.exposure/scope.baseline.length>0);
 assert.notEqual(selectTotals(scope,model.node,[quarter],'frequency',1,1).exposure,
                 selectTotals(scope,model.node,[quarter],'severity',1,1).exposure);
});
test('unavailable member suppresses pooled results and cross-snapshot data stays out',()=>{
 const missing={...scope,cells:scope.cells.filter(r=>r.node!==model.node || r.quarter!==quarter)};
 assert.equal(selectTotals(missing,'*',[quarter],'frequency'),null);
 assert.throws(()=>readCells(config,{...data,snapshotId:'other'},marginal),/snapshot/);
 assert.throws(()=>readCells(config,{...data,rows:data.rows.slice(1)},marginal),/reconcile/);
});
test('pure premium gate needs both volumes and exact tolerance boundaries are inclusive',()=>{
 const t={claims:49,count:100,loss:115,expected:100,conditional:100};
 assert.equal(assessment(t,'pure',rules),'insufficient');
 assert.equal(assessment({...t,claims:100},'pure',rules),'action');
 assert.equal(assessment({...t,claims:100,loss:95},'pure',rules),'watch');
 assert.equal(values({...t,expected:0},'pure').ratio,null);
 assert.equal(strongest(null,rules,'severity').state,'missing');
});
