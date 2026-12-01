"""Check a copied dashboard's published files against independent SCL controls. Standard Python 3."""
import csv
import json
import sys
from decimal import Decimal as D
from pathlib import Path

HERE = Path(__file__).resolve().parent
KEY = ('freq_model', 'sev_model', 'quarter')
MEASURES = ('exposure', 'claims', 'expected_claims', 'actual_loss', 'conditional_expected_loss', 'expected_loss')
KINDS = ('frequency', 'severity', 'pure')

def records(name):
    with (HERE / name).open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))

def same(actual, expected, context):
    if actual != expected:
        raise ValueError(f'{context}: expected {expected}, received {actual}')

def load(folder, name):
    return json.loads((folder / name).read_text(encoding='utf-8'),parse_float=D,parse_int=D)

def sums(items):
    return [sum((D(r[k]) for r in items), D(0)) for k in MEASURES]

def key(r):
    return tuple(r[k] for k in KEY)

def ratios(v):
    _,c,e,a,h,p=v
    return [num/den if den else None for num,den in [(c,e),(a,h),(a,p)]]

def verify(folder):
    reg=load(folder,'registry.json')
    same(reg['snapshotId'],'scl-golden-2027q1-r1','snapshot ID')
    src=load(folder,reg['pairedFile'])
    marginal=load(folder,reg['factFile'])
    for f in [src,marginal]:same(f['snapshotId'],reg['snapshotId'],'snapshot versions')
    cells=[dict(zip(src['columns'],r)) for r in src['rows']]
    source=records('input/cells.csv')
    def canonical(r):
        return (*key(r),int(r['freq_decile']),int(r['sev_decile']),*(D(r[k]) for k in MEASURES))
    same(sorted(map(canonical,cells)),sorted(map(canonical,source)),'all input cells')
    controls=records('input/controls.csv')
    same(set(map(key,controls)),set(map(key,cells)),'control keys')
    for c in controls:
        same(sums([r for r in cells if key(r)==key(c)]),[D(c[k]) for k in MEASURES],key(c))
    rows=[dict(zip(marginal['columns'],r)) for r in marginal['rows']]
    found=set()
    for r in rows:
        m,q,d=r['modelId'],r['quarter'],r['bucket']
        kind='freq' if m.startswith('stl-frequency-') else 'sev'
        selected=[x for x in cells if x[kind+'_model']==m and x['quarter']==q and x[kind+'_decile']==d]
        v=sums(selected)
        expected=v[:3] if kind=='freq' else [v[1],v[3],v[4]]
        same([r[k] for k in ['weight','actual','expected']],expected,(m,q,d))
        if (m,q,d) in found:raise ValueError('Duplicate marginal row')
        found.add((m,q,d))
    wanted={(r[k],r['quarter'],d) for r in controls for k in KEY[:2] for d in range(1,11)}
    same(found,wanted,'all marginal buckets')
    for target in records('expected_kpis.csv'):
        q=target['quarter']
        models=[m for m in reg['models'] if m['node']=='stl' and m['effective']<=q<=m['through']]
        same(sorted(m['release'] for m in models),[target['release']]*2,'active versions')
        mid={m['kind']:m['id'] for m in models}
        b=set(models[0]['baseline']);same(b,set(models[1]['baseline']),'paired baseline')
        filter_col='freq_decile' if target['ranking']=='frequency' else 'sev_decile'
        subset=[c for c in cells if c['freq_model']==mid['frequency'] and c['sev_model']==mid['severity']
                and (target['decile']=='all' or c[filter_col]==int(target['decile']))]
        now=sums([c for c in subset if c['quarter']==q])
        train=sums([c for c in subset if c['quarter'] in b])
        expected=[D(target[k]) for k in ('latest_exposure',*MEASURES[1:])]
        same(now,expected,target['decile'])
        same(train[0]/len(b),D(target['training_avg_exposure']),'training average')
        same(ratios(train),[D(1)]*3,'training ratios')
        for i,k in enumerate(KINDS):
            same(format(ratios(now)[i],'.3f'),target[k+'_ui'],k+' display')
    print('PASS: snapshot ID, 10 source cells, 5 independent control totals, 100 marginal rows, 6 filtered KPI and release checks.')

if __name__=='__main__':
    try:
        verify(Path(sys.argv[1]) if len(sys.argv)>1 else HERE/'staged'/'scl-golden-2027q1-r1')
    except (KeyError,ValueError,IndexError,OSError) as err:
        sys.exit('FAIL: '+str(err))
