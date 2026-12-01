"""Independent fixture replay. Run from any working directory with Python 3 and Rscript."""
import argparse
import csv
import hashlib
import json
import math
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from reference import METRICS, result, common_point

ROOT=Path(__file__).resolve().parent
def readcsv(path):
    with path.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def writecsv(path,rows):
    with path.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def jsonbytes(v):
    return (json.dumps(v,ensure_ascii=False,allow_nan=False,sort_keys=True,indent=2)+'\n').encode('utf-8')
def digest(data):return hashlib.sha256(data).hexdigest()
def dump(path,value):path.write_bytes(jsonbytes(value))
def alerts(point):
    return [dict(metric=k,state=point[k+'_state'],direction='above' if point[k+'_ae']>1 else 'below')
            for k in METRICS if point[k+'_state'] in ('WATCH','ACTION')]

class ReferenceBook:
    """Sequential test harness for release close and read-back on a new process."""
    def __init__(self,root):
        self.root=root;root.mkdir(exist_ok=True)
        self.current=root/'current.json'
    def closed_path(self,release):return self.root/(release.replace(' ','-')+'-closed.json')
    def accept(self,point):
        release=point['release']
        if self.closed_path(release).exists():raise ValueError('CLOSED_RELEASE')
        book=json.loads(self.current.read_bytes()) if self.current.exists() else {'release':release,'points':{}}
        if book['release']!=release:raise ValueError('CLOSE_PREVIOUS_RELEASE_FIRST')
        m=point['month']
        if m in book['points'] and book['points'][m]!=point:raise ValueError('CONFLICTING_SNAPSHOT')
        book['points'][m]=point
        book['latest_month']=max(book['points'])
        dump(self.current,book)
        return book['points'][book['latest_month']]
    def close(self,release):
        book=json.loads(self.current.read_bytes())
        if book['release']!=release:raise ValueError('WRONG_RELEASE')
        snapshot=book['points'][book['latest_month']]
        book.update(valuation_date=snapshot['valuation_date'],closing_alerts=alerts(snapshot))
        path=self.closed_path(release)
        with path.open('xb') as f:f.write(jsonbytes(book))
        self.current.unlink()
        return path

def run(out,rscript):
    out.mkdir(parents=True,exist_ok=True)
    checks=[];scored_by_month={}
    def compare(case,field,want,got,numeric=False):
        if numeric and want not in ('',None):
            passed=got is not None and math.isclose(float(want),float(got),rel_tol=1e-10,abs_tol=1e-10)
        elif want in ('',None):passed=got is None
        else:passed=want==got
        checks.append(dict(case=case,field=field,expected=want,actual=got,result='PASS' if passed else 'FAIL'))
        if not passed: raise ValueError(f'{case} / {field}: wanted {want}, got {got}')
    def score(source,target):
        subprocess.run([rscript,'--vanilla',str(ROOT/'score.R'),str(source),str(target)],cwd=ROOT,check=True)
        return readcsv(target)
    history_expected=json.loads((ROOT/'expected/history_and_mismatch.json').read_bytes())
    def check_history(book,hash_at_close):
        path=book.closed_path('Liability 2025');data=json.loads(path.read_bytes())
        for k,key in [('closed_release','release'),('last_month','latest_month'),('valuation_date','valuation_date'),('closed_alerts','closing_alerts')]:
            compare('history',key,history_expected[k],data[key])
        compare('history','months',history_expected['closed_months'],sorted(data['points']))
        compare('history','frozen SHA-256',hash_at_close,digest(path.read_bytes()))
        return data
    with tempfile.TemporaryDirectory(prefix='stl-history-') as tmp:
        book=ReferenceBook(Path(tmp));monthly=[];frozen=None
        for expected in readcsv(ROOT/'expected/months.csv'):
            m=expected['month'];source=ROOT/'inputs'/(m+'.csv')
            raw=score(source,out/(m+'-scores.csv'));scored_by_month[m]=raw
            point=result(raw)
            for key,want in expected.items():
                compare(m,key,want,point[key],key not in ('release','month','valuation_date') and not key.endswith('_state'))
            point['source_sha256']=digest(source.read_bytes())
            point['models_sha256']={raw[0][k]:digest((ROOT/raw[0][k]).read_bytes()) for k in ['frequency_model','severity_model']}
            point['rule_profile']='demo-50-5-15_psi-0.10-0.25';point['psi_state']='NO_COMPARABLE_SCORE_DISTRIBUTION'
            point['alerts']=alerts(point)
            current=book.accept(point);monthly.append(point)
            if m=='202611':
                compare('November latest','annual_exposure',1,current['annual_exposure'],True)
                compare('November latest','month',m,current['month'])
                # Reprocessing October must retain November as latest.
                old=json.loads(book.current.read_bytes())['points']['202610']
                compare('late October retry','latest',m,book.accept(old)['month'])
                try: result(scored_by_month['202610']+raw)
                except ValueError as exc:compare('cross-month concatenation','error','Cross-month, valuation or release aggregation rejected',str(exc))
                else:raise ValueError('Cross-month concatenation accepted')
            if m=='202612':
                path=book.close('Liability 2025');frozen=digest(path.read_bytes());check_history(book,frozen)
            if m>'202612':
                book=ReferenceBook(Path(tmp))
                check_history(book,frozen)
                compare('new current',m,'Liability 2027',json.loads(book.current.read_bytes())['release'])
                compare('new current','latest_month',m,json.loads(book.current.read_bytes())['latest_month'])
        try:book.accept(monthly[2])
        except ValueError as exc:compare('old release write','result','CLOSED_RELEASE',str(exc))
        else:raise ValueError('Closed release was writable')
        archive=check_history(book,frozen)
        dump(out/'closed-Liability-2025.json',archive)
        dump(out/'current-Liability-2027.json',json.loads(book.current.read_bytes()))
        dump(out/'monthly_actuals.json',monthly)
    raw=score(ROOT/'inputs/basis_cases.csv',out/'edge_scores.csv')
    for e,row in zip(readcsv(ROOT/'expected/basis_cases.csv'),raw,strict=True):
        point=result([row])
        compare('case identity','case_id',e['case_id'],row['case_id'])
        for k,want in e.items():
            if k=='case_id':continue
            got=float(row[k]) if k in ('raw_frequency','raw_severity') else point[k]
            compare(e['case_id'],k,want,got,not k.endswith('_state'))

    # Simulate asynchronous arrival. The November severity score is withheld from this feed.
    freq={m:scored_by_month[m][0] for m in ('202610','202611')};sev={'202610':scored_by_month['202610'][0]}
    common=max(set(freq)&set(sev));latest=max(freq)
    expected_loss,state=common_point(freq,sev,latest)
    same_loss,same_state=common_point(freq,sev,common)
    compare('common period','pair state','ALIGNED',same_state)
    mismatch=dict(frequency_latest_month=latest,severity_latest_month=max(sev),
                  nov_frequency_ae=result([freq[latest]])['frequency_ae'],oct_severity_ae=result([sev[max(sev)]])['severity_ae'],
                  nov_pure_ae=None if expected_loss is None else float(freq[latest]['actual_loss'])/expected_loss,
                  nov_pure_state=state,latest_common_month=common,oct_common_pure_ae=float(freq[common]['actual_loss'])/same_loss)
    for k,got in mismatch.items():compare('model month mismatch',k,history_expected[k],got,k.endswith('_ae'))
    dump(out/'mismatched_latest.json',mismatch)
    writecsv(out/'monthly_comparisons.csv',checks)
    print(f'PASS: {len(checks)} independent field and state checks. Closed history SHA-256 {frozen}')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rscript',default=shutil.which('Rscript') or 'Rscript')
    parser.add_argument('--out',type=Path,default=ROOT/'results')
    args=parser.parse_args();run(args.out.resolve(),args.rscript)
