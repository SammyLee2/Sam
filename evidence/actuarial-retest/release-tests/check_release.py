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

def matches_number(actual, expected):
    if expected in (None, ""):
        return actual is None
    return actual is not None and math.isclose(float(actual),float(expected),abs_tol=1e-7,rel_tol=1e-10)

def edge_checks(ref, ui):
    totals=ui.get("totals") or {}
    comparisons={}
    for name in ("expected_claims","conditional_expected_loss","expected_loss"):
        comparisons[name]={"expected":ref[name] or None,"actual":totals.get(name),
                           "pass":name in totals and matches_number(totals[name],ref[name])}
    published=ui.get("metricResults") or {}
    for metric in METRICS:
        value=published.get(metric,{})
        comparisons[metric]={"expected_state":ref[metric+"_state"],"published":value,
            "pass":"ae" in value and matches_number(value["ae"],ref[metric+"_ae"])
            and value.get("state")==ref[metric+"_state"] and bool(value.get("reason"))}
    return comparisons

def async_checks(ui, october, oracle):
    receipt=ui.get("metricResults") or {}
    shown=ui.get("observations") or {}
    reference=ui.get("latestCommon") or {}
    expected={
        "frequency":(oracle["frequency_latest_month"],oracle["nov_frequency_ae"],"LOW_VOLUME"),
        "severity":(oracle["severity_latest_month"],oracle["oct_severity_ae"],"LOW_VOLUME"),
        "pure":(None,None,oracle["nov_pure_state"]),
    }
    checks={}
    for k,(month,ae,state) in expected.items():
        v=receipt.get(k,{})
        displayed=ui.get("metrics",{}).get(k,{})
        month_label=month[:4]+"-"+month[4:] if month else "—"
        checks[k]=(v.get("state")==state and matches_number(v.get("ae"),ae)
            and (not month or v.get("month")==month) and bool(v.get("reason"))
            and shown.get(k,{}).get("sourceMonth") in ([month_label] if month else ["—",None])
            and displayed.get("display")==("—" if ae is None else f"{ae:.3f}×"))
    common=oracle["latest_common_month"]
    text=ui.get("commonOnScreen") or ""
    checks["common"]=(reference.get("month")==common and matches_number(reference.get("pureAE"),oracle["oct_common_pure_ae"])
        and common[:4]+"-"+common[4:] in text and f"{oracle['oct_common_pure_ae']:.3f}×" in text
        and october.get("metrics",{}).get("pure",{}).get("display")==f"{oracle['oct_common_pure_ae']:.3f}×")
    return checks

def main(args):
    actual_sha=sha(args.zip)
    expected_sha=args.candidate_sha256 or args.data_sha256 or DATA_HASH
    if actual_sha != expected_sha.lower():
        raise SystemExit(f"ZIP SHA-256 mismatch: {actual_sha}")
    args.out.mkdir(parents=True,exist_ok=True)
    result=dict(sha256=actual_sha,data_sha256=None if args.candidate_sha256 else expected_sha,
                source="ENGINEERING_CANDIDATE" if args.candidate_sha256 else "DATA_HANDOFF",bytes=args.zip.stat().st_size,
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
              data_checks=edge_checks(ref,ui),reference_raw=[ref["raw_frequency"],ref["raw_severity"]]))
            # Inspect permanent monthly publication, including any linked raw-score files.
            pointer=active/"output/latest.json"
            evidence={"files":[],"receipt":None,"score_files":{}}
            if pointer.is_file():
                entry=json.loads(pointer.read_text(encoding="utf-8"))["months"].get("202611")
                if entry:
                    record_file=active/entry["record"]
                    evidence["receipt"]=json.loads(record_file.read_text(encoding="utf-8"))
                    for saved in sorted(record_file.parent.rglob("*")):
                        if not saved.is_file():continue
                        name=saved.relative_to(record_file.parent).as_posix()
                        evidence["files"].append(name)
                        if saved.name not in {"registry.json","paired.json","facts.json","result.json"}:
                            if saved.suffix==".csv":evidence["score_files"][name]=read_csv(saved)
                            elif saved.suffix==".json":evidence["score_files"][name]=json.loads(saved.read_text(encoding="utf-8"))
                    receipt=evidence["receipt"]
                    saved_rows=evidence["score_files"].get(receipt.get("scoresFile"),[])
                    keys=sources[cid]
                    score_match=(isinstance(saved_rows,list) and len(saved_rows)==1
                        and matches_number(saved_rows[0].get("policy_id"),keys["policy_id"])
                        and saved_rows[0].get("term_id")==keys["term_id"]
                        and matches_number(saved_rows[0].get("raw_frequency",saved_rows[0].get("frequency_score")),ref["raw_frequency"])
                        and matches_number(saved_rows[0].get("raw_severity",saved_rows[0].get("severity_score")),ref["raw_severity"]))
                    # Some versions also persist the comparison basis and each normalized denominator beside the raw score.
                    if saved_rows and "frequency_kind" in saved_rows[0]:
                        evidence["normalized_row_match"]=(saved_rows[0]["frequency_kind"]==keys["frequency_kind"]
                            and all(matches_number(saved_rows[0][k] or None,ref[k])
                                    for k in ("expected_claims","conditional_expected_loss","expected_loss")))
                        score_match=score_match and evidence["normalized_row_match"]
                    evidence["raw_scores_match"]=bool(score_match)
                    evidence["score_hash_matches"]=bool(score_match and
                        sha(record_file.parent/receipt["scoresFile"])==receipt.get("scoresSha256"))
                    active.rename(archive)
                    before=tree(archive)
                    refresh()
                    past=screen("history","202611")
                    result["edges"][-1]["history"]={"actual":past,"matches_current":past["metrics"]==ui["metrics"],
                        "matches_reference":past["metrics"]==expected,"published_bytes_unchanged":tree(archive)==before}
                    archive.rename(active)
            result["edges"][-1]["disk"]=evidence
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
        scenario=result["asynchronous"]
        scenario["checks"]=async_checks(scenario["actual"],scenario["october"],scenario["expected"])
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
    data_gaps=[v["case"] for v in result["edges"] if not all(c["pass"] for c in v["data_checks"].values())]
    history_gaps=[v["case"] for v in result["edges"] if not v.get("history",{}).get("matches_reference")
                  or not v.get("history",{}).get("published_bytes_unchanged")]
    raw_gaps=[v["case"] for v in result["edges"] if not v["disk"].get("raw_scores_match")
              or not v["disk"].get("score_hash_matches")]
    print(f"Data records: {len(cases)-len(data_gaps)}/{len(cases)}; history: {len(cases)-len(history_gaps)}/{len(cases)}; "
          f"persisted R scores: {len(cases)-len(raw_gaps)}/{len(cases)}; component months: {result['asynchronous']['checks']}.")
    return bool(diff or data_gaps or history_gaps or raw_gaps or not all(result["asynchronous"]["checks"].values()))

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip",type=Path)
    hashes=parser.add_mutually_exclusive_group()
    hashes.add_argument("--data-sha256")
    hashes.add_argument("--candidate-sha256")
    parser.add_argument("--rscript",type=Path)
    parser.add_argument("--node",type=Path)
    parser.add_argument("--out",type=Path,required=True)
    sys.exit(2 if main(parser.parse_args()) else 0)
