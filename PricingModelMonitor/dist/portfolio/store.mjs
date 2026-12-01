import {validateDecisions,summaryDecision,decisionClass} from './decisions.mjs';
import {active, diagnose, validate, worst, labels} from '../metrics.mjs';
import {assessment, diagnosticScope, measures, readCells, selectTotals, strongest, values} from '../detail/analytics.mjs';

export function displayName(node) {
  return node.id==='stl' ? 'STL' : node.name;
}

export function unpack(registry, facts, paired) {
  const config={...registry,nodes:registry.nodes.map(n=>({...n,name:displayName(n)}))};
  const rows=validate(config,facts);
  return {config,rows,cells:paired?readCells(config,paired,rows):null};
}

export function legacyCatalog(snapshot) {
  const {config}=snapshot, quarter=config.quarters.at(-1);
  const models=config.models.filter(m=>active(m,quarter));
  const nodes=[...new Set(models.map(m=>m.node))];
  return {current:nodes.map(node=>{
    const group=models.filter(m=>m.node===node), n=config.nodes.find(n=>n.id===node);
    return {id:node,product:n.name,coverageId:node,rateReviewVersion:null,
      evaluations:[{month:null,quarter,state:'ready',snapshot}]};
  }),history:[]};
}

const amountKeys=['exposure','claims','count','loss','conditional','expected'];
function validAmounts(t) {
  return t && amountKeys.every(k=>Number.isFinite(t[k])&&t[k]>=0) && Number.isInteger(t.claims);
}
function savedMonthly(e,p) {
  const r=e.monthly;
  if(!validAmounts(r.totals) || (r.training && !validAmounts(r.training)) ||
      !(r.rules?.watchDeviation>0 && r.rules.actionDeviation>r.rules.watchDeviation && r.rules.minExpectedClaims>0 && r.rules.minSeverityClaims>0))
    throw Error('Invalid saved monthly totals or review thresholds.');
  if(!r.currency || (r.training && !(r.trainingQuarters>0)))throw Error('Invalid saved training benchmark or currency.');
  const model={id:p.coverageId+'-frequency',release:r.modelVersion||null,node:p.coverageId,kind:'frequency'};
  const node={id:p.coverageId,name:p.coverageId==='stl'?'STL':p.coverageId};
  return {monthly:r,model,config:{currency:r.currency,nodes:[node],rules:r.rules},
    scope:{quarter:e.month,baseline:[],pairs:[{node}],models:[]},ds:[]};
}
// Freeze the as-of view while walking the release in valuation order.
function attachSources(evaluations,p) {
  const previous={}, priorMonths=new Map();
  let common=null;
  for(const e of evaluations) {
    priorMonths.set(e.month,e);
    if(!e.metricResults){
      if(e.state!=='ready' || !e.snapshot)continue;
      const ctx=contextFor(e,p.coverageId);
      if(!ctx)continue;
      const t=slice(ctx,initialSelection(p)).latest;
      if(!t)continue;
      const statusMap={action:'ACTION',watch:'WATCH',healthy:'HEALTHY',insufficient:'LOW_VOLUME',missing:'NO_DENOMINATOR'};
      for(const k of ['frequency','severity']){
        const v=values(t,k),level=statusMap[assessment(t,k,ctx.config.rules)];
        if(level)previous[k]={month:e.month,lossValuationDate:e.lossValuationDate,lastSuccessfulAt:e.lastSuccessfulAt,
          modelVersion:ctx.config.models.find(m=>m.kind===k&&m.node===p.coverageId)?.release,
          actualRate:v.actual,expectedRate:v.predicted,ae:v.ratio,state:level,
          actual:k==='frequency'?t.claims:t.loss,expected:k==='frequency'?t.count:t.conditional};
      }
      common={month:e.month,pureAE:values(t,'pure').ratio};
      continue;
    }
    const rows={...e.metricResults};
    for(const k of ['frequency','severity']){
      const row=rows[k];
      if(!row.month && row.state==='MODEL_MONTH_MISMATCH' && previous[k]){
        rows[k]=previous[k];
        continue;
      }
      if(row.month){
        const source=priorMonths.get(row.month);
        rows[k]={...row,lastSuccessfulAt:row.lastSuccessfulAt??source?.lastSuccessfulAt,
          modelVersion:row.modelVersion??source?.modelVersions?.[k]??source?.registry?.models.find(m=>m.kind===k)?.release};
        previous[k]=rows[k];
      }
    }
    e.metricResults=validateDecisions(rows,e.month);
    if(rows.pure.month===e.month && rows.frequency.month===e.month && rows.severity.month===e.month)
      common={month:e.month,pureAE:rows.pure.ae};
    e.latestCommon=e.latestCommon??common;
  }
}

export function loadCatalog(raw) {
  if(raw.schemaVersion!==1) throw Error('Unsupported portfolio schema.');
  const result={current:[],history:[]};
  for(const shelf of Object.keys(result)) {
    const ids=new Set();
    if(!Array.isArray(raw[shelf]))throw Error('Invalid portfolio shelf.');
    for(const p of raw[shelf]) {
      if(typeof p.id!=='string'||!p.id||ids.has(p.id)||!p.product||!p.coverageId||!Array.isArray(p.evaluations))throw Error('Invalid or duplicate product registration.');
      ids.add(p.id);
      const months=new Set();
      const evaluations=p.evaluations.map(e=>{
        if(!/^\d{4}(0[1-9]|1[0-2])$/.test(e.month)||months.has(e.month))throw Error('Invalid or duplicate evaluation month.');
        if(!['ready','actuals_missing','prediction_failed'].includes(e.state))throw Error('Unknown evaluation state.');
        months.add(e.month);
        let snapshot=null;
        if(e.registry && e.facts) {
          snapshot=unpack(e.registry,e.facts,e.paired);
          if(!snapshot.config.quarters.includes(e.quarter))throw Error('Evaluation quarter is absent from its snapshot.');
        }
        if(e.metricResults)validateDecisions(e.metricResults,e.month);
        if(e.state==='ready'&&!snapshot&&!e.monthly&&!e.metricResults)throw Error('A completed evaluation requires its saved observations.');
        return {...e,snapshot,monthlyContext:e.monthly?savedMonthly(e,p):null};
      }).sort((a,b)=>a.month.localeCompare(b.month));
      attachSources(evaluations,p);
      result[shelf].push({...p,product:p.product==='SCL'?'STL':p.product,evaluations});
    }
  }
  return result;
}

export function periodOf(product,month) {
  const entries=product.evaluations;
  const attempt=product.lastAttempt;
  const input=attempt && (!month || attempt.month===month) ? attempt : month ? entries.find(e=>e.month===month) : entries.at(-1);
  if(!input)return {input:null,used:null};
  const used=input.state==='prediction_failed' ? entries.filter(e=>e.state==='ready').at(-1) : input;
  return {input,used:used??null};
}

export function contextFor(e,coverage) {
  if(e?.monthlyContext)return e.monthlyContext;
  if(!e?.snapshot)return null;
  const {config,rows,cells}=e.snapshot;
  const model=config.models.find(m=>m.node===coverage&&m.kind==='frequency'&&active(m,e.quarter));
  if(!model || !cells)return null;
  const scope=diagnosticScope(config,cells,model,e.quarter);
  const ds=config.models.filter(m=>active(m,e.quarter)).map(m=>diagnose(m,rows,e.quarter,config.rules));
  return {config,model,scope,ds};
}

export function slice(ctx,state) {
  if(!ctx)return {};
  if(ctx.monthly) {
    const {totals:latest,training,rules}=ctx.monthly;
    return {latest,training,ds:[],signal:strongest(latest,rules,state.metric)};
  }
  const [lo,hi]=state.band.split('-').map(Number), {scope,config}=ctx;
  const get=periods=>selectTotals(scope,state.coverage,periods,state.basis,lo,hi);
  const latest=get([scope.quarter]),training=get(scope.baseline);
  const ids=new Set(scope.pairs.filter(p=>state.coverage==='*'||p.node.id===state.coverage).flatMap(p=>[p.freq,p.sev]));
  const ds=ctx.ds.filter(d=>ids.has(d.model.id));
  const signal=strongest(latest,config.rules,state.metric);
  return {latest,training,ds,signal};
}

export function initialSelection(p) {
  return {coverage:p.coverageId,basis:'frequency',band:'1-10',metric:'pure',group:'band',sort:'deviation'};
}

export function productSummary(p,archived=false) {
  const latestReady=p.evaluations.filter(e=>e.state==='ready').at(-1);
  const {input,used}=periodOf(p,archived && latestReady?latestReady.month:null);
  const ctx=contextFor(used,p.coverageId), state=initialSelection(p), s=slice(ctx,state);
  let status='missing', reason='No completed evaluation';
  if(input?.state==='actuals_missing')return {input,used,ctx,...s,status:'pending',reason:'Actual claims and losses have not arrived.'};
  if(input?.state==='prediction_failed')return {input,used,ctx,...s,status:'failed',reason:used?'Prediction failed. Showing last successful evaluation.':'Prediction failed. No previous result.'};
  if(used?.metricResults && !ctx?.scope?.cells){
    const d=summaryDecision(used.metricResults);
    return {input,used,ctx,...s,status:decisionClass(d.state),reason:measures[d.key].label+' · '+d.reason};
  }
  if(s.latest) {
    const segment=flaggedAcrossRankings(ctx,state)[0];
    status=worst([s.signal.state,...s.ds.map(d=>d.psiState),...(segment?[segment.state]:[])]);
    const ae=values(s.latest,s.signal.metric).ratio;
    const drift=s.ds.find(d=>d.psiState===status && ['watch','action'].includes(status));
    if(s.signal.state===status && ['action','watch'].includes(status))
      reason=measures[s.signal.metric].label+' '+(Math.abs(ae-1)*100).toFixed(1)+'% '+(ae>=1?'above':'below')+' expected';
    else if(drift)reason=drift.model.kind+' score PSI '+drift.drift.toFixed(3);
    else if(segment?.state===status)reason=segment.basis+' score D'+segment.decile+' · '+measures[segment.metric].label+' A/E '+segment.ratio.toFixed(3)+'×';
    else if(status==='insufficient')reason=s.latest.claims+' observed / '+s.latest.count.toFixed(1)+' expected claims · below volume floor';
    else reason=status==='healthy'?'Calibration and score mix within tolerance':status==='missing'?'Expected denominator unavailable or zero':labels[status];
  }
  return {input,used,ctx,...s,status,reason};
}

export function flaggedDeciles(ctx,state) {
  if(!ctx||ctx.monthly)return [];
  const {scope,config}=ctx;
  return Array.from({length:10},(_,i)=>i+1).flatMap(decile=>{
    const t=selectTotals(scope,state.coverage,[scope.quarter],state.basis,decile,decile);
    if(!t)return [];
    const signal=strongest(t,config.rules,state.metric);
    if(!['action','watch'].includes(signal.state))return [];
    return [{decile,...signal,ratio:values(t,signal.metric).ratio}];
  }).sort((a,b)=>Number(b.state==='action')-Number(a.state==='action')||Math.abs(b.ratio-1)-Math.abs(a.ratio-1));
}

export function flaggedAcrossRankings(ctx,state) {
  return ['frequency','severity'].flatMap(basis=>
    flaggedDeciles(ctx,{...state,basis}).map(hit=>({...hit,basis}))
  ).sort((a,b)=>Number(b.state==='action')-Number(a.state==='action')||Math.abs(b.ratio-1)-Math.abs(a.ratio-1));
}
