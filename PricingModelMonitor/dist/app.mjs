import {active,bucketTotals,descendants,diagnose,labels,portfolioAE,ratio,total,validate,worst} from './metrics.mjs';
import {esc,fmt,icon,qname,titleCase,xfmt} from './ui.mjs';
import {legend,renderChart} from './chart.mjs';
import {refreshNotice} from './refresh.mjs';

import {readCells} from './detail/analytics.mjs';
import {defaults, mountDiagnostics} from './detail/view.mjs';

import {displayName,legacyCatalog,loadCatalog,periodOf} from './portfolio/store.mjs';
import {showBook} from './portfolio/view.mjs';
let catalog, homeSnapshot, closeBook, monthlyContext;
const app=document.querySelector('#app');
let pairedRows, pairedError, detailState, closeDetail, refreshStatus;
let config,rows,quarter,diagnostics,route='',chartJobs=[],range=7,registryFilter='all',registryQuery='',calibrationView='current';
const colors={frequency:'#227a63',severity:'#c58b3b',baseline:'#73877e'};
const nameOf=id=>config.nodes.find(n=>n.id===id)?.name??'';
const modelName=m=>nameOf(m.node)+' '+titleCase(m.kind);
const dateText=s=>!s?'Not supplied':new Intl.DateTimeFormat('en-NZ',{day:'numeric',month:'short',year:'numeric',timeZone:'UTC'}).format(new Date(s+'T00:00:00Z'));
const uri=id=>encodeURIComponent(id);
const link=(r,body,cls='',attrs='')=>'<a href="#/'+esc(r)+'" class="'+cls+'" '+attrs+'>'+body+'</a>';
const pill=state=>'<span class="pill '+state+'"><i></i>'+esc(labels[state])+'</span>';
const smallIcon=(name,cls='')=>'<span class="icon-tile '+cls+'">'+icon(name,19)+'</span>';
const namedIcon=(i,title,sub,cls='')=>'<span class="named">'+smallIcon(i,cls)+'<span><strong>'+esc(title)+'</strong>'+(sub?'<small>'+esc(sub)+'</small>':'')+'</span></span>';
const sectRoute=n=>'sector/'+uri(n.id);
const modRoute=m=>'model/'+uri(m.id);
const innerTitle=(title,sub)=>'<div><h2>'+esc(title)+'</h2>'+(sub?'<p class="panel-sub">'+esc(sub)+'</p>':'')+'</div>';
const empty=text=>'<div class="empty">'+icon('layers',24)+'<p>'+esc(text)+'</p></div>';
const select=(id,label,items,current,lead='')=>'<label class="select '+(lead?'with-icon':'')+'">'+(lead?icon(lead,16):'')+'<select id="'+id+'" aria-label="'+esc(label)+'">'+items.map(([value,name])=>'<option value="'+esc(value)+'" '+(String(value)===String(current)?'selected':'')+'>'+esc(name)+'</option>').join('')+'</select>'+icon('down',13)+'</label>';
function ancestry(id){const res=[];for(let node=config.nodes.find(n=>n.id===id);node;node=config.nodes.find(n=>n.id===node.parent))res.unshift(node);return res;}
function scoped(id){if(!id)return config.models;const ids=descendants(config.nodes,id);return config.models.filter(m=>ids.has(m.node));}
function count(s){return diagnostics.filter(d=>d.state===s).length;}
function queue(ds){const priority={action:0,watch:1,immature:2,missing:3,insufficient:4};return ds.filter(d=>d.state in priority).sort((a,b)=>priority[a.state]-priority[b.state] || Math.abs(b.ae-1)-Math.abs(a.ae-1));}
function heading(title,sub,control=true){return '<div class="page-heading"><div><h1>'+esc(title)+'</h1><p>'+esc(sub)+'</p></div>'+(control?select('period','Reporting quarter',[...config.quarters].reverse().map(q=>[q,qname(q)]),quarter,'calendar'):'')+'</div>';}
function chart(id,opts){chartJobs.push([id,opts]);return '<div id="'+id+'" class="chart"></div>';}
function kpi(label,value,detail,i,theme='neutral',href=''){
  const body='<div class="k-label">'+esc(label)+smallIcon(i,theme)+'</div><div class="k-value">'+esc(value)+'</div><div class="k-note">'+esc(detail)+'</div>';
  return href?link(href,body,'kpi '+theme):'<div class="kpi '+theme+'">'+body+'</div>';
}
function side(){
  const currentNode=route.startsWith('sector/')?route.slice(7):route.startsWith('model/')?config.models.find(m=>m.id===route.slice(6))?.node:null;
  const sector=currentNode?ancestry(currentNode)[0]?.id:null;
  const nav=(r,i,n,selected,badge)=>link(r,icon(i,18)+'<span>'+esc(n)+'</span>'+(badge?'<b class="nav-badge">'+badge+'</b>':''),'side-link '+(selected?'selected':''),selected?'aria-current="page"':'');
  return '<aside id="sidebar"><div class="brand">'+link('','<img src="./mark.svg" width="39" height="39" alt=""><span>Strata</span>','wordmark')+'<div class="brand-tag">Pricing intelligence</div></div><nav aria-label="Main navigation"><div class="nav-label">WORKSPACE</div>'+
  nav('','grid','Executive overview',!route)+nav('registry','layers','Model registry',route.startsWith('registry'))+nav('reviews','flag','Review queue',route==='reviews',queue(diagnostics).length)+
  '<div class="nav-sep"></div><div class="nav-label">SECTORS</div>'+config.nodes.filter(n=>!n.parent).map(n=>nav(sectRoute(n),n.icon,n.id==='cmv'?'Commercial Motor':n.name,sector===n.id)).join('')+
  '</nav><div class="side-bottom">'+nav('method','sliders','Data & rules',route==='method')+'<div class="profile"><span class="avatar">SL</span><div><strong>Sam Lee</strong><small>Pricing analyst</small></div></div></div></aside>';
}
function breadcrumbs(){
  let items=[['','Workspace']];
  if(route.startsWith('sector/'))items.push(...ancestry(route.slice(7)).map(n=>[sectRoute(n),n.name]));
  else if(route.startsWith('model/')){
    const m=config.models.find(m=>m.id===route.slice(6));
    if(m)items.push(...ancestry(m.node).map(n=>[sectRoute(n),n.name]),[route,titleCase(m.kind)]);
  }else items.push([route,route.startsWith('registry')?'Model registry':route==='reviews'?'Review queue':route==='method'?'Data & rules':'Executive overview']);
  return items.map(([r,n],i)=>i===items.length-1?'<strong>'+esc(n)+'</strong>':link(r,esc(n))+icon('chevron',12)).join('');
}
function trendPanel(models,model=null){
  const qs=config.quarters.filter(q=>q<=quarter && (!model || active(model,q))).slice(-range);
  const series=(model?[model.kind]:['frequency','severity']).map(k=>({name:model?'Monitoring A/E':titleCase(k),color:colors[k],values:qs.map(q=>portfolioAE(models,rows,q,k))}));
  if(model){const baseline=ratio(total(rows.filter(r=>r.modelId===model.id && model.baseline.includes(r.quarter))));series.push({name:'Training A/E',color:colors.baseline,dash:true,values:qs.map(()=>baseline)});}
  const band=[1-config.rules.watchDeviation,1+config.rules.watchDeviation];
  return '<section class="panel trend"><div class="panel-head">'+innerTitle('A/E performance trend',model?'Current release against its training baseline.':'Actual-to-expected ratios by accident quarter.')+
    select('range','Trend window',[[7,'7 quarters'],[4,'4 quarters']],range)+'</div>'+
    legend([...series,{name:'Management tolerance '+xfmt(band[0])+'–'+xfmt(band[1]),color:'#dcete1',fill:true}])+
    chart('trend-plot',{ratio:true,yLabel:'A/E ratio (×)',xLabel:'Accident quarter',band,labels:qs.map(q=>q.slice(-2)+' ’'+q.slice(2,4)),series})+'</section>';
}
function queuePanel(){
  const list=queue(diagnostics);
  return '<section class="panel queue-panel"><div class="panel-head">'+innerTitle('Review queue','Models requiring attention.')+'<span class="number-tag">'+list.length+'</span></div>'+
  '<div class="queue-rows">'+(list.slice(0,3).map(d=>link(modRoute(d.model),'<div class="queue-line">'+pill(d.state)+'<span class="metric-mono">'+xfmt(d.ae)+'</span></div><strong>'+esc(modelName(d.model))+'</strong><div class="queue-meta">'+esc(ancestry(d.model.node)[0]?.name)+' <span>·</span> '+esc(d.model.release)+'</div>','queue-row')).join('')||empty('All models are within tolerance.'))+'</div>'+link('reviews','Open review queue','panel-foot-link')+'</section>';
}
function coverageTable(nodes,sub='Sector-level health for the selected quarter.',title='Sector overview'){
  return '<section class="panel table-panel"><div class="panel-head">'+innerTitle(title,sub)+'<span class="table-count">'+nodes.length+' '+(title==='Sector overview'?'sectors':'lines')+'</span></div><div class="table-wrap"><table><thead><tr><th>'+(title==='Sector overview'?'Sector':'Line / variant')+'</th><th>Health status</th><th class="num">Models</th><th class="num">Frequency A/E</th><th class="num">Severity A/E</th><th><span class="sr">Open</span></th></tr></thead><tbody>'+
  nodes.map(n=>{const ms=scoped(n.id),ds=diagnostics.filter(d=>ms.includes(d.model)),status=ds.length?worst(ds.map(d=>d.state)):n.state==='Planned'?'planned':'missing';
    return '<tr data-href="'+sectRoute(n)+'"><td>'+link(sectRoute(n),namedIcon(n.icon,n.name,n.id==='liability'?'General Liability':n.id==='cmv'?'Fleet & Non-Fleet':n.id==='property'?'Commercial Property':'',ds.length?'mint':''))+'</td><td>'+pill(status)+'</td><td class="num">'+ds.length+'</td><td class="num metric-mono">'+xfmt(portfolioAE(ms,rows,quarter,'frequency'))+'</td><td class="num metric-mono">'+xfmt(portfolioAE(ms,rows,quarter,'severity'))+'</td><td>'+icon('chevron',14)+'</td></tr>';}).join('')+'</tbody></table></div></section>';
}
function overview(){
  const monitored=diagnostics.length, activeSectors=new Set(diagnostics.map(d=>ancestry(d.model.node)[0]?.id)).size;
  return heading('Executive overview','An executive view of commercial pricing model health.')+
    '<div class="kpis">'+kpi('Monitored models',monitored,'Across '+activeSectors+' active sector'+(activeSectors===1?'':'s'),'layers','primary','registry')+
    kpi('Healthy',count('healthy'),'Within monitoring thresholds','check','healthy','registry/healthy')+
    kpi('Watch',count('watch'),'Early warning signals','clock','watch','registry/watch')+
    kpi('Action needed',count('action'),'Rate & model review','alert','action','registry/action')+'</div>'+
    '<div class="dashboard-grid">'+trendPanel(config.models)+queuePanel()+'</div>'+
    coverageTable(config.nodes.filter(n=>!n.parent))+
    '<div class="page-foot">'+icon('database',14)+'Snapshot as at '+esc(dateText(config.valuationDate))+'<span>•</span> '+esc(config.source)+'</div>';
}
function modelTable(ds){
  if(!ds.length) return empty('No model versions match this selection.');
  return '<div class="table-wrap"><table><thead><tr><th>Model</th><th>Release</th><th>Health status</th><th class="num">Current A/E</th><th class="num">Training A/E</th><th class="num">Score PSI</th><th></th></tr></thead><tbody>'+
    ds.map(d=>'<tr data-href="'+modRoute(d.model)+'"><td>'+link(modRoute(d.model),namedIcon(d.model.kind==='frequency'?'pulse':'trend',modelName(d.model),ancestry(d.model.node).map(n=>n.name).slice(0,-1).join(' / '),'mint'))+'</td><td>'+esc(d.model.release)+'</td><td>'+pill(d.state)+'</td><td class="num metric-mono">'+xfmt(d.ae)+'</td><td class="num metric-mono">'+xfmt(d.baseAE)+'</td><td class="num metric-mono">'+fmt(d.drift,3)+'</td><td>'+icon('chevron',14)+'</td></tr>').join('')+'</tbody></table></div>';
}
function sectorPage(n){
  const children=config.nodes.filter(c=>c.parent===n.id), ms=scoped(n.id), ds=diagnostics.filter(d=>ms.includes(d.model));
  const isPlanned=n.state==='Planned';
  if (!children.length && config.pairedFile) {
    const frequency=ds.find(d=>d.model.kind==='frequency')?.model;
    if (frequency && hasComparableCompanion(frequency)) {
      return heading(n.name,ancestry(n.id).slice(0,-1).map(x=>x.name).join(' / ')+' · Coverage diagnostics')+
        pairedPanel(frequency);
    }
  }
  return heading(n.name,isPlanned?'Planned coverage in the commercial pricing portfolio.':'Pricing model performance across '+n.name+'.')+
    (ds.length?'<div class="kpis">'+kpi('Monitored models',ds.length,'Active in '+qname(quarter),'layers','primary')+
      kpi('Frequency A/E',xfmt(portfolioAE(ms,rows,quarter,'frequency')),'Actual / expected claims','pulse')+
      kpi('Severity A/E',xfmt(portfolioAE(ms,rows,quarter,'severity')),'Actual / expected claim cost','trend')+
      kpi('In review',queue(ds).length,'Models flagged for attention','flag','watch')+'</div>':'')+
    (children.length?coverageTable(children,'Select a line to explore its coverage.','Lines & variants'):'')+
    (ds.length?'<section class="panel table-panel"><div class="panel-head">'+innerTitle('Pricing models','Open a model to inspect calibration, drift and training performance.')+'</div>'+modelTable(ds)+'</section>':
    '<section class="panel planned-panel">'+smallIcon('folder')+'<div>'+pill(isPlanned?'planned':'missing')+'<h2>'+(isPlanned?'Model coverage is planned':'No active model versions')+'</h2><p>'+(isPlanned?'This line is registered in the hierarchy. Its models will enter monitoring when a release and observations are supplied.':'No model version is registered for the selected quarter.')+'</p></div></section>');
}
function registryPage(){
  return heading('Model registry','Active pricing model versions for the reporting quarter.')+'<section class="panel"><div class="panel-head filter-head"><label class="search">'+icon('search',17)+'<input id="find-model" type="search" aria-label="Search models" placeholder="Search models…" value="'+esc(registryQuery)+'"></label>'+
    select('state-filter','Filter model status',[['all','All statuses'],...Object.entries(labels).filter(([k])=>k!=='planned')],registryFilter)+'</div><div id="registry-results"></div></section>';
}
function filterModels(){
  const target=document.querySelector('#registry-results');if(!target)return;
  target.innerHTML=modelTable(diagnostics.filter(d=>(registryFilter==='all'||d.state===registryFilter) && (modelName(d.model)+' '+d.model.release+' '+ancestry(d.model.node).map(n=>n.name).join(' ')).toLowerCase().includes(registryQuery.toLowerCase())));
}
function reviewsPage(){
  const list=queue(diagnostics);
  return heading('Review queue','Prioritised model signals for the pricing team.')+'<section class="panel"><div class="panel-head">'+innerTitle('Open signals',qname(quarter)+' monitoring results')+'<span class="number-tag">'+list.length+'</span></div>'+
    (list.length?list.map(d=>link(modRoute(d.model),'<div>'+pill(d.state)+'<h3>'+esc(modelName(d.model))+'</h3><p>'+esc(d.reasons.join(' '))+'</p></div><div class="review-ratio"><strong>'+xfmt(d.ae)+'</strong><small>Current A/E</small></div>','review-item')).join(''):empty('All models are within tolerance.'))+'</section>';
}
function rate(t,kind,field){return t.weight ? t[field]/t.weight*(kind==='frequency'?100:1):null;}
function originalDiagnostics(m,showHeading=true){
  const d=diagnostics.find(s=>s.model.id===m.id);
  if(!d) return heading(modelName(m),'Model release '+m.release)+empty('This release is outside its monitoring window. Select a quarter from '+qname(m.effective)+' to '+qname(m.through)+'.');
  const isFreq=m.kind==='frequency', unit=isFreq?'claims / 100 policy-years':config.currency+' / claim', n=isFreq?2:0;
  const usesBase=calibrationView==='baseline', b=usesBase?d.baseBuckets:d.buckets;
  const actual=b.map(t=>rate(t,m.kind,'actual')), expected=b.map(t=>rate(t,m.kind,'expected'));
  const series=[{name:'Actual',color:colors.frequency,values:actual},{name:'Predicted',color:colors.severity,dash:true,values:expected}];
  const volume=isFreq?'Earned exposure':'Observed claims', volUnit=isFreq?'policy-years':'claims';
  const trainText=qname(m.baseline[0])+' – '+qname(m.baseline.at(-1));
  const reason=d.state==='action'?'Rate & model review':d.state==='watch'?'Monitor this model':'Monitoring assessment';
  return (showHeading?heading(modelName(m),ancestry(m.node).map(n=>n.name).join(' / ')+' · Release '+m.release):'')+
    '<div class="assessment '+d.state+'">'+pill(d.state)+'<div><strong>'+reason+'</strong><span>'+esc(d.reasons.join(' '))+'</span></div></div>'+
    '<div class="kpis">'+kpi('Current A/E',xfmt(d.ae),qname(quarter)+' · actual / expected','pulse','primary')+
    kpi('Training A/E',xfmt(d.baseAE),trainText,'layers')+kpi(volume,fmt(d.latest.weight,isFreq?1:0),volUnit+' in '+qname(quarter),'list')+
    kpi('Score mix PSI',fmt(d.drift,3),'Against training score mix','sliders')+'</div>'+
    '<div class="diagnostic-grid">'+(monthlyContext?'':trendPanel([m],m))+'<section class="panel"><div class="panel-head">'+innerTitle('Risk-bucket calibration','Observed and predicted outcomes by frozen score bucket.')+'</div>'+
    '<div class="toggle-line"><div class="segmented"><button data-cal="current" aria-pressed="'+!usesBase+'">'+esc(qname(quarter))+'</button><button data-cal="baseline" aria-pressed="'+usesBase+'">Training</button></div></div>'+
    legend(series)+chart('calibration',{series,labels:b.map((_,i)=>'B'+(i+1)),xLabel:'Training score bucket (low → high)',yLabel:unit,money:!isFreq,height:180})+'</section></div>'+
    '<section class="panel table-panel"><div class="panel-head">'+innerTitle('Performance comparison','Exposure-weighted frequency and claim-weighted severity. Training totals cover the full baseline window.')+'</div><div class="table-wrap"><table><thead><tr><th>Metric</th><th class="num">'+esc(qname(quarter))+'</th><th class="num">Training · '+esc(trainText)+'</th></tr></thead><tbody>'+
    [[volume+' ('+volUnit+')',fmt(d.latest.weight,isFreq?1:0),fmt(d.training.weight,isFreq?1:0)],['Actual ('+unit+')',fmt(rate(d.latest,m.kind,'actual'),n),fmt(rate(d.training,m.kind,'actual'),n)],['Predicted ('+unit+')',fmt(rate(d.latest,m.kind,'expected'),n),fmt(rate(d.training,m.kind,'expected'),n)],['Actual / expected',xfmt(d.ae),xfmt(d.baseAE)],['Observed lift (B10 / B1)',bucketLift(d.buckets,m.kind,'actual'),bucketLift(d.baseBuckets,m.kind,'actual')],['Predicted lift (B10 / B1)',bucketLift(d.buckets,m.kind,'expected'),bucketLift(d.baseBuckets,m.kind,'expected')]].map(([label,now,base])=>'<tr><td>'+esc(label)+'</td><td class="num metric-mono">'+now+'</td><td class="num metric-mono">'+base+'</td></tr>').join('')+'</tbody></table></div></section>'+
    '<section class="panel table-panel"><div class="panel-head">'+innerTitle('Bucket detail',qname(quarter)+' results using release-specific training cut points. Score limits in '+m.scoreUnit+'.')+'</div><div class="table-wrap"><table><thead><tr><th>Bucket</th><th class="num">Score upper limit</th><th class="num">'+volume+'</th><th class="num">Actual ('+esc(unit)+')</th><th class="num">Predicted ('+esc(unit)+')</th><th class="num">A/E</th><th class="num">Training A/E</th></tr></thead><tbody>'+
    d.buckets.map((t,i)=>'<tr><td>B'+(i+1)+'</td><td class="num">'+(i===9?'Unbounded':fmt(m.scoreUpperBounds[i],isFreq?4:0))+'</td><td class="num">'+fmt(t.weight,isFreq?1:0)+'</td><td class="num">'+fmt(rate(t,m.kind,'actual'),n)+'</td><td class="num">'+fmt(rate(t,m.kind,'expected'),n)+'</td><td class="num">'+xfmt(ratio(t))+'</td><td class="num">'+xfmt(ratio(d.baseBuckets[i]))+'</td></tr>').join('')+'</tbody></table></div></section>';
}
function hasComparableCompanion(m) {
  return config.models.some(other=>other.node===m.node && other.kind!==m.kind && active(other,quarter) &&
    other.baseline.length===m.baseline.length && other.baseline.every(q=>m.baseline.includes(q)));
}
function pairedPanel(m) {
  if (pairedError) return '<div class="assessment missing"><strong>Paired diagnostics unavailable</strong><p>'+esc(pairedError)+'</p></div>';
  return '<section class="model-detail" id="paired-detail" data-model="'+esc(m.id)+'" aria-label="Paired model calibration"></section>';
}
function diagnosticPage(m){
  if(monthlyContext){
    const {book,shelf,month}=monthlyContext;
    const back='#/'+shelf+'/'+encodeURIComponent(book.id)+'?month='+month;
    return '<p><a class="text-link" href="'+esc(back)+'">← '+esc(book.rateReviewVersion)+' / '+esc(month)+'</a></p>'+heading(modelName(m),month+' cumulative snapshot',false)+originalDiagnostics(m,false);
  }
  if (!active(m,quarter) || !config.pairedFile || !hasComparableCompanion(m)) return originalDiagnostics(m);
  const path=ancestry(m.node);
  const intro=heading(path.at(-2)?.name ?? nameOf(m.node),'Model detail · '+modelName(m)+' · Release '+m.release);
  const context='<details class="model-context" data-model="'+esc(m.id)+'"><summary>Full model diagnostics · '+esc(modelName(m))+
    '</summary><div><p>Full coverage for this model release, including score drift and lift.</p>'+originalDiagnostics(m,false)+'</div></details>';
  return intro+pairedPanel(m)+context;
}
function bucketLift(b,kind,field){const low=rate(b[0],kind,field), high=rate(b.at(-1),kind,field);return xfmt(low>0 && high!==null?high/low:null);}
function methodPage(){
 const r=config.rules, percent=x=>fmt(x*100)+'%';
 const folderInstructions='<ol><li>In the program folder, use <code>config/monitor.json</code> to locate the model registry, scored SAS dataset and reconciliation controls.</li><li>Place the registered model versions, their scored observations and matching control extract at those paths.</li><li>Double-click <code>Start_Monitor.cmd</code>. The launcher validates the inputs and opens the dashboard. If reconciliation fails, the error page links to the last successful snapshot.</li></ol>';
 return heading('Data & rules','Snapshot provenance, review thresholds and refresh instructions.',false)+
 '<div class="method-grid"><section class="panel prose"><h2>Current snapshot</h2><dl>'+[['Source',config.source],['Snapshot',config.snapshotId],['Valuation date',dateText(config.valuationDate)],['Currency',config.currency],['Model cycle','Two years']].map(([k,v])=>'<dt>'+esc(k)+'</dt><dd>'+esc(v)+'</dd>').join('')+'</dl><p>'+esc(config.basis)+'</p></section>'+
 '<section class="panel prose"><h2>Review rules</h2><p>Use the highest signal triggered in the selected quarter. Thresholds apply in either direction.</p><ul><li><strong>Watch</strong> at A/E deviation ≥ '+percent(r.watchDeviation)+' or PSI ≥ '+fmt(r.watchPSI,2)+'.</li><li><strong>Action needed</strong> at deviation ≥ '+percent(r.actionDeviation)+' or PSI ≥ '+fmt(r.actionPSI,2)+'.</li><li><strong>Low volume</strong> below '+r.minExpectedClaims+' expected claims for frequency or '+r.minSeverityClaims+' observed claims for severity.</li></ul><p>These illustrative tolerances require actuarial sign-off before operational use. The shaded band is a management tolerance around 1.00×.</p></section></div>'+
 '<section class="panel prose"><h2>Metric definitions</h2><p><strong>Frequency A/E</strong> divides total actual claims by total expected claims. Expected claims equal each policy’s predicted frequency multiplied by earned policy-years.</p><p><strong>Severity A/E</strong> divides total actual ultimate loss by expected loss for the same claims. Predicted severity is weighted by observed claim count. Portfolio ratios use additive totals for each model type.</p><p><strong>Pure premium A/E</strong> divides total actual loss by expected loss on earned exposure.</p><p><strong>Calibration and lift</strong> use ten frozen training-score buckets. The chart reports actual and predicted rates within each bucket. Lift divides the highest bucket’s rate by the lowest bucket’s rate.</p><p><strong>Score drift</strong> uses the population stability index, Σ (p − b) ln(p / b). The shares p and b use exposure for frequency and claims for severity, with '+r.psiSmoothing+' added to each bucket weight before normalisation.</p><p><strong>Coverage</strong> uses the most severe active model signal for each sector. Planned sectors have zero active models. Missing observations or a zero expected total produce a No data status.</p></section>'+
 '<section class="panel prose"><h2>Refreshing the application</h2>'+(refreshStatus ? folderInstructions : '<ol><li>Register the sector, line, version, effective quarters, training window and fixed score cut points in <code>data/registry.json</code>.</li><li>For paired models, run the SAS dataset importer on the complete aggregated SAS7BDAT snapshot. It writes both model-bucket and paired observations. See SAS_DETAIL.md in the source package for the dataset layout.</li><li>Give both files the same snapshot ID, validate the release, and publish them together. The README includes the schema and commands.</li></ol>')+'<div class="downloads">'+(refreshStatus ? '' : '<a class="button" href="./strata-monitor.zip" download>'+icon('download',16)+'Download source code</a>')+'<a class="text-link" href="./data/registry.json" download>Model registry JSON</a><a class="text-link" href="./data/'+esc(config.factFile)+'" download>Observations JSON</a></div></section>';
}
function render(){
  const openContext=app.querySelector('.model-context[open]')?.dataset.model;
  closeDetail?.(); closeDetail=null;
  chartJobs=[];
  diagnostics=config.models.filter(m=>active(m,quarter)).map(m=>diagnose(m,rows,quarter,config.rules));
  let content;
  if(route==='')content=overview();
  else if(route==='registry'||route.startsWith('registry/'))content=registryPage();
  else if(route==='reviews')content=reviewsPage();
  else if(route==='method')content=methodPage();
  else if(route.startsWith('sector/') && config.nodes.some(n=>n.id===route.slice(7)))content=sectorPage(config.nodes.find(n=>n.id===route.slice(7)));
  else if(route.startsWith('model/') && config.models.some(m=>m.id===route.slice(6)))content=diagnosticPage(config.models.find(m=>m.id===route.slice(6)));
  else content=heading('Page unavailable','This model or sector could not be found.',false)+link('','Return to portfolio','button');
  app.innerHTML=side()+'<button class="shade" id="drawer-close" aria-label="Close navigation"></button><div class="workspace"><header class="topbar"><button id="mobile-menu" class="hamburger" aria-label="Open navigation" aria-controls="sidebar" aria-expanded="false">'+icon('menu')+'</button><div class="crumbs">'+breadcrumbs()+'</div><span class="sample-label">'+icon('flask',14)+esc(config.source)+'</span></header><main id="main" tabindex="-1">'+refreshNotice(config,refreshStatus)+content+'</main></div>';
  document.body.classList.remove('drawer-open');filterModels();draw();
  const detail=app.querySelector('#paired-detail');
  if(detail){
    const m=config.models.find(x=>x.id===detail.dataset.model);
    if(detailState?.model!==m.id) detailState=defaults(m);
    closeDetail=mountDiagnostics(detail,config,pairedRows,m,quarter,detailState,diagnostics);
  }
  const context=app.querySelector('.model-context');
  if(context){
    context.addEventListener('toggle',()=>{if(context.open) draw();});
    if(context.dataset.model===openContext) context.open=true;
  }
  document.title=(document.querySelector('h1')?.textContent??(monthlyContext?'Model diagnostics':'Portfolio'))+' · Strata';
}
function draw(){for(const [id,opts] of chartJobs){const host=document.getElementById(id);if(host)renderChart(host,opts);}}
function readRoute(){
 closeBook?.();closeBook=null;
 closeDetail?.();closeDetail=null;chartJobs=[];

 let hash;try{hash=decodeURIComponent(location.hash.replace(/^#\/?/,''));}catch{hash='invalid';}
 const [path,search]=hash.split('?');route=path;
 const query=new URLSearchParams(search);monthlyContext=null;
 const shelf=path==='history'||path.startsWith('history/')?'history':'current';
 if((path==='' && !(globalThis.monitorPublished && !globalThis.monitorPortfolio))||path==='history'||path==='current'||path.startsWith('current/')||path.startsWith('history/')){
   const id=path.split('/')[1], notice=refreshNotice(homeSnapshot.config,refreshStatus);
   const source=String(homeSnapshot.config.source||'').replace(/\bSCL\b/g,'STL');
   closeBook=showBook(app,catalog,shelf,id,query.get('month'),source,notice);
   window.scrollTo(0,0);return;
 }
 let display=homeSnapshot;
 if(query.has('book')){
   const book=catalog[query.get('shelf')==='history'?'history':'current'].find(p=>p.id===query.get('book'));
   const point=book && periodOf(book,query.get('month')).used;
   display=point?.snapshot;
   if(book && point?.month)monthlyContext={book,shelf:query.get('shelf')==='history'?'history':'current',month:point.month};
   if(!display){app.innerHTML='<main><h1>Release unavailable</h1><a href="#/">Current portfolio</a></main>';return;}
 }
 config=display.config;rows=display.rows;pairedRows=display.cells;pairedError=display.error;
 const requested=query.get('quarter');quarter=config.quarters.includes(requested)?requested:config.quarters.at(-1);
 registryFilter=route.startsWith('registry/')?(labels[route.slice(9)]?route.slice(9):'all'):'all';registryQuery='';calibrationView='current';render();window.scrollTo(0,0);
}
app.addEventListener('change',e=>{
 if(e.target.id==='period'){quarter=e.target.value;const p=new URLSearchParams(location.hash.split('?')[1]);p.set('quarter',quarter);history.replaceState(null,'','#/'+encodeURI(route)+'?'+p);render();}
 if(e.target.id==='range'){range=Number(e.target.value);render();}
 if(e.target.id==='state-filter'){registryFilter=e.target.value;filterModels();}
});
app.addEventListener('input',e=>{if(e.target.id==='find-model'){registryQuery=e.target.value;filterModels();}});
app.addEventListener('click',e=>{
 const t=e.target;
 if(t.closest('.book'))return;
 if(t.closest('#mobile-menu')){document.body.classList.add('drawer-open');t.closest('button').setAttribute('aria-expanded','true');}
 if(t.closest('#drawer-close'))closeDrawer();
 const cal=t.closest('[data-cal]');if(cal){calibrationView=cal.dataset.cal;render();document.querySelector('[data-cal="'+calibrationView+'"]').focus();}
 const row=t.closest('[data-href]');if(row&&!t.closest('a'))location.hash='/'+row.dataset.href+'?quarter='+quarter;
 const anchor=t.closest('a[href^="#/"]');
 if(anchor && !(e.metaKey||e.ctrlKey||e.shiftKey||e.altKey)){e.preventDefault();const to=anchor.getAttribute('href').split('?')[0];if(to.startsWith('#/current/')||to.startsWith('#/history/')){location.hash=anchor.getAttribute('href');return;}const context=new URLSearchParams(location.hash.split('?')[1]);context.set('quarter',quarter);const target=to==='#/'?to:to+'?'+context;if(location.hash===target)closeDrawer();else location.hash=target;}
});
function closeDrawer(){document.body.classList.remove('drawer-open');document.getElementById('mobile-menu')?.setAttribute('aria-expanded','false');}
document.addEventListener('keydown',e=>{if(e.key==='Escape')closeDrawer();});
let resized;window.addEventListener('resize',()=>{cancelAnimationFrame(resized);resized=requestAnimationFrame(draw);});
async function getJSON(url){const res=await fetch(url,{cache:'no-store'});if(!res.ok)throw new Error('Could not load '+url);return res.json();}
try{
  config=await getJSON('./data/registry.json');
  config={...config,nodes:config.nodes.map(n=>({...n,name:displayName(n)})),source:config.source?.replace(/\bSCL\b/g,'STL')};
  const published=globalThis.monitorPublished;
  if(published) refreshStatus={...published,status:new URLSearchParams(location.search).get('retained')==='1'?'failed':'success'};
  const facts=await getJSON('./data/'+config.factFile);rows=validate(config,facts);quarter=config.quarters.at(-1);
  if(config.pairedFile) {
    try {pairedRows=readCells(config,await getJSON('./data/'+config.pairedFile),rows);}
    catch(error){pairedError=error.message;}
  }
  homeSnapshot={config,rows,cells:pairedRows,error:pairedError};
  const raw=globalThis.monitorPortfolio ?? (config.portfolioFile ? await getJSON('./data/'+config.portfolioFile) : null);
  catalog=raw?loadCatalog(raw):legacyCatalog(homeSnapshot);
  readRoute();window.addEventListener('hashchange',readRoute);
}catch(error){app.innerHTML='<div class="loading"><h1>Snapshot unavailable</h1><p>'+esc(error.message)+'</p><button class="button" onclick="location.reload()">Retry</button></div>';}
