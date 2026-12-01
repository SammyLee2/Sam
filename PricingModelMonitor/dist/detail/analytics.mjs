import {signalLevel} from '../metrics.mjs';
export const measures = {
  frequency: {label: 'Frequency', short: 'Frequency A/E', unit: 'Claims / 100 policy-years', evidence: 'expected claims'},
  severity: {label: 'Severity', short: 'Severity A/E', unit: 'per claim', evidence: 'observed claims'},
  pure: {label: 'Pure premium', short: 'Pure premium A/E', unit: 'per policy-year', evidence: 'claims'}
};
const columns = ['freq_model','sev_model','quarter','freq_decile','sev_decile','exposure','claims',
  'expected_claims','actual_loss','conditional_expected_loss','expected_loss'];

export function readCells(registry, data, marginalRows) {
  if (registry.snapshotId !== data.snapshotId || data.schemaVersion !== 1 ||
      JSON.stringify(columns) !== JSON.stringify(data.columns)) throw Error('The paired snapshot does not match the registry.');
  const models = new Map(registry.models.map(m => [m.id, m]));
  const totals = new Map(), seen = new Set(), mates = new Map();
  const rows = data.rows.map(raw => {
    const [freq, sev, quarter, fd, sd, exposure, claims, count, loss, conditional, expected] = raw;
    const f = models.get(freq), s = models.get(sev);
    if (raw.length !== columns.length || f?.kind !== 'frequency' || s?.kind !== 'severity' || f.node !== s.node ||
        ![fd,sd].every(d => Number.isInteger(d) && d >= 1 && d <= 10) ||
        !raw.slice(5).every(n => Number.isFinite(n) && n >= 0) || !Number.isInteger(claims) ||
        (!exposure && raw.slice(6).some(Boolean)) || (!claims && (loss || conditional)) || (!count && expected)) {
      throw Error('Invalid paired model observation.');
    }
    const key = JSON.stringify(raw.slice(0,5));
    if (seen.has(key)) throw Error('Duplicate paired model observation.');
    seen.add(key);
    for (const [model, mate, d, values] of [[freq,sev,fd,[exposure,claims,count]], [sev,freq,sd,[claims,loss,conditional]]]) {
      const mq = JSON.stringify([model,quarter]);
      if (mates.has(mq) && mates.get(mq) !== mate) throw Error('Ambiguous model pairing.');
      mates.set(mq,mate);
      const k = JSON.stringify([model,quarter,d]), nums = totals.get(k) ?? [0,0,0];
      totals.set(k,nums.map((v,i) => v + values[i]));
    }
    return {freq,sev,node:f.node,quarter,fd,sd,exposure,claims,count,loss,conditional,expected};
  });
  for (const r of marginalRows) {
    const k = JSON.stringify([r.modelId,r.quarter,r.bucket]);
    const values = totals.get(k) ?? [0,0,0];
    if (![r.weight,r.actual,r.expected].every((n,i) => Math.abs(n-values[i]) <= 1e-7 * Math.max(1,n))) {
      throw Error('Paired totals do not reconcile with the model observations.');
    }
    totals.delete(k);
  }
  if (totals.size) throw Error('Paired observations have no matching model record.');
  return rows;
}

export function summarize(rows) {
  const result = {exposure:0,claims:0,count:0,loss:0,conditional:0,expected:0};
  for (const r of rows) for (const key of Object.keys(result)) result[key] += r[key];
  return result;
}
const divide = (a,b) => b > 0 ? a / b : null;
export function values(t,metric) {
  const [actual,expected,weight,scale] = metric === 'frequency' ? [t.claims,t.count,t.exposure,100] :
    metric === 'severity' ? [t.loss,t.conditional,t.claims,1] : [t.loss,t.expected,t.exposure,1];
  return {actual:divide(scale*actual,weight),predicted:divide(scale*expected,weight),ratio:divide(actual,expected)};
}
export function assessment(t,metric,rules) {
  const ae = values(t,metric).ratio;
  if (ae === null) return 'missing';
  if (t.holds?.[metric]?.length) return 'immature';
  if ((metric !== 'severity' && t.count < rules.minExpectedClaims) ||
      (metric !== 'frequency' && t.claims < rules.minSeverityClaims)) return 'insufficient';
  return signalLevel(Math.abs(ae-1),rules.watchDeviation,rules.actionDeviation);
}

// Every query holds the selected vintage fixed. Sibling comparisons use matching
// training quarters so that a pooled benchmark covers the same period for each line.
export function diagnosticScope(config, rows, model, quarter) {
  const node = config.nodes.find(n => n.id === model.node);
  const children = config.nodes.filter(n => n.parent === node.parent);
  const window = m => m.effective <= quarter && quarter <= m.through;
  const sameBaseline = m => JSON.stringify([...m.baseline].sort()) === JSON.stringify([...model.baseline].sort());
  const pairs = children.flatMap(n => {
    const group = config.models.filter(m => m.node === n.id && window(m) && sameBaseline(m));
    const f = group.find(m => m.kind === 'frequency'), s = group.find(m => m.kind === 'severity');
    return f && s ? [{node:n, freq:f.id, sev:s.id}] : [];
  });
  const ids = new Map(pairs.map(p => [p.freq,p.sev]));
  const cells = rows.filter(r => ids.get(r.freq) === r.sev);
  return {models:config.models,pairs,cells,baseline:model.baseline,quarters:config.quarters.filter(q => q <= quarter),quarter};
}

export function selectTotals(scope, coverage, periods, basis, low=1, high=10) {
  const pairs = scope.pairs.filter(p => coverage === '*' || coverage === p.node.id);
  if (!pairs.length || !periods.length) return null;
  const subset = scope.cells.filter(r => (coverage === '*' || coverage === r.node) && periods.includes(r.quarter));
  const present = new Set(subset.map(r => JSON.stringify([r.node,r.quarter])));
  if (pairs.some(p => periods.some(q => !present.has(JSON.stringify([p.node.id,q]))))) return null;
  const key = basis === 'severity' ? 'sd' : 'fd';
  const totals=summarize(subset.filter(r => low <= r[key] && r[key] <= high));
  const modelIds=new Set(pairs.flatMap(p=>[p.freq,p.sev]));
  for(const m of scope.models.filter(m=>modelIds.has(m.id) && m.developmentHolds)){
    for(const q of periods){
      const why=m.developmentHolds[q];
      if(!why)continue;
      totals.holds ??= {frequency:[],severity:[],pure:[]};
      const msg=m.id+' · '+q+' · '+why;
      totals.holds[m.kind].push(msg);
      totals.holds.pure.push(msg);
    }
  }
  return totals;
}

export function strongest(t, rules, focus) {
  if (!t) return {metric:focus, state:'missing'};
  const priority = {action:5,watch:4,immature:3,missing:2,insufficient:1,healthy:0};
  const options = Object.keys(measures).map(metric => ({metric,state:assessment(t,metric,rules),
    gap:Math.abs((values(t,metric).ratio ?? 1)-1)}));
  return options.sort((a,b) => priority[b.state]-priority[a.state] || b.gap-a.gap ||
    Number(b.metric===focus)-Number(a.metric===focus))[0];
}
