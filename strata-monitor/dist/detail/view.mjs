import {esc, fmt, qname} from '../ui.mjs';
import {renderChart} from '../chart.mjs';
import {diagnosticScope, measures, selectTotals, values} from './analytics.mjs';
import {charts, comparisonTable, filters, kpis, modelVersions, riskOptions, trigger, signalReasons} from './components.mjs';

function segmentRows(scope, state, low, high) {
  let groups;
  if (state.group === 'coverage') {
    groups = scope.pairs.filter(p=>state.coverage==='*' || state.coverage===p.node.id).map(p =>
      ({id:p.node.id,key:'coverage',name:p.node.name,coverage:p.node.id,low,high}));
  } else {
    const ranges = state.group==='band' ? [[1,3],[4,7],[8,10]] : Array.from({length:10},(_,i)=>[i+1,i+1]);
    groups = ranges.map(([a,b])=>[Math.max(low,a),Math.min(high,b)]).filter(([a,b])=>a<=b).map(([a,b]) =>
      ({id:a+'-'+b,key:'band',name:a===b?'Decile '+a:'D'+a+'–D'+b,coverage:state.coverage,low:a,high:b}));
  }
  return groups.map(row => ({...row,
    latest:selectTotals(scope,row.coverage,[scope.quarter],state.basis,row.low,row.high),
    training:selectTotals(scope,row.coverage,scope.baseline,state.basis,row.low,row.high)}));
}
export function defaults(model) {
  return {model:model.id,coverage:model.node,basis:model.kind,band:'1-10',group:'band',sort:'deviation',metric:model.kind};
}
export function mountDiagnostics(host, config, rows, model, quarter, state, diagnostics=[]) {
  const scope = diagnosticScope(config,rows,model,quarter);
  if (state.coverage !== '*' && !scope.pairs.some(p=>p.node.id===state.coverage)) state.coverage=model.node;
  let specs, frame;
  function draw() {
    host.querySelectorAll('[data-md-chart]').forEach((el,i)=>renderChart(el,specs[i]));
  }
  function render() {
    const [low,high]=state.band.split('-').map(Number);
    const get=periods=>selectTotals(scope,state.coverage,periods,state.basis,low,high);
    const latest=get([quarter]), train=get(scope.baseline), rule=config.rules;
    const line=scope.pairs.find(p=>p.node.id===state.coverage)?.node.name ?? (state.coverage==='*'?'All comparable coverages':model.node);
    const bandName=riskOptions.find(x=>x[0]===state.band)?.[1]??state.band;
    const periods=scope.quarters.filter(q=>q>=model.effective);
    const trend=periods.map(q=>{const t=get([q]);return t?values(t,state.metric):null;});
    const plot=charts(state.metric,config.currency,periods,trend,train,rule);
    specs=plot.specs;
    const c=segmentRows(scope,state,low,high);
    const bench=scope.baseline.slice().sort();
    host.innerHTML=`<div class="md-head"><div><h2>Latest vs. training</h2>
      <p>${esc(qname(quarter))} against training · ${esc(qname(bench[0]))} – ${esc(qname(bench.at(-1)))}</p></div></div>
      ${filters(scope,state)}
      ${modelVersions(config,scope,state.coverage)}
      ${kpis(latest,train,bench.length,state.metric,rule)}
      ${trigger(latest,rule,quarter,line+' · '+bandName,state.metric)}
      ${signalReasons(latest,rule,diagnostics.filter(d=>scope.pairs.some(p=>(state.coverage==='*'||state.coverage===p.node.id) && (p.freq===d.model.id||p.sev===d.model.id))))}
      <div class="md-section-head md-trend-head"><div><h2>${esc(measures[state.metric].label)} performance</h2>
      <p>${esc(line)} · ${esc(bandName)} · ${esc(state.basis)} score ranking</p></div></div>
      ${plot.html}${comparisonTable(c,state.metric,config.currency,rule,state.group,state.sort)}
      <details class="md-definitions"><summary>Calculation basis and review rules</summary>
      <p>Training A/E pools the selected segment across its training quarters. Training exposure is the average per quarter. A change of 1 pp means one percentage point of A/E.</p>
      <p>Frequency compares observed with expected claim counts. Severity compares actual loss with predicted severity weighted by observed claims. Pure premium compares actual loss with predicted loss, calculated for each risk as earned exposure × predicted frequency × predicted severity.</p>
      <p>Deciles use each release’s frozen training cut points. D1 has the lowest scores. All measures follow the same risks in the chosen ranking. Coverage comparisons include sibling model pairs sharing this training window.</p>
      <p>The shaded band shows the configured ±${fmt(rule.watchDeviation*100)}% management tolerance. A deviation reaching ±${fmt(rule.actionDeviation*100)}% triggers action. Frequency requires ${fmt(rule.minExpectedClaims)} expected claims, severity requires ${fmt(rule.minSeverityClaims)} observed claims, and pure premium requires both. The banner reports the strongest calibration signal for this slice. Model-level score drift is assessed separately.</p></details>`;
    host.querySelectorAll('.md-chart').forEach(el=>el.classList.add('chart'));
    draw();
  }
  function update(key,value,focus) {
    state[key]=value;
    render();
    host.querySelector(focus)?.focus({preventScroll:true});
  }
  host.onchange=e=>{
    if(e.target.matches('select[data-md]')) update(e.target.dataset.md,e.target.value,'[data-md="'+e.target.dataset.md+'"]');
  };
  host.onclick=e=>{
    const metric=e.target.closest('[data-md-metric]'), slice=e.target.closest('[data-md-slice]');
    if(metric) update('metric',metric.dataset.mdMetric,'[data-md-metric="'+metric.dataset.mdMetric+'"]');
    if(slice) {
      update(slice.dataset.mdKey,slice.dataset.mdSlice,'[data-md="'+slice.dataset.mdKey+'"]');
      host.querySelector('.md-filters').scrollIntoView({block:'nearest'});
    }
    if(e.target.closest('[data-md-action="reset"]')){
      Object.assign(state,defaults(model));render();
      host.querySelector('[data-md-action="reset"]').focus({preventScroll:true});
    }
  };
  render();
  let width=host.clientWidth;
  const observer=new ResizeObserver(()=>{
    if(host.clientWidth===width)return;
    width=host.clientWidth;cancelAnimationFrame(frame);frame=requestAnimationFrame(draw);
  });
  observer.observe(host);
  return ()=>{observer.disconnect(); cancelAnimationFrame(frame);};
}
