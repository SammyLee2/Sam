// Run with node check_ui.mjs PATH_TO_APP_DIST [PATH_TO_PUBLISHED_DATA].
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {resolve,join} from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
const here=fileURLToPath(new URL('.',import.meta.url));
const dist=resolve(process.argv[2]||join(here,'../strata-monitor/dist'));
const dir=resolve(process.argv[3]||join(here,'staged/scl-golden-2027q1-r1'));
const read=name=>JSON.parse(readFileSync(join(dir,name),'utf8'));
const moduleAt=name=>import(pathToFileURL(join(dist,name)).href);
const {validate,diagnose,signalLevel}=await moduleAt('metrics.mjs');
const {readCells,diagnosticScope,selectTotals,assessment,values}=await moduleAt('detail/analytics.mjs');
const {kpis,signalReasons}=await moduleAt('detail/components.mjs');
const reg=read('registry.json'),r=reg.rules,q='2027-Q1';
assert.equal(reg.snapshotId,'scl-golden-2027q1-r1');
const margins=validate(reg,read(reg.factFile)),cells=readCells(reg,read(reg.pairedFile),margins);
function csv(file){
 const [header,...body]=readFileSync(join(here,file),'utf8').trim().split(/\r?\n/).map(l=>l.split(','));
 return body.map(line=>Object.fromEntries(header.map((field,i)=>[field,line[i]])));
}
const keys=['frequency','severity','pure'];
function card(html,metric){return html.split('data-md-metric="'+metric+'"')[1].split('</button>')[0];}
for(const t of csv('expected_kpis.csv')){
 const m=reg.models.find(m=>m.kind==='frequency' && m.effective<=t.quarter && t.quarter<=m.through);
 assert.equal(m.release,t.release);
 const scope=diagnosticScope(reg,cells,m,t.quarter),lo=t.decile==='all'?1:+t.decile,hi=t.decile==='all'?10:+t.decile;
 const get=qs=>selectTotals(scope,'stl',qs,t.ranking,lo,hi);
 const now=get([t.quarter]),train=get(m.baseline),html=kpis(now,train,m.baseline.length,'frequency',r);
 assert.equal(now.exposure,+t.latest_exposure);
 assert.equal(train.exposure/m.baseline.length,+t.training_avg_exposure);
 for(const k of keys){
   assert.equal(assessment(now,k,r),t[k+'_status']);
   assert.equal(values(train,k).ratio,1);
   assert.ok(card(html,k).includes('<strong>'+t[k+'_ui']+'×</strong>'));
   assert.ok(card(html,k).includes('md-'+t[k+'_status']));
 }
}
const model=reg.models.find(m=>m.id==='stl-frequency-2027');
const scope=diagnosticScope(reg,cells,model,q);
const total=selectTotals(scope,'stl',[q],'frequency');
for (const basis of ['frequency','severity']){
 const parts=[2,8].map(d=>selectTotals(scope,'stl',[q],basis,d,d));
 for(const k of ['exposure','claims','count','loss','conditional','expected']) assert.equal(parts[0][k]+parts[1][k],total[k]);
}
const ds=reg.models.filter(m=>m.effective<=q && q<=m.through).map(m=>diagnose(m,margins,q,r));
for(const d of ds){
 const f=d.model.kind==='frequency';
 assert.equal(d.aeState,f?'watch':'healthy');assert.equal(d.psiState,'watch');
 assert.ok(Math.abs(d.drift-(f?.11569554336227247:.13294471970685304))<1e-12);
}
const reason=signalReasons(total,r,ds);
for(const part of ['Frequency A/E','Pure premium A/E','0.116','0.133','whole-model PSI','selected slice']) assert.ok(reason.includes(part));
for(const e of csv('edge_cases.csv')){
 const t={exposure:1000,count:+e.expected_claims,claims:+e.claims,loss:+e.actual_loss,conditional:+e.conditional_expected_loss,expected:+e.expected_loss};
 if(+e.loss_hold)t.holds={severity:['Valuation pending'],pure:['Valuation pending']};
 const html=kpis(t,null,2,'frequency',r);
 for(const k of keys){
   assert.equal(assessment(t,k,r),e[k+'_status'],e.case+' '+k);
   const expected=e[k+'_display']?e[k+'_display']+'×':'—';
   assert.ok(card(html,k).includes('<strong>'+expected+'</strong>'),e.case+' '+k);
 }
}
for(const [v,expected] of [[.09999,'healthy'],[.10,'watch'],[.24999,'watch'],[.25,'action']])assert.equal(signalLevel(v,r.watchPSI,r.actionPSI),expected);
const flag='Loss basis awaits approval',holdConfig=structuredClone(reg);
holdConfig.models.find(m=>m.id==='stl-severity-2027').developmentHolds={[q]:flag};
validate(holdConfig,read(reg.factFile));
const held=selectTotals(diagnosticScope(holdConfig,cells,model,q),'stl',[q],'frequency');
assert.deepEqual(keys.map(k=>assessment(held,k,r)),['watch','immature','immature']);
const sev=diagnose(holdConfig.models.find(m=>m.id==='stl-severity-2027'),margins,q,r);
assert.equal(sev.aeState,'immature');assert.equal(sev.psiState,'watch');assert.ok(signalReasons(held,r,[sev]).includes(flag));
console.log('PASS: 6 UI selections, both rankings preserve all totals, 14 edge rows, 4 PSI limits, 2 independent signal reasons and release-level development hold.');
