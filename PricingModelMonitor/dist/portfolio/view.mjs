import {decisionClass,decisionLabels,decisionReason,metricKeys,monthLabel,clockLabel} from './decisions.mjs';
import {esc,fmt} from '../ui.mjs';
import {labels} from '../metrics.mjs';
import {assessment,measures,selectTotals,values} from '../detail/analytics.mjs';
import {comparisonTable,filters,colors,options} from '../detail/components.mjs';
import {legend,renderChart} from '../chart.mjs';
import {contextFor,flaggedAcrossRankings,flaggedDeciles,initialSelection,periodOf,productSummary,slice} from './store.mjs';

const stateNames={...decisionLabels,...labels,pending:'Awaiting actuals',failed:'Prediction failed'};
const unit=(key,currency)=>key==='frequency'?'claims / 100 PY':key==='severity'?currency+' / claim':currency+' / PY';
const ratio=v=>Number.isFinite(v)?fmt(v,3)+'×':'—';
const number=(v,d=0)=>Number.isFinite(v)?fmt(v,d):'—';
const monthName=m=>m ? m.slice(0,4)+'-'+m.slice(4) : 'Not supplied';
const exposure=v=>number(v,v!=null && !Number.isInteger(v)?3:0);
const dateName=d=>d || 'Not supplied';
const status=s=>'<span class="review-state '+esc(s)+'"><i></i>'+esc(stateNames[s]||s)+'</span>';
const arrow='<span class="open-arrow" aria-hidden="true">↗</span>';
const route=(s,p,month)=>'#/'+s+'/'+encodeURIComponent(p.id)+(month?'?month='+encodeURIComponent(month):'');
const navLink=(href,title,current)=>'<a href="'+esc(href)+'"'+(current?' aria-current="page"':'')+'>'+esc(title)+'</a>';
const cardHead=(title,meta='')=>'<div class="sheet-title"><h2>'+esc(title)+'</h2><span>'+esc(meta)+'</span></div>';
const mini=(k,v)=>'<div><dt>'+esc(k)+'</dt><dd>'+esc(v)+'</dd></div>';
const lossDate=e=>e?.lossValuationDate || null;
const summaryOrder={failed:0,action:1,MODEL_MONTH_MISMATCH:2,PERIOD_UNMATCHED:2,LOSS_BASIS_HOLD:2,ACTUAL_MISSING:3,CREDIBILITY_UNKNOWN:5,watch:2,pending:3,immature:4,missing:5,insufficient:6,healthy:7};

function shell(shelf,content,source,detail) {
  return '<div class="book"><header class="book-top"><a href="#/" class="book-brand" aria-label="Strata portfolio"><span class="brand-mark" aria-hidden="true">≋</span>Strata</a><span class="book-name">Pricing monitor</span><nav aria-label="Portfolio navigation">'+
    navLink('#/','Current',shelf==='current')+navLink('#/history','History',shelf==='history')+'</nav><span class="edition">'+esc(source||'Local portfolio')+'</span></header><main id="main" class="book-main">'+
    (detail?'<div class="trail">'+navLink(shelf==='history'?'#/history':'#/',shelf==='history'?'History':'Current',false)+' <span>/</span> '+esc(detail)+'</div>':'')+content+'</main></div>';
}
function table(headers,body,label) {
  return '<div class="book-scroll"><table class="ledger" aria-label="'+esc(label)+'"><thead><tr>'+headers.map(x=>'<th scope="col">'+esc(x)+'</th>').join('')+'</tr></thead><tbody>'+body+'</tbody></table></div>';
}
function listPage(catalog,shelf) {
  const archive=shelf==='history';
  const rows=catalog[shelf].map(p=>({p,s:productSummary(p,archive)})).sort((a,b)=>summaryOrder[a.s.status]-summaryOrder[b.s.status]||a.p.product.localeCompare(b.p.product));
  const title=archive?'Review history':'Portfolio review';
  let html='<div class="book-heading"><div><div class="section-label">'+(archive?'History':'Current portfolio')+'</div><h1>'+title+'</h1></div><div class="counter"><b>'+rows.length+'</b> '+(archive?'archived':'active')+' '+(rows.length===1?'release':'releases')+'</div></div>';
  const cols=archive?['Product / coverage','Rate review','Last successful month','Loss valuation date','Status at close','Key reason']:['Product / coverage','Rate review','Latest evaluation','Review status','Key reason'];
  const body=rows.map(({p,s})=>{
    const link=route(shelf,p,archive && s.used?.state==='ready'?s.used.month:null), coverage=s.ctx?.config.nodes.find(n=>n.id===p.coverageId)?.name??(p.coverageId==='stl'?'STL':p.coverageId);
    const usable=archive?p.evaluations.filter(e=>e.state==='ready').at(-1):s.input;
    return '<tr><th><a class="row-link" href="'+esc(link)+'">'+esc(p.product)+' '+arrow+'</a><small>'+esc(coverage)+'</small></th><td class="digits">'+esc(p.rateReviewVersion||'Not supplied')+'</td><td class="digits">'+esc(monthName(usable?.month))+'</td>'+
      (archive?'<td class="digits">'+esc(dateName(lossDate(usable)))+'</td>':'')+'<td>'+status(s.status)+'</td><td>'+esc(s.reason)+'</td></tr>';
  }).join('');
  html+=table(cols,body,title);
  if(!rows.length)html+='<p class="book-empty">'+(archive?'No product releases in History.':'No active product releases in the main folder.')+'</p>';
  if(!archive && rows.length) {
    const watch=rows.filter(({s})=>(s.latest||s.used?.metricResults)&&s.input?.state==='ready');
    if(watch.length) {
      html+=cardHead('Calibration across products','A/E · latest snapshot per product')+
      table(['Coverage','Frequency','Severity','Pure premium','Earned exposure'],watch.map(({p,s})=>{
        const v=k=>s.used?.metricResults?ratio(s.used.metricResults[k].ae)+'<small>'+esc(monthLabel(s.used.metricResults[k].month))+'</small>':ratio(values(s.latest,k).ratio);
        return '<tr><th><a href="'+esc(route(shelf,p))+'">'+esc(s.ctx?.config.nodes.find(n=>n.id===p.coverageId)?.name??(p.coverageId==='stl'?'STL':p.product))+'</a></th>'+['frequency','severity','pure'].map(k=>'<td class="digits">'+v(k)+'</td>').join('')+'<td class="digits">'+exposure(s.latest?.exposure??s.used?.totals?.exposure)+' PY</td></tr>';
      }).join(''),'Calibration across products');
    }
  }
  if(!archive){
    const hits=rows.flatMap(({p,s})=>s.input?.state==='ready'?flaggedAcrossRankings(s.ctx,initialSelection(p)).map(h=>({p,h})):[]);
    if(hits.length)html+=cardHead('Segments requiring review','Ranked score deciles')+table(['Product','Segment','Signal','A/E','Review status'],hits.sort((a,b)=>Number(b.h.state==='action')-Number(a.h.state==='action')||Math.abs(b.h.ratio-1)-Math.abs(a.h.ratio-1)).slice(0,8).map(({p,h})=>{
      const query=new URLSearchParams({decile:String(h.decile),metric:h.metric,basis:h.basis});
      return '<tr><th>'+esc(p.product)+'</th><td><a href="'+esc(route(shelf,p)+'?'+query)+'">'+(h.basis==='frequency'?'Frequency':'Severity')+' D'+h.decile+' '+arrow+'</a></td><td>'+esc(measures[h.metric].label)+'</td><td class="digits">'+ratio(h.ratio)+'</td><td>'+status(h.state)+'</td></tr>';
    }).join(''),'Flagged segments');
  }
  if(archive && rows.length){
    const saved=rows.flatMap(({p})=>p.evaluations.filter(e=>e.state==='ready').map(e=>({p,e}))).sort((a,b)=>String(b.e.month).localeCompare(String(a.e.month)));
    if(saved.length)html+=cardHead('Saved evaluations','Open a month to inspect its frozen results')+table(['Evaluation month','Product','Rate review','Loss valuation date','Snapshot'],saved.map(({p,e})=>'<tr><th><a href="'+esc(route(shelf,p,e.month))+'">'+esc(monthName(e.month))+' '+arrow+'</a></th><td>'+esc(p.product)+'</td><td>'+esc(p.rateReviewVersion)+'</td><td>'+esc(dateName(lossDate(e)))+'</td><td>Completed evaluation</td></tr>').join(''),'Saved evaluations');
  }
  return html;
}
function comparison(ctx,s,input,state) {
  const pending=input?.state==='actuals_missing',{latest,training}=s,c=ctx.config.currency;
  const markup=Object.entries(measures).map(([k,m])=>{
    const x=latest?values(latest,k):{},b=training?values(training,k):{};
    const supplied=state.band==='1-10' && state.coverage===ctx.model.node ? input.metricResults?.[k] : null;
    const stateCode=supplied?decisionClass(supplied.state):pending?'pending':latest?assessment(latest,k,ctx.config.rules):'missing';
    return '<tr><th scope="row"><button class="metric-choice" data-w-metric="'+k+'" aria-pressed="'+(state.metric===k)+'">'+esc(m.label)+'</button><small>'+esc(unit(k,c))+'</small></th>'+(input.month?'<td class="source-date">'+esc(monthLabel(input.displayMonth||input.month))+'</td>':'')+
      [pending?'—':number(x.actual,2),number(x.predicted,2),pending?'—':ratio(supplied?supplied.ae:x.ratio),number(b.actual,2),number(b.predicted,2),ratio(b.ratio)].map(v=>'<td class="digits">'+v+'</td>').join('')+
      '<td>'+status(stateCode)+(supplied?'<small>'+esc(decisionReason(supplied))+'</small>':latest&&!pending&&x.ratio===null?'<small>Zero denominator</small>':'')+'</td></tr>';
  }).join('');
  return '<div class="sheet-title"><h2>Calibration</h2><span>Earned exposure <b>'+exposure(latest?.exposure)+' PY</b> · Training avg / quarter <b>'+exposure(training?training.exposure/(ctx.monthly?.trainingQuarters||ctx.scope.baseline.length):null)+' PY</b></span></div><div class="book-scroll"><table class="ledger calibration"><thead><tr><th rowspan="2">Measure</th>'+(input.month?'<th rowspan="2">Prediction month used</th>':'')+'<th colspan="3">Selected snapshot</th><th colspan="3">Training benchmark</th><th rowspan="2">Review status</th></tr><tr>'+['Actual','Expected','A/E','Actual','Expected','A/E'].map(s=>'<th>'+s+'</th>').join('')+'</tr></thead><tbody>'+markup+'</tbody></table></div>'+(!training?'<p class="table-note">Training benchmark not supplied for this release.</p>':'');
}
function signals(ctx,s,state,missing) {
  const hits=missing?[]:flaggedDeciles(ctx,state);
  const sliceText=Object.entries(measures).flatMap(([k,m])=>{
    if(!s.latest || missing)return [];
    const code=assessment(s.latest,k,ctx.config.rules);
    if(code==='healthy')return [];
    const a=values(s.latest,k).ratio;
    const reason=code==='missing'?'Expected denominator is zero':code==='immature'?s.latest.holds[k].join(' / '):code==='insufficient'?'Below claim volume threshold':fmt(Math.abs(a-1)*100,1)+'% '+(a>=1?'above':'below')+' expected';
    return ['<li>'+status(code)+'<span>'+esc(m.label)+' · '+esc(reason)+'</span></li>'];
  }).join('');
  const psi=s.ds.map(d=>'<li>'+status(missing?'pending':d.psiState)+'<span>'+esc(d.model.kind==='frequency'?'Frequency · exposure mix':'Severity · observed claim mix')+'</span><b>'+(!missing?number(d.drift,3):'—')+'</b></li>').join('');
  return '<div class="signals"><section>'+cardHead('Segment A/E','Selected slice')+'<ul>'+ (sliceText||'<li>'+(missing?'Awaiting actuals':s.latest?'Within tolerance':'No comparable observations')+'</li>')+'</ul>'+
    (hits.length?'<div class="inspect"><span>Inspect</span>'+hits.slice(0,3).map(h=>'<button data-w-decile="'+h.decile+'" data-w-focus="'+h.metric+'">D'+h.decile+' · '+esc(measures[h.metric].label)+' '+ratio(h.ratio)+' ↗</button>').join('')+'</div>':'')+
    '</section><section>'+cardHead('Score drift','Whole-model PSI')+'<ul>'+psi+'</ul></section></div>';
}
function trends(p,e,state,ctx,drawJobs) {
  const monthly=e.month!=null;
  const k=state.metric,m=measures[k], arr=p.evaluations.filter(x=>x.month && x.month<=e.month);
  if(e.month && !arr.some(x=>x.month===e.month))arr.push(e);
  const points=(monthly?arr:[e]).map(item=>{
    if(item.state==='prediction_failed')return {};
    const c=contextFor(item,p.coverageId);
    if(!c){
      const r=item.metricResults?.[k];
      if(!r || r.month!==item.month || state.band!=='1-10')return {};
      return {actual:r.actualRate,expected:r.expectedRate,ae:r.ae,base:r.training?.ae};
    }
    const part=slice(c,state), val=part.latest?values(part.latest,k):{};
    return {actual:item.state==='actuals_missing'?null:val.actual,expected:val.predicted,ae:item.state==='actuals_missing'?null:val.ratio,base:part.training?values(part.training,k).ratio:null};
  });
  const periods=monthly?arr.map(x=>monthName(x.month)):[e.quarter];
  const u=unit(k,ctx.config.currency), tol=ctx.config.rules.watchDeviation,band=[1-tol,1+tol];
  const shared={labels:periods,xLabel:monthly?'Evaluation month (YYYY-MM)':'Evaluation quarter',pointLabels:monthly?periods.map(x=>x+' cumulative contract snapshot'):periods,height:188};
  const rate=[{name:'Actual',color:colors.actual,values:points.map(v=>v.actual??null)},{name:'Expected',color:colors.predicted,dash:true,values:points.map(v=>v.expected??null)}];
  const ae=[{name:'Snapshot A/E',color:colors.actual,values:points.map(v=>v.ae??null)},{name:'Training A/E',color:colors.baseline,dash:true,values:points.map(v=>v.base??null)}];
  drawJobs.push({...shared,series:rate,yLabel:u,money:k!=='frequency'},{...shared,series:ae,yLabel:'Actual / expected (×)',ratio:true,band});
  const suffix=monthly?'by cumulative monthly snapshot':'at the selected quarter';
  const plot=(title,keys,n)=>'<section><h3>'+esc(title)+'</h3>'+legend(keys)+'<div class="chart" data-w-chart="'+n+'"></div></section>';
  return cardHead('Snapshot trend',m.label)+'<div class="book-charts">'+plot('Actual & expected '+suffix,rate,0)+plot('A/E '+suffix,[...ae,{name:'Management tolerance '+fmt(band[0],2)+'×–'+fmt(band[1],2)+'×',fill:true,color:colors.band}],1)+'</div>';
}
function segmentTable(ctx,state) {
  const {scope,config}=ctx,[lo,hi]=state.band.split('-').map(Number);
  let entries;
  if(state.group==='coverage')entries=scope.pairs.filter(p=>state.coverage==='*'||p.node.id===state.coverage).map(p=>({key:'coverage',id:p.node.id,name:p.node.name,low:lo,high:hi,coverage:p.node.id}));
  else {
    const ranges=state.group==='band'?[[1,3],[4,7],[8,10]]:Array.from({length:10},(_,i)=>[i+1,i+1]);
    entries=ranges.map(([a,b])=>[Math.max(lo,a),Math.min(hi,b)]).filter(([a,b])=>a<=b).map(([a,b])=>({key:'band',id:a+'-'+b,name:a===b?'Decile '+a:'D'+a+'–D'+b,low:a,high:b,coverage:state.coverage}));
  }
  for(const r of entries){const get=qs=>selectTotals(scope,r.coverage,qs,state.basis,r.low,r.high);r.latest=get([scope.quarter]);r.training=get(scope.baseline);}
  return comparisonTable(entries,state.metric,config.currency,config.rules,state.group,state.sort);
}
function publishedComparison(p,e,shelf,state) {
  const rows=e.metricResults;
  const codeBadge=r=>'<span class="review-state '+esc(decisionClass(r.state))+'" data-state="'+esc(r.state)+'"><i></i>'+esc(decisionLabels[r.state])+'</span>';
  const body=metricKeys.map(k=>{
    const r=rows[k],currency=e.currency||e.registry?.currency||p.currency;
    const rateUnit=k==='frequency'?'claim count':currency||'loss amount';
    const meta=r.month?monthLabel(r.month):'—';
    return '<tr data-source-month="'+esc(r.month||'')+'"><th scope="row"><button class="metric-choice" data-w-metric="'+k+'" aria-pressed="'+(state.metric===k)+'">'+esc(measures[k].label)+'</button><small>'+esc(rateUnit)+'</small></th>'+
      '<td class="source-date">'+esc(meta)+'</td><td class="digits">'+number(r.actual,2)+'</td><td class="digits">'+number(r.expected,2)+'</td><td class="digits">'+ratio(r.ae)+'</td>'+
      [number(r.training?.actual,2),number(r.training?.expected,2),ratio(r.training?.ae)].map(v=>'<td class="digits">'+v+'</td>').join('')+'<td>'+codeBadge(r)+'<small>'+esc(decisionReason(r))+'</small></td></tr>';
  }).join('');
  let html=cardHead('Calibration','Observed and expected totals for the prediction month on each row')+
    table(['Measure','Prediction month used','Actual','Expected','A/E','Training actual','Training expected','Training A/E','Decision and reason'],body,'Published calibration');
  const common=e.latestCommon;
  if(rows.pure.state==='MODEL_MONTH_MISMATCH' && common?.month){
    html+='<p class="common-reference">Last common month <a href="'+esc(route(shelf,p,common.month))+'">'+esc(monthLabel(common.month))+'</a> · Pure premium A/E <b>'+ratio(common.pureAE)+'</b></p>';
  }
  const sources=['frequency','severity'].map(k=>{
    const r=rows[k];return '<tr><th>'+esc(measures[k].label)+'</th><td>'+esc(r.modelVersion||'Not supplied')+'</td><td>'+esc(monthLabel(r.month))+'</td><td>'+esc(dateName(r.lossValuationDate))+'</td><td>'+esc(clockLabel(r.lastSuccessfulAt))+'</td></tr>';
  }).join('');
  return html+cardHead('Prediction sources')+table(['Model','Model version','Latest prediction month at evaluation','Actual loss valuation date','Last successful publication'],sources,'Prediction sources');
}

function publishedTrend(p,e,state,jobs) {
  const key=state.metric;
  const points=p.evaluations.filter(v=>v.month<=e.month).map(v=>{
    const r=v.metricResults?.[key];
    if(r)return {month:v.month,ratio:r.month===v.month?r.ae:null};
    const ctx=contextFor(v,p.coverageId);
    const t=ctx?slice(ctx,state).latest:null;
    return {month:v.month,ratio:t?values(t,key).ratio:null};
  });
  if(!points.some(v=>v.ratio!=null))return '';
  const ae={name:'Snapshot A/E',color:colors.actual,values:points.map(v=>v.ratio)};
  const d=e.rules?.watchDeviation;
  const band=Number.isFinite(d)?[1-d,1+d]:null;
  const legendItems=[ae];
  if(band)legendItems.push({name:'Management tolerance '+fmt(band[0],2)+'×–'+fmt(band[1],2)+'×',fill:true,color:colors.band});
  jobs.push({series:[ae],labels:points.map(v=>monthLabel(v.month)),pointLabels:points.map(v=>monthLabel(v.month)+' cumulative contract snapshot'),height:165,xLabel:'Evaluation month (YYYY-MM)',yLabel:'Actual / expected (×)',ratio:true,band});
  return cardHead(measures[key].label+' A/E by cumulative monthly snapshot')+legend(legendItems)+'<div class="chart" data-w-chart="0"></div>';
}

function detailPage(p,shelf,month,state,jobs) {
  const {input,used}=periodOf(p,month),ctx=contextFor(used,p.coverageId);
  const coverage=ctx?.config.nodes.find(n=>n.id===p.coverageId)?.name??(p.coverageId==='stl'?'STL':p.coverageId);
  const label=shelf==='history'?'Archived rate review':'Rate review';
  const months=[...new Set([...p.evaluations.map(e=>e.month),input?.month].filter(Boolean))].sort().reverse();
  const nodes=ctx?.config.nodes||[];
  const node=nodes.find(n=>n.id===p.coverageId), parent=nodes.find(n=>n.id===node?.parent);
  const line=parent && parent.name!==p.product ? parent.name+' / ' : '';
  const evaluation=months.length && input?.month?'<label class="month-select">Evaluation month <select data-w-month>'+options(months.map(m=>[m,monthName(m)]),input.month)+'</select></label>':'';
  let html='<div class="book-heading"><div><div class="section-label">'+esc(line)+esc(label)+' · '+esc(p.rateReviewVersion||p.product)+'</div><h1>'+esc(coverage)+'</h1></div>'+evaluation+'</div>';
  const mr=used?.metricResults, mixed=mr&&mr.frequency.month!==mr.severity.month;
  const latestPrediction=mr?[mr.frequency.month,mr.severity.month].filter(Boolean).sort().at(-1):used?.state==='ready'?used.month:null;
  const info=mini('Latest prediction month',monthLabel(latestPrediction))+mini('Actual loss valuation date',mixed?'See model rows':dateName(lossDate(used)))+
      mini('Frequency / severity models',ctx?.scope.pairs[0]?.freq ? [ctx.scope.pairs[0].freq,ctx.scope.pairs[0].sev].map(id=>ctx.config.models.find(m=>m.id===id)?.release||'—').join(' / ') : ctx?.model.release||[mr?.frequency.modelVersion,mr?.severity.modelVersion].filter(Boolean).join(' / ')||'Not supplied')+mini('Last successful month',monthName(p.evaluations.filter(e=>e.state==='ready'&&(!input?.month||e.month<=input.month)).at(-1)?.month))+
      (used?.lastSuccessfulAt?mini('Last successful refresh',used.lastSuccessfulAt.replace('T',' ').replace('+00:00',' UTC')):'');
  html+='<dl class="detail-meta">'+info+'</dl>';
  if(!input)return html+'<p class="book-empty">No saved evaluation for this release.</p>';
  if(input.state==='prediction_failed')html+='<p class="audit-warning">'+status('failed')+' '+esc(input.reason||'Prediction run failed.')+' '+(used?'Showing the last successful snapshot from '+esc(monthName(used.month))+'.':'No successful result is available.')+'</p>';
  if(input.state==='actuals_missing')html+='<p class="audit-warning">'+status('pending')+' Actual claims and losses have not been received for this snapshot.</p>';
  if(mr && !ctx?.scope?.cells)return html+publishedComparison(p,used,shelf,state)+publishedTrend(p,used,state,jobs);
  if(!ctx){
    const pred=input.predictionSummary;
    if(input.state==='actuals_missing' && pred){
      html+=cardHead('Expected outcomes','Actuals outstanding')+table(['Expected claims','Exposure-based expected loss','Currency'],'<tr><td>'+number(pred.expectedClaims,2)+'</td><td>'+number(pred.expectedLoss,2)+'</td><td>'+esc(pred.currency||'Not supplied')+'</td></tr>','Expected outcomes');
    }
    return html+'<p class="book-empty">No completed calibration is available for this evaluation.</p>';
  }
  if(state.coverage!=='*'&&!ctx.scope.pairs.some(x=>x.node.id===state.coverage))state.coverage=p.coverageId;
  const s=slice(ctx,state),pending=input.state==='actuals_missing';
  html+=(ctx.monthly?'':filters(ctx.scope,state))+comparison(ctx,s,{...input,displayMonth:used.month},state)+signals(ctx,s,state,pending);
  html+=trends(p,input.month?input:used,state,ctx,jobs);
  if(!pending && !ctx.monthly)html+=segmentTable(ctx,state);
  if(ctx.monthly){
    const t=s.latest;
    html+=cardHead('Source totals',monthName(used.month)+' · cumulative contract snapshot')+table(['Period exposure (PY)','Observed claims','Expected claims','Actual loss ('+ctx.config.currency+')','Conditional expected loss','Exposure-based expected loss'],
      '<tr>'+[exposure(t.exposure),pending?'—':number(t.claims),number(t.count,2),pending?'—':number(t.loss,2),pending?'—':number(t.conditional,2),number(t.expected,2)].map(v=>'<td class="digits">'+v+'</td>').join('')+'</tr>','Source totals');
    return html;
  }
  const modelLinks=ctx.scope.pairs.filter(pair=>state.coverage==='*'||pair.node.id===state.coverage).flatMap(pair=>[pair.freq,pair.sev]).map(id=>'<a href="#/model/'+encodeURIComponent(id)+'?'+new URLSearchParams({quarter:used.quarter,book:p.id,shelf,month:used.month||''}).toString()+'">'+esc(id)+' ↗</a>');
  if(!pending)html+='<div class="model-links"><span>Full model diagnostics</span>'+modelLinks.join('')+'</div>';
  return html;
}
export function showBook(app,catalog,shelf,id,month,source,notice='') {
  const p=id?catalog[shelf].find(p=>p.id===id):null, state=p?initialSelection(p):null;
  if(state){const query=new URLSearchParams(location.hash.split('?')[1]), d=query.get('decile');if(/^(?:[1-9]|10)$/.test(d))state.band=d+'-'+d;if(['frequency','severity'].includes(query.get('basis')))state.basis=query.get('basis');if(Object.hasOwn(measures,query.get('metric')))state.metric=query.get('metric');}
  let jobs,observer;
  function draw(){app.querySelectorAll('[data-w-chart]').forEach((el,i)=>renderChart(el,jobs[i]));}
  function render() {
    jobs=[];
    const main=id?(p?detailPage(p,shelf,month,state,jobs):'<h1>Release unavailable</h1>'):listPage(catalog,shelf);
    app.innerHTML=shell(shelf,notice+main,source,p?.product);draw();
    document.title=(p?(p.coverageId==='stl'?'STL':p.product):shelf==='history'?'Review history':'Portfolio review')+' · Strata';
  }
  render();
  const change=e=>{
    if(e.target.hasAttribute('data-w-month')){location.hash=route(shelf,p,e.target.value);return;}
    if(e.target.dataset.md){state[e.target.dataset.md]=e.target.value;render();app.querySelector('[data-md="'+e.target.dataset.md+'"]')?.focus({preventScroll:true});}
  };
  const click=e=>{
    const b=e.target.closest('button');if(!b||!state)return;
    if(b.dataset.wMetric)state.metric=b.dataset.wMetric;
    else if(b.dataset.wDecile){state.band=b.dataset.wDecile+'-'+b.dataset.wDecile;state.metric=b.dataset.wFocus;}
    else if(b.dataset.mdSlice)state[b.dataset.mdKey]=b.dataset.mdSlice;
    else if(b.dataset.mdAction==='reset')Object.assign(state,initialSelection(p));else return;
    render();if(b.dataset.wDecile||b.dataset.mdSlice)app.querySelector('.md-filters')?.scrollIntoView({block:'nearest'});
    app.querySelector('[data-w-metric="'+state.metric+'"]')?.focus({preventScroll:true});
  };
  if(p){app.addEventListener('click',click);app.addEventListener('change',change);observer=new ResizeObserver(draw);observer.observe(app);}
  return ()=>{app.removeEventListener('click',click);app.removeEventListener('change',change);observer?.disconnect();};
}
