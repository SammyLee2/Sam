"""Compare the exact DATA distribution's published page with fixed independent controls.
Uses temporary writable copies, real SAS files and real R inference. See README.
"""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
METRICS = ("frequency", "severity", "pure")
STATUS = dict(LOW_VOLUME="insufficient", NO_DENOMINATOR="missing", ACTION="action", WATCH="watch")
DATA_HASH = "29ce78017454213ed9daaebd048412ae3a72d39759f1a71a555e40d1614805c7"

def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def sha(path):
    with path.open("rb") as f:
        h = hashlib.sha256()
        for chunk in iter(lambda: f.read(1024*1024), b""):
            h.update(chunk)
        return h.hexdigest()

def tree(path):
    return {p.relative_to(path).as_posix():sha(p) for p in sorted(path.rglob("*")) if p.is_file()}

def run(args, must_pass=True):
    process = subprocess.run(list(map(str,args)), capture_output=True, text=True, encoding="utf-8",errors="replace")
    if must_pass and process.returncode:
        raise RuntimeError(process.stdout + process.stderr)
    return process

def expected_metrics(ref):
    return {m:{"display":f"{float(ref[m+'_ae']):.3f}×" if ref[m+'_ae'] else "—",
               "state":STATUS.get(ref[m+'_state'], ref[m+'_state'])} for m in METRICS}

def main(args):
    actual_sha=sha(args.zip)
    if actual_sha != args.data_sha256.lower():
        raise SystemExit(f"DATA SHA-256 mismatch: {actual_sha}")
    args.out.mkdir(parents=True,exist_ok=True)
    result=dict(sha256=actual_sha,data_sha256=args.data_sha256,bytes=args.zip.stat().st_size,
                os=platform.platform(),windows_cmd="NOT_RUN",monthly=[],history=[],edges=[],checks={})
    months=read_csv(ROOT/"expected/months.csv")
    cases=read_csv(ROOT/"expected/basis_cases.csv")
    sources={r["case_id"]:r for r in read_csv(ROOT/"inputs/basis_cases.csv")}
    with tempfile.TemporaryDirectory(prefix="STL DATA acceptance ") as tmp:
        temp=Path(tmp)
        with zipfile.ZipFile(args.zip) as z:
            z.extractall(temp)
        app=temp/"PricingModelMonitor"
        r=args.rscript or app/"runtime/R/bin/x64/Rscript.exe"
        node=args.node or app/"runtime/node/node.exe"
        def refresh(ok=True):
            return run([sys.executable,app/"scripts/monthly_monitor.py","--no-open","--rscript",r,"--node",node],ok)
        def screen(shelf="current", month=""):
            return json.loads(run([node,HERE/"read_page.mjs",app,shelf,month]).stdout)
        # Work only in the extracted copy. Start from a clean registration for each release.
        active=app/"Products/Liability"
        existing=app/"Products"
        existing.rename(temp/"original-shelves")
        (existing/"History").mkdir(parents=True)
        sample=app/"samples/monthly-reviews"
        def fresh(version):
            original=sample/f"Liability {version}"
            shutil.copytree(original,active,ignore=shutil.ignore_patterns("inputs","controls","evaluations","output"))
            for sub in ("inputs","controls"): (active/sub).mkdir()
            return original
        def stage(m,version):
            shutil.copy2(ROOT/f"sas/{m}_scoring.sas7bdat",active/f"inputs/{m}_scoring.sas7bdat")
            shutil.copy2(sample/f"Liability {version}/controls/{m}.csv",active/f"controls/{m}.csv")
        archive=existing/"History/Liability 2025"
        for ref in months:
            m=ref["month"]
            version=ref["release"].split()[-1]
            if m in ("202610","202701"): fresh(version)
            stage(m,version)
            refresh()
            s=screen()
            assert s["selected"]==s["used"]==m and s["valuation_date"]==ref["valuation_date"],s
            assert s["contracts"]==int(ref["contracts"]),s
            want_totals={k:float(ref["period_py" if k=="exposure" else k]) for k in
                ("exposure","claims","expected_claims","actual_loss","conditional_expected_loss","expected_loss")}
            for key,value in want_totals.items():
                assert math.isclose(value,s["totals"][key],abs_tol=1e-7,rel_tol=1e-10),(m,key,s)
            want=expected_metrics(ref)
            assert s["metrics"]==want,(m,s["metrics"],want)
            result["monthly"].append(dict(month=m,expected=want,expected_totals=want_totals,actual=s))
            if m=="202612":
                active.rename(archive)
                baseline=tree(archive)
                closing=s
            if m>="202612":
                if m=="202612":refresh()
                hist=screen("history","202612")
                after=tree(archive)
                assert baseline==after and closing["metrics"]==hist["metrics"] and closing["valuation_date"]==hist["valuation_date"]
                pointer=json.loads((archive/"output/latest.json").read_text())
                entry=archive/pointer["months"]["202612"]["record"]
                result["history"].append(dict(after=m,record_sha256=sha(entry),page_sha256=sha(archive/pointer["page"]),
                  unchanged_files=len(after),valuation_date=hist["valuation_date"],metrics=hist["metrics"]))
        # Each case is a separate, explicitly registered copy of the 2025 demo.
        # No optional external controls: isolate scoring/period treatment from reconciliation.
        for ref in cases:
            cid=ref["case_id"]
            shutil.rmtree(active)
            fresh("2025")
            cfgpath=active/"product.json"
            cfg=json.loads(cfgpath.read_text())
            cfg.pop("controls",None)
            cfg["models"]["frequency"]["unit"]="claims_per_py" if sources[cid]["frequency_kind"]=="annual_rate" else "claims_for_exposure"
            cfg["models"]["frequency"]["columns"]["score_window_py"]={"source":"score_window_py","type":"numeric"}
            cfgpath.write_text(json.dumps(cfg))
            shutil.copy2(ROOT/f"sas/cases/{cid}.sas7bdat",active/"inputs/202611_scoring.sas7bdat")
            # Avoid duplicate release IDs in archive for isolated edge runs.
            if archive.exists():archive.rename(temp/"closed-archive")
            p=refresh(False)
            ui=screen()
            expected=expected_metrics(ref)
            result["edges"].append(dict(case=cid,expected=expected,actual=ui,exit_code=p.returncode,
              display_and_state_match=ui["metrics"]==expected,
              reference_raw=[ref["raw_frequency"],ref["raw_severity"]]))
        # Score both components in October, then deliver only the frequency file in November.
        shutil.rmtree(active)
        fresh("2025")
        cfgpath=active/"product.json"
        cfg=json.loads(cfgpath.read_text())
        cfg["models"]["severity"]["input"]["folder"]="severity_input"
        cfgpath.write_text(json.dumps(cfg))
        sev=active/"severity_input"
        sev.mkdir()
        stage("202610","2025")
        shutil.copy2(active/"inputs/202610_scoring.sas7bdat",sev)
        refresh()
        stage("202611","2025")
        p=refresh(False)
        result["asynchronous"]=dict(expected=json.loads((ROOT/"expected/history_and_mismatch.json").read_text()),
                                      actual=screen(),october=screen(month="202610"),exit_code=p.returncode)
        # Rebuild original quarterly fixture through the app's separate quarterly entry point.
        q=run([sys.executable,app/"scripts/start_monitor.py","--no-open","--node",node])
        with zipfile.ZipFile(ROOT/"quarterly/SCL_Golden_Check.zip") as z:
            z.extractall(temp/"oracle")
        oracle=temp/"oracle/SCL_Golden_Check"
        data=app/"dist/data"
        result["checks"]["quarterly_reconcile"]=run([sys.executable,oracle/"verify.py",data]).stdout.strip()
        result["checks"]["quarterly_ui"]=run([node,oracle/"check_ui.mjs",app/"dist",data]).stdout.strip()
        reg=json.loads((data/"registry.json").read_text())
        pair=json.loads((data/reg["pairedFile"]).read_text())
        model=next(m for m in reg["models"] if m["release"]=="2027.1" and m["kind"]=="frequency")
        rows=[dict(zip(pair["columns"],r)) for r in pair["rows"] if r[0]==model["id"]]
        latest=[r for r in rows if r["quarter"]=="2027-Q1"]
        def total(field):return sum(r[field] for r in latest)
        actual=[total("exposure"),sum(r["exposure"] for r in rows if r["quarter"] in model["baseline"])/len(model["baseline"]),
                round(total("claims")/total("expected_claims"),3),round(total("actual_loss")/total("conditional_expected_loss"),3),
                round(total("actual_loss")/total("expected_loss"),3)]
        expected=[1200,1000,1.050,0.997,1.091]
        assert actual==expected
        result["quarterly"]=dict(expected=expected,actual=actual,fields=["latest_py","training_avg_py","frequency","severity","pure"])
    # Keep temporary paths out of recorded product error messages.
    payload=json.dumps(result,ensure_ascii=False,indent=2).replace(str(temp),"[extracted ZIP]")
    path=args.out/"release_comparison.json"
    path.write_text(payload+"\n",encoding="utf-8")
    diff=[a["case"] for a in result["edges"] if not a["display_and_state_match"]]
    print(f"{actual_sha}: 5 monthly records, 3 archive checks and quarterly controls passed. Edge differences: {diff}.")
    return bool(diff or result["asynchronous"]["actual"]["used"]!="202611")

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip",type=Path)
    parser.add_argument("--data-sha256",default=DATA_HASH)
    parser.add_argument("--rscript",type=Path)
    parser.add_argument("--node",type=Path)
    parser.add_argument("--out",type=Path,required=True)
    sys.exit(2 if main(parser.parse_args()) else 0)
