import {labels} from '../metrics.mjs';

export const metricKeys = ['frequency','severity','pure'];
export const decisionLabels = {
  LOW_VOLUME:labels.insufficient, WATCH:labels.watch, ACTION:labels.action, HEALTHY:labels.healthy,
  ACTUAL_MISSING:'Awaiting actuals', PERIOD_UNMATCHED:'Comparison period mismatch',
  LOSS_BASIS_HOLD:'Loss basis mismatch', NO_DENOMINATOR:'Zero denominator',
  MODEL_MONTH_MISMATCH:'Model months differ', CREDIBILITY_UNKNOWN:'Claim volume unknown'
};
const presentation = {LOW_VOLUME:'insufficient', HEALTHY:'healthy', ACTION:'action', WATCH:'watch', NO_DENOMINATOR:'missing'};
export const decisionClass = code => presentation[code] || code;
export const monthLabel = month => month ? month.slice(0,4)+'-'+month.slice(4) : '—';
export const clockLabel = value => value ? value.replace('T',' ').replace(/(?:\+00:00|Z)$/,' UTC') : 'Not supplied';

const reasons = {
  ACTUAL_MISSING:'Required observations have not been received.',
  PERIOD_UNMATCHED:'The prediction and observed claims cover different periods.',
  LOSS_BASIS_HOLD:'The observed and predicted losses use different valuation bases.',
  NO_DENOMINATOR:'The expected denominator is zero.',
  MODEL_MONTH_MISMATCH:'The component predictions do not share an evaluation month.',
  LOW_VOLUME:'The claim volume is below the review threshold.',
  CREDIBILITY_UNKNOWN:'The claim count needed to assess credibility is unavailable.',
  HEALTHY:'Within management tolerance.', WATCH:'Watch threshold reached.', ACTION:'Action threshold reached.'
};
export function decisionReason(row) {
  return row.reason || reasons[row.state] || row.state;
}

// Receipts are scoped to one release and valuation. Never carry a combined A/E
// or a newer component backwards into a historical evaluation.
export function validateDecisions(rows,month) {
  if(!rows || typeof rows!=='object')throw Error('Missing published metric decisions.');
  for(const k of metricKeys){
    const r=rows[k];
    if(!r || !Object.hasOwn(decisionLabels,r.state))throw Error('Unknown published decision for '+k);
    if(r.month!=null && (!/^\d{4}(0[1-9]|1[0-2])$/.test(r.month) || r.month>month))throw Error('Invalid source month for '+k);
    for(const v of [r.ae,r.actual,r.expected,r.actualRate,r.expectedRate])if(v!=null&&(!Number.isFinite(v)||v<0))throw Error('Invalid published value for '+k);
    if(r.ae!=null && !r.month)throw Error('An A/E requires a source month.');
    if(['MODEL_MONTH_MISMATCH','NO_DENOMINATOR','ACTUAL_MISSING','PERIOD_UNMATCHED','LOSS_BASIS_HOLD'].includes(r.state)&&r.ae!=null)
      throw Error('A held comparison cannot publish a numeric A/E.');
  }
  const f=rows.frequency.month,s=rows.severity.month,p=rows.pure;
  if(p.ae!=null && (p.month!==f || p.month!==s))throw Error('Combined A/E belongs to different component months.');
  return rows;
}
export function summaryDecision(rows) {
  const priority=['ACTION','MODEL_MONTH_MISMATCH','PERIOD_UNMATCHED','LOSS_BASIS_HOLD','ACTUAL_MISSING','WATCH','NO_DENOMINATOR','CREDIBILITY_UNKNOWN','LOW_VOLUME','HEALTHY'];
  const state=priority.find(code=>metricKeys.some(k=>rows[k].state===code));
  const key=metricKeys.find(k=>rows[k].state===state);
  return {key,state,reason:decisionReason(rows[key])};
}
