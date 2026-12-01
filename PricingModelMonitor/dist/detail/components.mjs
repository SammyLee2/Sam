import {esc, fmt, xfmt, qname, icon} from '../ui.mjs';
import {legend} from '../chart.mjs';
import {labels} from '../metrics.mjs';
import {measures, assessment, values, strongest} from './analytics.mjs';

export const colors = {actual:'#147269', predicted:'#5556a4', baseline:'#707d83', band:'#d8eadf'};
export const riskOptions = [
  ['1-10','All deciles'],['1-3','Low · D1–D3'],['4-7','Middle · D4–D7'],['8-10','High · D8–D10'],
  ...Array.from({length:10},(_,i) => [`${i+1}-${i+1}`, 'Decile '+(i+1)])
];
export const options = (items, value) => items.map(([id,label]) =>
  `<option value="${esc(id)}" ${String(id)===String(value)?'selected':''}>${esc(label)}</option>`).join('');
const formatExposure = value => fmt(value, Number.isInteger(value) ? 0 : 3);
const ratioText = v => v == null ? '—' : fmt(v,3)+'×';
const badge = state => `<span class="md-badge md-${state}">${esc(labels[state])}</span>`;
export function delta(now,base) {
  if (now == null || base == null) return '—';
  const pts = (now-base)*100;
  return (pts>0?'+':'') + fmt(pts,1) + ' pp';
}
export function filters(scope, state) {
  const coverages = [['*','All comparable coverages'], ...scope.pairs.map(p=>[p.node.id,p.node.name])];
  const field = (label,key,items) => `<label class="md-field"><span>${label}</span><select data-md="${key}">${options(items,state[key])}</select></label>`;
  return `<div class="md-filters">${field('Coverage','coverage',coverages)}
    ${field('Risk ranking','basis',[['frequency','Frequency score'],['severity','Severity score']])}
    ${field('Risk band / decile','band',riskOptions)}
    <button type="button" class="md-reset" data-md-action="reset">Reset filters</button></div>`;
}

export function modelVersions(config, scope, coverage) {
  const selected=scope.pairs.filter(p=>coverage==='*' || p.node.id===coverage);
  const links=selected.map(pair=>{
    const links=[pair.freq,pair.sev].map(id=>{
      const m=config.models.find(model=>model.id===id);
      const label=m.kind==='frequency'?'Frequency':'Severity';
      const url='#/model/'+encodeURIComponent(id)+'?quarter='+encodeURIComponent(scope.quarter);
      return `<a href="${esc(url)}" title="${esc(id)}">${label} ${esc(m.release)}</a>`;
    });
    return `<span><b>${esc(pair.node.name)}</b> ${links.join(' · ')}</span>`;
  });
  return `<div class="md-versions" aria-label="Active model versions"><span>Model versions</span>${links.join('')}</div>`;
}

export function kpis(latest,train,quarters,metric,rules) {
  const expo = latest?.exposure, avg = train ? train.exposure / quarters : null;
  const cards = [`<div class="md-kpi"><span class="md-label">${icon('layers',16)} Earned exposure</span>
    <strong>${fmt(expo)}</strong><span>policy-years</span>
    <div class="md-benchmark">Training avg / quarter <b>${formatExposure(avg)}</b></div></div>`];
  for (const [key,m] of Object.entries(measures)) {
    const ae = latest ? values(latest,key).ratio : null, base = train ? values(train,key).ratio : null;
    const state = latest ? assessment(latest,key,rules) : 'missing';
    cards.push(`<button class="md-kpi md-selectable ${key===metric?'md-selected':''}" data-md-metric="${key}" aria-pressed="${key===metric}">
      <span class="md-label">${esc(m.short)}</span><strong>${ratioText(ae)}</strong><span>${badge(state)}</span>
      <span class="md-benchmark">Training <b>${ratioText(base)}</b><span>${delta(ae,base)}</span></span></button>`);
  }
  return `<div class="md-kpis">${cards.join('')}</div>`;
}
export function trigger(t, rules, period, slice, metric) {
  const hit = strongest(t,rules,metric), name = measures[hit.metric].label;
  let message, title;
  if (hit.state==='missing') {
    title='Insufficient data to assess calibration';
    message=`The selected slice is missing a model period or a usable expected denominator for ${name.toLowerCase()}.`;
  } else if (hit.state==='immature') {
    title='Development review pending';
    message=t.holds[hit.metric].join(' / ');
  } else if (hit.state==='insufficient') {
    title='Low volume limits the review signal';
    message=`This slice has ${fmt(t.count,1)} expected and ${fmt(t.claims)} observed claims. Frequency needs ${fmt(rules.minExpectedClaims)} expected claims, severity needs ${fmt(rules.minSeverityClaims)} observed claims, and pure premium needs both.`;
  } else if (hit.state==='healthy') {
    title='Calibration is within tolerance';
    message=`All three A/E ratios are within ${fmt(rules.watchDeviation*100,1)}% of expected with sufficient claim volume.`;
  } else {
    const ae=values(t,hit.metric).ratio, level=hit.state==='action'?'action':'watch';
    const threshold=rules[hit.state==='action'?'actionDeviation':'watchDeviation'];
    title=`${name} is ${fmt(Math.abs(ae-1)*100,1)}% ${ae>=1?'above':'below'} expected`;
    message=`A/E of ${ratioText(ae)} meets the ±${fmt(threshold*100,1)}% ${level} threshold. The slice contains ${fmt(t.claims)} observed and ${fmt(t.count,1)} expected claims.`;
  }
  return `<aside aria-label="Review trigger" class="md-trigger md-${hit.state}">${icon(hit.state==='healthy'?'check':'flag',22)}
    <div><div class="md-trigger-label">Review trigger <span>· ${esc(slice)} · ${esc(qname(period))}</span></div>
    <strong>${esc(title)}</strong><p>${esc(message)}</p></div></aside>`;
}
export function charts(metric, currency, periods, trend, train, rules) {
  const m=measures[metric], unit=metric==='frequency'?m.unit:currency+' '+m.unit;
  const benchmark=train?values(train,metric).ratio:null;
  const series = [
    {name:'Actual',color:colors.actual,values:trend.map(v=>v?.actual??null)},
    {name:'Predicted',color:colors.predicted,dash:true,values:trend.map(v=>v?.predicted??null)}
  ];
  const t=rules.watchDeviation;
  const band=[1-t,1+t];
  const ratios=[{name:'Monitoring A/E',color:colors.actual,values:trend.map(v=>v?.ratio??null)},
    {name:'Training A/E',color:colors.baseline,dash:true,values:periods.map(()=>benchmark)}];
  const args = {labels:periods.map(q=>q.slice(-2)+' ’'+q.slice(2,4)),xLabel:'Accident quarter',height:210};
  const title=(name,items,desc,id)=>`<section class="md-chart-panel"><div class="md-chart-heading"><h3>${esc(name)}</h3><p>${esc(desc)}</p></div>
    ${legend(items)}<div class="md-chart" data-md-chart="${id}"></div></section>`;
  return {html:`<div class="md-charts">${title('Predicted vs. actual',series,m.label+' · '+unit,0)}
    ${title('A/E against tolerance',[...ratios,{name:'Management tolerance '+xfmt(band[0])+'–'+xfmt(band[1]),fill:true,color:colors.band}],m.label+' · target 1.00×',1)}</div>`,
    specs:[{...args,yLabel:unit,money:metric!=='frequency',series},{...args,yLabel:'Actual / expected (×)',ratio:true,series:ratios,band}]};
}
export function comparisonTable(entries, metric, currency, rules, group, sort) {
  const m = measures[metric], unit = metric==='frequency'?m.unit:currency+' '+m.unit;
  const rows = entries.map(row => {
    const x = row.latest ? values(row.latest,metric) : {}, b=row.training?values(row.training,metric).ratio:null;
    const state=row.latest?assessment(row.latest,metric,rules):'missing';
    const t=row.latest;
    const gap=t?(metric==='frequency'?t.claims-t.count:t.loss-(metric==='severity'?t.conditional:t.expected)):null;
    return {...row,x,b,state,gap};
  });
  const magnitude = r => sort==='impact' ? (r.gap===null?-1:Math.abs(r.gap)) :
    (r.x.ratio==null?-1:Math.abs(r.x.ratio-1));
  rows.sort((a,b)=>magnitude(b)-magnitude(a));
  const digits=metric==='frequency'?2:0;
  return `<section class="md-segments"><div class="md-section-head"><div><h3>Segment comparison</h3>
    <p>${esc(m.label)} · ${esc(unit)}. Gap is total actual minus predicted.</p></div><div class="md-table-controls"><label class="md-inline">Rank by
    <select data-md="sort">${options([['deviation','A/E deviation'],['impact','Absolute gap']],sort)}</select></label><label class="md-inline">Group by
    <select data-md="group">${options([['band','Risk band'],['decile','Risk decile'],['coverage','Coverage']],group)}</select></label></div></div>
    <div class="md-scroll"><table><thead><tr><th scope="col">Segment</th><th scope="col">Exposure (PY)</th><th scope="col">Claims</th>
    <th scope="col">Actual</th><th scope="col">Predicted</th><th scope="col">Latest A/E</th><th scope="col">Training A/E</th><th scope="col">Gap (${metric==='frequency'?'claims':esc(currency)})</th><th scope="col">Status</th></tr></thead>
    <tbody>${rows.map(r=>`<tr><th scope="row"><button data-md-slice="${esc(r.id)}" data-md-key="${r.key}">${esc(r.name)}</button></th>
      <td>${formatExposure(r.latest?.exposure)}</td><td>${fmt(r.latest?.claims)}</td><td>${fmt(r.x.actual,digits)}</td><td>${fmt(r.x.predicted,digits)}</td>
      <td><b>${ratioText(r.x.ratio)}</b></td><td>${ratioText(r.b)}</td><td>${r.gap>0?'+':''}${fmt(r.gap,metric==='frequency'?1:0)}</td><td>${badge(r.state)}</td></tr>`).join('')}</tbody></table></div></section>`;
}

export function signalReasons(t, rule, modelDiagnostics) {
  const items=[];
  if(t){
    for(const [metric,m] of Object.entries(measures)){
      const state=assessment(t,metric,rule);
      if(state==='healthy') continue;
      const ae=values(t,metric).ratio;
      const why=state==='immature'?t.holds[metric].join(' / '):
        state==='missing'?'Expected denominator is zero.':
        state==='insufficient'?fmt(t.count,1)+' expected and '+fmt(t.claims)+' observed claims.':
        fmt(100*Math.abs(ae-1),1)+'% '+(ae>=1?'above':'below')+' expected.';
      items.push(m.label+' A/E · selected slice · '+labels[state]+' · '+why);
    }
  }
  for(const d of modelDiagnostics){
    const code=d.psiState, model=d.model;
    const weight=model.kind==='frequency'?'earned exposure':'observed claims';
    const value=d.drift==null?'unavailable':fmt(d.drift,3);
    const qualifier=code==='insufficient'?' · below volume floor':'';
    items.push(model.id+' · whole-model PSI ('+weight+') · '+value+' · '+labels[code]+qualifier);
  }
  return '<div class="md-definitions" aria-label="A/E and PSI signal reasons"><strong>Signal reasons</strong><ul>'+
    items.map(text=>'<li>'+esc(text)+'</li>').join('')+'</ul></div>';
}
