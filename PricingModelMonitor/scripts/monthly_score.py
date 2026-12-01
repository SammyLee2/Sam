"""Score and reconcile a single cumulative SAS valuation for one review version."""
import bisect
import csv
import hashlib
import json
import math
import os
import re
import subprocess
from collections import defaultdict
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd
from monthly_basis import METRICS, amounts, decision, total

SCRIPTS = Path(__file__).resolve().parent
PERIOD = re.compile(r"[0-9]{4}(?:0[1-9]|1[0-2])")
ROLES = ("frequency", "severity")
CELL_FIELDS = ["freq_model","sev_model","quarter","freq_decile","sev_decile","exposure","claims",
               "expected_claims","actual_loss","conditional_expected_loss","expected_loss"]
FACT_FIELDS = ["modelId","quarter","bucket","weight","actual","expected"]


def checked(value, message):
    if not value:
        raise ValueError(message)


def file_under(base, name, *, exists=True):
    checked(isinstance(name, str) and name and not Path(name).is_absolute() and
            not re.match(r"^[A-Za-z]:|^[/\\]", name), f"Expected relative path: {name}")
    path = (base / name).resolve()
    checked(base.resolve() in path.parents, f"Path outside product folder: {name}")
    if exists:
        checked(path.is_file(), f"Missing file: {name}")
    return path


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def quarter(month):
    return f"{month[:4]}-Q{(int(month[4:])-1)//3+1}"


def table(path, header, rows):
    with path.open("w", encoding="utf-8", newline="") as out:
        w = csv.writer(out)
        w.writerow(header)
        w.writerows(rows)


def run_model(folder, model, frame, exe, work):
    cols = model["columns"]
    checked(model["inverse"] in ("identity","exp","model_linkinv"), "Unknown prediction scale/inverse")
    opts = {k:model[k] for k in ("predictType","inverse","unit")}
    opts["adapter"] = str(file_under(folder, model["adapter"])) if model.get("adapter") else ""
    opts["library"] = str(file_under(folder, model["library"], exists=False)) if model.get("library") else ""
    table(work/"options.csv", ["name","value"], opts.items())
    table(work/"columns.csv", ["name","type"], ((k,v["type"]) for k,v in cols.items()))
    table(work/"levels.csv", ["name","value"], ((k,v) for k,s in cols.items() for v in s.get("levels",[])))
    table(work/"packages.csv", ["name","version"], model["packages"].items())
    variables = pd.DataFrame(index=frame.index)
    for k, spec in cols.items():
        source = spec.get("source")
        checked(bool(source) != ("constant" in spec), f"{k}: require one source or constant")
        if source:
            checked(source in frame, f"Missing SAS column {source} for {k}")
            x = frame[source]
            num = spec["type"] in ("integer","numeric")
            checked(pd.api.types.is_numeric_dtype(x) == num or spec["type"] == "date",
                    f"{source}: SAS type {x.dtype}, expected {spec['type']}")
            variables[k] = x
        else:
            variables[k] = spec["constant"]
    variables.to_csv(work/"input.csv", index=False, date_format="%Y-%m-%d")
    env = dict(os.environ)
    if os.name == "nt":
        env["R_HOME"] = str(exe.parents[2])
        env["PATH"] = str(exe.parent) + os.pathsep + env.get("PATH","")
    r = subprocess.run([str(exe),"--vanilla",str(SCRIPTS/"score_model.R"),str(work),
                        str(file_under(folder,model["rds"])),str(work/"input.csv"),str(work/"out")],
                       cwd=work,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    checked(r.returncode == 0, r.stdout.decode("utf-8",errors="replace").strip())
    return [float(i) for i in (work/"out").read_text().splitlines()]


class ActualsPending(ValueError):
    """The observed claims or loss have not been delivered for this month."""


def mapped(frame, names, key):
    col = names.get(key)
    if key in ("claims", "loss") and (col not in frame or frame[col].isna().any()):
        raise ActualsPending(f"Actual {key} not received ({col})")
    checked(col in frame, f"Missing SAS field {col} ({key})")
    series = frame[col]
    checked(not series.isna().any(), f"Missing values in {col} ({key})")
    return series


def build_evaluation(folder, cfg, month, files, sig, exe, scores_file):
    models, mapping = cfg["models"], cfg["actuals"]
    frames, scored = {}, {}
    for role in ROLES:
        if role not in files: continue
        m = models[role]
        path = files[role]
        try:
            frame = pd.read_sas(path, format="sas7bdat", encoding=cfg.get("encoding","utf-8"))
            checked(len(frame)>0, "Empty SAS snapshot")
            keys = m["keys"]
            checked(len(keys)>0 and all(k in frame for k in keys), f"Missing grain columns {keys}")
            checked(not frame[keys].isna().any().any() and not frame.duplicated(keys).any(), f"Missing or duplicate key: {keys}")
            idx = list(frame[keys].itertuples(index=False,name=None))
            for field, expect in (("month",month),("release",cfg["rateReviewVersion"]),("start",cfg["firstMonth"])):
                col = m["identity"][field]
                checked(col in frame and frame[col].astype(str).eq(expect).all(), f"{col}: expected {expect} ({field})")
            with TemporaryDirectory() as temp:
                scores = run_model(folder,m,frame,exe,Path(temp))
            scored[role] = dict(zip(idx,scores,strict=True))
            frames[role] = frame
        except Exception as e:
            raise ValueError(f"{month} / {m['id']} / {path.name}: {e}") from e
    both=all(role in frames for role in ROLES)
    if both:
        checked(scored["frequency"].keys()==scored["severity"].keys(), f"{month}: Frequency / Severity risk keys differ")
    source="frequency" if "frequency" in frames else "severity"
    actual=frames[source]
    order=scored[source]
    dates=set(mapped(actual,mapping,"valuationDate").astype(str))
    checked(len(dates)==1,"Mixed loss valuation dates")
    valuation=date.fromisoformat(dates.pop()).isoformat()
    if both and mapping["valuationDate"] in frames["severity"]:
        checked(set(frames["severity"][mapping["valuationDate"]].astype(str))=={valuation},"Component loss valuation dates differ")
    cuts = [models[r]["cuts"] for r in ROLES]
    for c in cuts:
        checked(len(c)==9 and all(math.isfinite(v) and v>0 for v in c) and sorted(set(c))==c, "Invalid frozen decile boundaries")
    checked(models["severity"]["unit"]=="loss_per_claim","Unsupported severity unit")
    cells=defaultdict(lambda:[0.0]*6)
    rowsums=[]; annual_values=[]; comparable_loss=True
    frequency_kinds=[]
    for key,row in zip(order,actual.to_dict("records"),strict=True):
        raw=scored.get("frequency",{}).get(key)
        sev=scored.get("severity",{}).get(key)
        vals,annual,matched,kind=amounts(row,raw,sev,cfg)
        frequency_kinds.append(kind if raw is not None else None)
        rowsums.append(vals);annual_values.append(annual)
        comparable_loss &= matched
        py,n,count,y,conditional,expected=vals
        if all(x is not None for x in vals) and py>0 and both and matched:
            fd,sd=(bisect.bisect_left(c,v)+1 for c,v in zip(cuts,(count/py,sev)))
            cell=cells[fd,sd]
            for i,v in enumerate(vals): cell[i]+=v
    table(scores_file, [*models[source]["keys"], "frequency_score", "frequency_kind", "severity_score",
                        "period_py", "expected_claims", "conditional_expected_loss", "expected_loss"],
          ((*key, scored.get("frequency", {}).get(key), kind, scored.get("severity", {}).get(key),
            values[0], values[2], values[4], values[5])
           for key, kind, values in zip(order, frequency_kinds, rowsums, strict=True)))
    sums=[total(col) for col in zip(*rowsums)]
    checks={}
    for k in METRICS:
        reason=None
        if (k in ROLES and k not in frames) or (k=="pure" and not both): reason="MODEL_MONTH_MISMATCH"
        elif k!="severity" and sums[2] is None: reason="PERIOD_UNMATCHED"
        elif k!="frequency" and not comparable_loss: reason="LOSS_BASIS_HOLD"
        checks[k]=decision(k,month,valuation,sums,reason,cfg["rules"])
        if reason=="MODEL_MONTH_MISMATCH":
            checks[k].update(month=None,lossValuationDate=None,actual=None,expected=None,actualRate=None,expectedRate=None)
    record=dict(month=month,quarter=quarter(month),state="ready",lossValuationDate=valuation,
        totals=dict(zip(CELL_FIELDS[5:],sums)),contracts=len(order),metricResults=checks,
        scoredRoles=list(frames),currency=cfg["currency"],modelVersions={k:v["version"] for k,v in models.items()},
        exposureEvidence={"annualExposure":total(annual_values),"annualSource":cfg.get("basisFields",{}).get("annualExposure"),
                          "periodPY":sums[0],"periodSource":mapping.get("exposure")})
    record["predictionSummary"]=dict(expectedClaims=sums[2],expectedLoss=sums[5],currency=cfg["currency"])
    record["scoresFile"] = scores_file.name
    record["scoreUnits"] = {role: models[role]["unit"] for role in frames}
    record["scoresSha256"] = digest(scores_file)
    ids=[models[r]["id"] for r in ROLES]
    q=quarter(month)
    training=json.loads(file_under(folder,cfg["training"]).read_text(encoding="utf-8"))
    checked(all(row[0]<quarter(cfg["firstMonth"]) for row in training) and training, "Invalid training baseline dates")
    baseline=sorted({row[0] for row in training})
    for k,(a,b) in zip(METRICS,((4,5),(6,7),(6,8))):
        num=sum(row[a] for row in training)
        den=sum(row[b] for row in training)
        checks[k]["training"]=dict(actual=num,expected=den,ae=num/den if den else None)
        if k in ROLES:
            checks[k].update(modelId=models[k]["id"],modelVersion=models[k]["version"])
    record["rules"]=cfg["rules"]
    if not both or not comparable_loss or any(None in v or v[0]==0 for v in rowsums):
        return None,None,None,record
    rows=[ids+row for row in training]+[ids+[q,fd,sd]+v for (fd,sd),v in sorted(cells.items())]
    snap=cfg["id"]+"-"+month+"-"+sig[:16]
    nodes=cfg["nodes"]
    registry=dict(schemaVersion=1,snapshotId=snap,factFile="facts.json",pairedFile="paired.json",
                  valuationDate=valuation,currency=cfg["currency"],source=cfg["source"],basis=cfg["basis"],
                  quarters=[q],rules=cfg["rules"],nodes=nodes,models=[])
    facts=[]
    for role,idx,measures in (("frequency",3,(5,6,7)),("severity",4,(6,8,9))):
        m=models[role]
        registry["models"].append(dict(id=m["id"],node=cfg["coverageId"],kind=role,release=m["version"],
          buildDate=m["buildDate"],effective=quarter(cfg["firstMonth"]),through=quarter(cfg["lastMonth"]),
          baseline=baseline,scoreUpperBounds=m["cuts"],scoreUnit=m["unit"]))
        for t in baseline+[q]:
            for d in range(1,11):
                selected=[r for r in rows if r[2]==t and r[idx]==d]
                facts.append([m["id"],t,d]+[sum(r[j] for r in selected) for j in measures])
    paired=dict(schemaVersion=1,snapshotId=snap,columns=CELL_FIELDS,rows=rows)
    fact=dict(schemaVersion=1,snapshotId=snap,columns=FACT_FIELDS,rows=facts)
    return registry,fact,paired,record
