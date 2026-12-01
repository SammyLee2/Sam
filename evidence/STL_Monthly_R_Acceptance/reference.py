"""Reference calculation only. Input is one valuation snapshot of direct R scores."""
from math import isfinite, isclose

METRICS=('frequency','severity','pure')
def number(x):
    if x in (None,''):return None
    v=float(x)
    if not isfinite(v) or v<0:raise ValueError('Invalid non-negative measure: '+str(x))
    return v

def complete_sum(values):
    return None if any(v is None for v in values) else sum(values)

def product(x,y):
    return None if x is None or y is None else x*y

def expected_count(row):
    value=number(row['raw_frequency'])
    same=row['period_match']=='TRUE'
    kind=row['frequency_kind']
    if kind=='annual_rate':
        return product(value,number(row['period_py'])) if same else None
    if kind=='asof_count':
        return value if same else None
    if kind=='contract_count':
        if same:return value
        share=number(row['window_fraction'])
        if share is not None and share>1:raise ValueError('Invalid contract window share')
        return product(value,share)
    raise ValueError('Undeclared frequency output unit')

def result(rows):
    if not rows:raise ValueError('No rows in snapshot')
    identity={(r['release'],r['month'],r['valuation_date']) for r in rows}
    if len(identity)!=1:raise ValueError('Cross-month, valuation or release aggregation rejected')
    if len({(r['policy_id'],r['term_id']) for r in rows})!=len(rows):raise ValueError('Duplicate policy term')
    cnt=[number(r['claims']) for r in rows];loss=[number(r['actual_loss']) for r in rows]
    if any(v is not None and not v.is_integer() for v in cnt):raise ValueError('Non-integer claim count')
    severity=[number(r['raw_severity']) for r in rows]; expected=[expected_count(r) for r in rows]
    release,month,valuation=next(iter(identity))
    t=dict(release=release,month=month,valuation_date=valuation,contracts=len(rows),
           annual_exposure=complete_sum([number(r['annual_exposure']) for r in rows]),
           period_py=complete_sum([number(r['period_py']) for r in rows]),claims=complete_sum(cnt),
           expected_claims=complete_sum(expected),actual_loss=complete_sum(loss),
           conditional_expected_loss=complete_sum([product(c,s) for c,s in zip(cnt,severity)]),
           expected_loss=complete_sum([product(e,s) for e,s in zip(expected,severity)]))
    for metric,n,d in [('frequency',t['claims'],t['expected_claims']),('severity',t['actual_loss'],t['conditional_expected_loss']),('pure',t['actual_loss'],t['expected_loss'])]:
        ae=None
        if metric in ('frequency','pure') and any(e is None for e in expected):state='PERIOD_UNMATCHED'
        elif metric in ('severity','pure') and any(r['severity_match']!='TRUE' for r in rows):state='LOSS_BASIS_HOLD'
        elif n is None or d is None:state='ACTUAL_MISSING'
        elif d==0:state='NO_DENOMINATOR'
        else:
            ae=n/d
            if (metric!='severity' and t['expected_claims']<50) or (metric!='frequency' and (t['claims'] is None or t['claims']<50)):
                state='LOW_VOLUME' if t['claims'] is not None or metric=='frequency' else 'CREDIBILITY_UNKNOWN'
            else:
                gap=abs(ae-1)
                state='ACTION' if gap>.15 or isclose(gap,.15,abs_tol=1e-12) else 'WATCH' if gap>.05 or isclose(gap,.05,abs_tol=1e-12) else 'HEALTHY'
        t[metric+'_ae']=ae;t[metric+'_state']=state
    return t

def common_point(frequency, severity, month):
    """Component rows are dictionaries by evaluation month from actual score receipts."""
    f=frequency.get(month);s=severity.get(month)
    if not f or not s:return None,'MODEL_MONTH_MISMATCH'
    key=lambda r:(r['release'],r['month'],r['valuation_date'],r['policy_id'],r['term_id'])
    if key(f)!=key(s):return None,'MODEL_MONTH_MISMATCH'
    return product(expected_count(f),number(s['raw_severity'])),'ALIGNED'
