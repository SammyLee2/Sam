import {esc} from './ui.mjs';

function utcTime(value) {
  if (typeof value !== 'string' || !/(Z|[+-]\d\d:\d\d)$/.test(value)) return '';
  const date=new Date(value);
  if (!Number.isFinite(date.getTime())) return '';
  return date.toISOString().replace('T',' ').slice(0,19)+' UTC';
}

export function refreshNotice(registry, status) {
  if (!status) return '';
  const matching=status.snapshotId===registry.snapshotId;
  const time=matching ? utcTime(status.lastSuccessfulAt) : '';
  const failed=status.status==='failed';
  const heading=failed?'Refresh failed · showing the previous snapshot':'Last successful refresh';
  const stamp=time || 'Time unavailable for this snapshot';
  const reason=failed && status.reason ? '<span>'+esc(status.reason)+'</span>' : '';
  return '<aside class="refresh-notice'+(failed?' stale':'')+'" role="status"><strong>'+esc(heading)+'</strong>'+
    '<span>'+(failed?'Last successful refresh · ':'')+esc(stamp)+'</span>'+
    '<span>Snapshot <code>'+esc(registry.snapshotId)+'</code> · Valuation '+esc(registry.valuationDate)+'</span>'+reason+'</aside>';
}
