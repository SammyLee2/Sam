"""Replay synthetic folder moves, model registrations, valuation changes and recovery."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def read(file):
    return json.loads(file.read_text(encoding='utf-8-sig'))


def test_copy(test, node):
    # Do not copy the user's active business data. Use only shipped sample inputs.
    for name in ('sas', 'scripts', 'samples'):
        shutil.copytree(ROOT/name, test/name, ignore=shutil.ignore_patterns('__pycache__'))
    shutil.copytree(ROOT/'dist', test/'dist', ignore=shutil.ignore_patterns('data'))
    for name in ('config', 'models', 'inputs'):
        (test/name).mkdir()
    shutil.copyfile(ROOT/'Start_Quarterly_Sample.cmd', test/'Start_Quarterly_Sample.cmd')
    cfg = {'registry':'models/registry.json','cells':'inputs/cells.sas7bdat','controls':'inputs/controls.sas7bdat',
           'encoding':'utf-8','cell_columns':{},'control_columns':{}}
    (test/'config/monitor.json').write_text(json.dumps(cfg), encoding='utf-8')
    if os.name == 'nt':
        shutil.copytree(ROOT/'runtime', test/'runtime')
    public = test/'dist/data'
    def switch(name):
        sample = test/'samples'/name
        for field, file in [('registry','registry.json'),('cells','cells.sas7bdat'),('controls','controls.sas7bdat')]:
            if (sample/file).is_file():
                shutil.copyfile(sample/file, test/cfg[field])
    def run(success=True):
        if os.name == 'nt':
            cmd = ['cmd.exe', '/d', '/c', 'Start_Quarterly_Sample.cmd', '--no-open']
            cwd = test
        else:
            cmd = [sys.executable, str(test/'scripts/start_monitor.py'), '--no-open', '--node', node]
            cwd = test.parent
        r = subprocess.run(cmd, cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, timeout=120)
        if (r.returncode == 0) != success:
            raise AssertionError(r.stdout.decode('utf-8','replace'))
    def published():
        reg = read(public/'registry.json')
        page = test/'state/pages'/(reg['snapshotId']+'.html')
        embedded = json.loads(re.search(r'const embeddedAssets=(.*?);\n',page.read_text(encoding='utf-8')).group(1))
        for n in ('registry.json',reg['factFile'],reg['pairedFile']):
            assert base64.b64decode(embedded['./data/'+n].split(',',1)[1]) == (public/n).read_bytes()
        return reg, read(public/reg['pairedFile'])
    def check(name, number, claims, expected, loss, conditional, prediction):
        switch(name); run(); reg, pair = published()
        assert len(reg['models']) == number
        current = reg['quarters'][-1]
        rows = [dict(zip(pair['columns'],r)) for r in pair['rows']]
        latest = [r for r in rows if r['quarter']==current and any(m['id']==r['freq_model'] and
                  m['effective']<=current<=m['through'] for m in reg['models'])]
        sums = [sum(r[k] for r in latest) for k in ('claims','expected_claims','actual_loss',
                'conditional_expected_loss','expected_loss')]
        assert sums == [claims,expected,loss,conditional,prediction],sums
        print(name, reg['snapshotId'], [round(claims/expected,4), round(loss/conditional,4), round(loss/prediction,4)])
    check('previous',2,110,100,143000,157300,143000)
    check('golden',4,126,120,185400,186000,170000)
    before = {p.name:hashlib.sha256(p.read_bytes()).digest() for p in public.iterdir()}
    run()
    pages = test/'state/pages'
    retained_pages = {f.name:hashlib.sha256(f.read_bytes()).digest() for f in pages.iterdir()}
    switch('rejected'); run(False)
    assert retained_pages == {f.name:hashlib.sha256(f.read_bytes()).digest() for f in pages.iterdir()}
    assert before == {p.name:hashlib.sha256(p.read_bytes()).digest() for p in public.iterdir()}
    msg=(test/'state/last-error.txt').read_text(encoding='utf-8')
    assert all(s in msg for s in ('actual_loss','185400','185402','inputs/controls.sas7bdat'))
    assert 'scl-golden-2027q1-r1.html' in (test/'state/refresh-failed.html').read_text(encoding='utf-8')
    switch('golden'); run(); published()
    config = test/'models/registry.json'
    r=read(config);r['source']='Different source';config.write_text(json.dumps(r),encoding='utf-8')
    run(False)
    assert 'different contents' in (test/'state/last-error.txt').read_text(encoding='utf-8')
    check('revalued',4,126,120,187400,186000,170000)
    print('PASS: relocated folder, registration, data replacement, retry, rejection, last-good integrity, recovery, ID collision and offline page contents.')


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--node',default='node',help='Native Node for non-Windows test host')
    a=cli.parse_args()
    with tempfile.TemporaryDirectory(prefix='Pricing migration ') as t:
        p=Path(t)/'Copied Monitor with spaces'
        p.mkdir()
        test_copy(p,a.node)
