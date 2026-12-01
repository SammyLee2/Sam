"""End-to-end acceptance on copies of the distributed fixtures. Production inputs are never opened."""
import argparse
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
SUITE=ROOT/"acceptance/stl-monthly-r"
# Fixture registrations/inputs remain available even if the user's active folder has moved.
SAMPLES=ROOT/"samples/monthly-reviews"

def read(path):
    return json.loads(path.read_text(encoding="utf-8"))

def write(path,obj):
    path.write_text(json.dumps(obj,indent=2),encoding="utf-8")

def tree(folder):
    return {p.relative_to(folder).as_posix():(p.stat().st_mtime_ns,hashlib.sha256(p.read_bytes()).hexdigest())
            for p in folder.rglob("*") if p.is_file()}

def catalog(path):
    marker="globalThis.monitorPortfolio="
    data=path.read_text(encoding="utf-8")
    return json.JSONDecoder().raw_decode(data.split(marker,1)[1])[0]

def verify(work,rscript,node):
    for name in ("dist","scripts"):
        shutil.copytree(ROOT/name,work/name,ignore=shutil.ignore_patterns("__pycache__"))
    (work/"config").mkdir()
    (work/"config/monitor.json").write_text(json.dumps(dict(portfolioRoot="Products",rscript="runtime/R/bin/x64/Rscript.exe")))
    base=work/"Products"
    base.mkdir()
    hist=base/"History"
    hist.mkdir()
    prod=base/"Liability"
    def launch(expected=None,use_r=True):
        result=subprocess.run([sys.executable,"-X","utf8",str(work/"scripts/monthly_monitor.py"),"--no-open",
                               "--node",str(node),"--rscript",str(rscript if use_r else work/"disabled-R")],
                              stdout=subprocess.PIPE,stderr=subprocess.STDOUT,cwd=work.parent)
        message=result.stdout.decode("utf-8","replace")
        if expected is None:
            assert result.returncode==0,message
        else:
            assert result.returncode and expected in message,message
        return message
    def check(month,ref):
        ptr=read(prod/"output/latest.json")
        rec=read(prod/ptr["months"][month]["record"])
        assert rec["contracts"]==int(ref["contracts"])
        assert rec["lossValuationDate"]==ref["valuation_date"]
        assert rec["month"]==month
        for k,v in rec["totals"].items():
            assert math.isclose(v,float(ref["period_py" if k=="exposure" else k]),abs_tol=1e-7,rel_tol=1e-10),(month,k,v,ref)
        ratios=[("frequency","claims","expected_claims"),("severity","actual_loss","conditional_expected_loss"),("pure","actual_loss","expected_loss")]
        for name,a,b in ratios:
            if rec["totals"][b]:
                assert math.isclose(rec["totals"][a]/rec["totals"][b],float(ref[name+"_ae"]),rel_tol=1e-9,abs_tol=1e-9)
            else:
                assert ref[name+"_ae"]==""
        return rec
    refs={r["month"]:r for r in csv.DictReader((SUITE/"expected/months.csv").read_text().splitlines())}
    # Register the two existing R models once. A second month requires only its SAS.
    example = SAMPLES / "Liability 2025"
    shutil.copytree(example, prod, ignore=shutil.ignore_patterns("inputs", "controls", "output", "evaluations"))
    shutil.copyfile(ROOT / "samples/SAS-only/product.json", prod / "product.json")
    inputs = prod / "inputs"
    inputs.mkdir()
    shutil.copyfile(example / "inputs/202610_scoring.sas7bdat", inputs / "202610_scoring.sas7bdat")
    assert "1 scored, 1 saved" in launch()
    check("202610", refs["202610"])
    shutil.copyfile(SUITE / "sas/cases/missing_loss.sas7bdat", inputs / "202611_scoring.sas7bdat")
    assert "1 scored, 2 saved" in launch()
    record_path = prod / read(prod / "output/latest.json")["months"]["202611"]["record"]
    record = read(record_path)
    raw_file = record_path.parent / record["scoresFile"]
    assert hashlib.sha256(raw_file.read_bytes()).hexdigest() == record["scoresSha256"]
    with raw_file.open(encoding="utf-8", newline="") as fh:
        score, = csv.DictReader(fh)
    assert math.isclose(float(score["frequency_score"]), 1.2)
    assert math.isclose(float(score["severity_score"]), 2000)
    assert score["frequency_kind"] == "annual_rate"
    assert math.isclose(record["metricResults"]["frequency"]["ae"], 2/1.1)
    assert record["metricResults"]["severity"]["state"] == "ACTUAL_MISSING"
    assert record["controlStatus"] == "not_configured"
    assert "0 scored, 2 saved" in launch(use_r=False)
    shutil.rmtree(prod)
    print("PASS register once / two SAS-only months / retained raw scores and metric-level missing loss / cached retry",flush=True)
    shutil.copytree(SAMPLES/"Liability 2025",prod)
    # Start with a genuine missing middle month, then deliver the exact SAS + independent control.
    withheld=work/"late"
    withheld.mkdir()
    for sub in ("inputs","controls"):
        path=next((prod/sub).glob("202611*"))
        path.rename(withheld/path.name)
    launch()
    assert list(read(prod/"output/latest.json")["months"])==["202610","202612"]
    check("202610",refs["202610"]);check("202612",refs["202612"])
    for p in withheld.iterdir():
        p.rename(prod/("controls" if p.suffix==".csv" else "inputs")/p.name)
    launch()
    nov=check("202611",refs["202611"])
    assert nov["contracts"]==1 and math.isclose(nov["totals"]["exposure"],11/12)
    html=work/"state/Monthly_Monitor.html"
    assert [e["month"] for e in catalog(html)["current"][0]["evaluations"]]==["202610","202611","202612"]
    baseline=tree(prod/"output"),tree(prod/"evaluations")
    launch(use_r=False)
    assert baseline==(tree(prod/"output"),tree(prod/"evaluations"))
    print("PASS cumulative snapshots / late arrival / no interpolation / identical retry",flush=True)
    archived=hist/"Liability 2025"
    prod.rename(archived)
    for name in ("inputs","product.json","models"):
        (archived/name).rename(archived/("unused-"+name))
    original=tree(archived)
    launch(use_r=False)
    book=catalog(html)
    assert not book["current"] and [p["id"] for p in book["history"]]==["liability-2025"]
    frozen=archived/read(archived/"output/latest.json")["page"]
    assert len(catalog(frozen)["history"][0]["evaluations"])==3
    shutil.copytree(SAMPLES/"Liability 2027",prod)
    launch()
    assert sorted(read(prod/"output/latest.json")["months"])==["202701","202702"]
    check("202701",refs["202701"]);check("202702",refs["202702"])
    assert original==tree(archived)
    print("PASS archived inputs, models and registration unavailable / read-only history / Jan 2027 cutover",flush=True)
    before=tree(prod/"output"),tree(prod/"evaluations")
    ctrl=prod/"controls/202702.csv"
    sas=prod/"inputs/202702_scoring.sas7bdat"
    good_ctrl,good_sas=ctrl.read_bytes(),sas.read_bytes()
    repl=ROOT/"samples/monthly-revalued"
    shutil.copyfile(repl/sas.name,sas)
    launch(expected="actual_loss")
    assert "202702" in (work/"state/monthly-error.txt").read_text(encoding="utf-8")
    assert before==(tree(prod/"output"),tree(prod/"evaluations"))
    assert catalog(html)["current"][0]["lastAttempt"]["state"]=="prediction_failed"
    shutil.copyfile(repl/ctrl.name,ctrl)
    launch()
    changed={**refs["202702"],"actual_loss":"2500","pure_ae":"2.5","severity_ae":"1"}
    check("202702",changed)
    assert len(read(prod/"output/latest.json")["months"])==2
    ctrl.write_bytes(good_ctrl);sas.write_bytes(good_sas)
    launch();check("202702",refs["202702"])
    print("PASS correction in place / failed control retains published output / restore and recover",flush=True)
    wrong=prod/"inputs/202612_scoring.sas7bdat"
    shutil.copyfile(archived/"unused-inputs"/wrong.name,wrong)
    launch(expected="Outside review window")
    wrong.unlink()
    cmv=base/"CMV"
    shutil.copytree(SAMPLES/"Liability 2025",cmv)
    new=read(cmv/"product.json")
    new.update(id="cmv-fleet-demo",product="CMV Fleet",coverageId="fleet")
    new["nodes"]=[dict(id="cmv",parent=None,name="CMV",icon="layers",state="Active"),
                  dict(id="fleet",parent="cmv",name="Fleet",icon="layers",state="Active")]
    for role,m in new["models"].items():
        m["id"]="fleet-"+role+"-demo"
        m["columns"]["term_class"]={"source":"term_id","type":"factor","levels":["503-A"]}
    new["basisFields"].pop("frequencyKind")
    frequency=new["models"]["frequency"]
    frequency.update(predictType="link",inverse="model_linkinv",unit="claims_for_exposure")
    frequency["columns"]["score_window_py"]={"source":"period_py","type":"numeric"}
    severity=new["models"]["severity"]
    severity.update(adapter="models/predict_severity.R",inverse="exp")
    (cmv/severity["adapter"]).write_text('predict_model <- function(model, data, options) stats::predict(model, newdata=data, type="link")\n',encoding="utf-8")
    # Same synthetic risk terms for both products; an unknown fitted-input level appears in December.
    write(cmv/"product.json",new)
    for sub in ("inputs","controls"):
        p=next((cmv/sub).glob("202612*"));p.rename(withheld/p.name)
    launch()
    assert {p["id"] for p in catalog(html)["current"]}=={"liability-2027","cmv-fleet-demo"}
    original=tree(cmv/"output")
    for p in withheld.iterdir():
        p.rename(cmv/("controls" if p.suffix==".csv" else "inputs")/p.name)
    launch(expected="Unknown factor level in term_class: 604-A")
    assert tree(cmv/"output")==original
    print("PASS new CMV scored and listed / offset count and link-scale adapter match independent controls / invalid factor identifies file, model and level / last good preserved",flush=True)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--rscript",type=Path,default=ROOT/"runtime/R/bin/x64/Rscript.exe")
    parser.add_argument("--node",type=Path,default=ROOT/"runtime/node/node.exe")
    args=parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="Pricing acceptance ") as tmp:
        work=Path(tmp)/"Copied Product Monitor"
        work.mkdir()
        verify(work,args.rscript.resolve(),args.node.resolve())
