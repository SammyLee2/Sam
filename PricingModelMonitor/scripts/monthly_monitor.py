"""Discover active rate reviews, stage independent month results and open the offline portfolio."""
import argparse
import csv
import hashlib
import html
import json
import math
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from datetime import datetime, timezone
# Embedded Python has a fixed ._pth. Resolve helpers beside this entry point, including relocated tests.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from monthly_score import ActualsPending, PERIOD, ROLES, build_evaluation, checked, digest, file_under
from portfolio_catalog import saved_product
from start_monitor import ROOT, STATE, atomic_bytes, read, refresh_lock, show


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",",":"))+"\n").encode("utf-8")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def save(path, data):
    if not path.exists() or data != path.read_bytes():
        atomic_bytes(path, data)


def external(cmd):
    proc=subprocess.run([str(a) for a in cmd],stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    checked(proc.returncode==0, proc.stdout.decode("utf-8",errors="replace"))


def public_meta(cfg):
    meta={k:cfg[k] for k in ("id","product","rateReviewVersion","coverageId")}
    checked(all(isinstance(v,str) and v.strip() for v in meta.values()) and
            re.fullmatch(r"[A-Za-z0-9_.-]+",meta["id"]), "Invalid product.json registration")
    return meta


def discover(folder,spec):
    # Literal filename pattern with a single {YYYYMM}, scoped to a configured folder.
    template=spec["pattern"]
    checked(template.count("{YYYYMM}")==1 and Path(template).name==template, f"Invalid filename pattern: {template}")
    match=re.compile(re.escape(template).replace(re.escape("{YYYYMM}"),r"([0-9]{6})"))
    directory=file_under(folder,spec["folder"],exists=False)
    checked(directory.is_dir(),f"Missing input folder: {directory}")
    result={}
    for file in sorted(directory.iterdir()):
        m=match.fullmatch(file.name)
        if m:
            checked(file.is_file() and PERIOD.fullmatch(m[1]), f"Invalid valuation filename: {file}")
            result[m[1]]=file_under(folder,str(file.relative_to(folder)))
    return result


def validate_book(book,node,temp):
    p=temp/"catalog.json"
    p.write_bytes(encoded(book))
    external([node,ROOT/"scripts/check_monthly.mjs",p])
    return p


def render(book,node,temp):
    p=validate_book(book,node,temp)
    target=temp/"page.html"
    external([sys.executable,"-X","utf8",ROOT/"scripts/package_offline.py",target,"--data",ROOT/"dist/data","--catalog",p])
    return target.read_bytes()


def reconcile(path,month,record):
    with path.open(encoding="utf-8-sig",newline="") as f:
        rows=list(csv.DictReader(f))
    checked(len(rows)==1 and rows[0]["month"]==month, f"{path}: control month / row count differs")
    for name,value in record["totals"].items():
        if value is None:
            continue  # No comparable measure to reconcile. Null is retained in the receipt.
        ref=float(rows[0][name])
        checked(math.isfinite(ref) and math.isclose(value,ref,rel_tol=1e-10,abs_tol=1e-7),
                f"{path.name}: {name} computed={value:.12g}, control={ref:.12g}")


class MonthRunError(ValueError):
    def __init__(self, month, state, message):
        super().__init__(message)
        self.month, self.state = month, state


def refresh_product(folder,cfg,previous,exe,node,temp):
    meta=public_meta(cfg)
    if previous:
        checked(previous["product"]==meta, "Registration identity changed; use a fresh product folder for another review")
    existing=previous["months"] if previous else {}
    if cfg.get("planned"):
        checked(not existing, "Active results present in planned folder")
        return {"product":meta,"months":{}},0
    first,last=cfg["firstMonth"],cfg["lastMonth"]
    checked(PERIOD.fullmatch(first) and PERIOD.fullmatch(last) and first<=last,"Invalid review window")
    components=cfg["models"]
    for role in ROLES:
        checked(components[role]["id"].startswith(meta["coverageId"]+"-"),"Model ID must begin with coverageId-")
    registered=[cfg, digest(file_under(folder,cfg["training"]))]
    for m in components.values():
        for key in ("rds","adapter"):
            if m.get(key): registered.append(digest(file_under(folder,m[key])))
    reg_hash=sha(encoded(registered))
    checked(not existing or previous.get("registrationHash")==reg_hash,
            "Model/registration changed under an evaluated review ID. Restore registration or start a new review folder.")
    sources={r:discover(folder,components[r]["input"]) for r in ROLES}
    controls=discover(folder,cfg["controls"]) if cfg.get("controls") else {}
    months=sorted(set().union(*(v.keys() for v in sources.values()), controls.keys()))
    updated=dict(existing)
    changed=0
    for month in months:
        try:
            checked(first<=month<=last,f"Outside review window {first}..{last}")
            files={r:sources[r][month] for r in ROLES if month in sources[r]}
            checked(files,"Control arrived without any SAS input")
            if month in existing:
                old=read(file_under(folder,existing[month]["record"]))
                checked(set(old.get("scoredRoles",ROLES))<=set(files),"A previously scored component input is missing")
            # A single-component arrival can show the most recent available other component.
            # Include its receipt in the signature so late historical corrections propagate.
            fallback={}
            latest_common=None
            for role in set(ROLES)-files.keys():
                for past in sorted((m for m in updated if m<month), reverse=True):
                    ref=updated[past]
                    prior=read(file_under(folder,ref["record"]))
                    if role in prior.get("scoredRoles",ROLES) and role in prior.get("metricResults",{}):
                        fallback[role]=(ref["signature"],prior["metricResults"][role])
                        break
            if fallback:
                for past in sorted((m for m in updated if m < month), reverse=True):
                    prior=read(file_under(folder,updated[past]["record"]))
                    if set(prior.get("scoredRoles",ROLES)) == set(ROLES):
                        latest_common={"month":past,"pureAE":prior.get("metricResults",{}).get("pure",{}).get("ae")}
                        break
            if cfg.get("controls"):
                checked(month in controls, f"Missing control: {cfg['controls']['pattern']}")
                files["control"]=controls[month]
            fingerprints={k:[str(p.relative_to(folder).as_posix()),digest(p)] for k,p in files.items()}
            signature=sha(encoded(["monthly-basis-v3",reg_hash,month,fingerprints,fallback,latest_common]))
            if updated.get(month,{}).get("signature")==signature: continue
            scores_file = temp / "scores.csv"
            reg,fact,pair,record=build_evaluation(folder,cfg,month,files,signature,exe,scores_file)
            if "control" in files: reconcile(files["control"],month,record)
            record["controlStatus"]="external_reconciled" if "control" in files else "not_configured"
            now=datetime.now(timezone.utc).isoformat(timespec="seconds")
            for role,metric in record["metricResults"].items():
                metric["lastSuccessfulAt"]=now if metric["month"] else None
            for role,(_,metric) in fallback.items():
                record["metricResults"][role]=metric
            if latest_common:
                record["latestCommon"]=latest_common
            checked(all(digest(p)==fingerprints[k][1] for k,p in files.items()), "Source changed while scoring; retry")
            dest=folder/"evaluations"/month/signature
            published_scores = dest / scores_file.name
            if published_scores.exists():
                checked(digest(published_scores) == record["scoresSha256"], "Different R scores under an existing signature")
            else:
                save(published_scores, scores_file.read_bytes())
            if reg is not None:
                for n,obj in (("registry.json",reg),(reg["factFile"],fact),(reg["pairedFile"],pair)):
                    save(dest/n,encoded(obj))
                record["registry"]=(dest/"registry.json").relative_to(folder).as_posix()
            record.update(lastSuccessfulAt=now,signature=signature,inputs=fingerprints)
            # An input correction can later revert to a previously published signature.
            # Reuse its original successful timestamp and immutable receipt.
            if not (dest/"result.json").exists():
                save(dest/"result.json",encoded(record))
            updated[month]={"signature":signature,"record":(dest/"result.json").relative_to(folder).as_posix()}
            changed+=1
        except Exception as e:
            names=", ".join(str(s[month]) for s in [*sources.values(),controls] if month in s)
            raise MonthRunError(month, "actuals_missing" if isinstance(e,ActualsPending) else "prediction_failed", f"{month} [{names}]: {e}") from e
    return dict(product=meta,registrationHash=reg_hash,months=updated),changed


def run(args):
    cfg=read(ROOT/"config/monitor.json")
    base=file_under(ROOT,cfg["portfolioRoot"],exists=False)
    checked(base.is_dir(),f"Missing portfolio folder: {base}")
    exe=Path(args.rscript).resolve() if args.rscript else file_under(ROOT,cfg["rscript"],exists=False)
    node=Path(args.node).resolve() if args.node else ROOT/"runtime/node/node.exe"
    checked(node.is_file(),f"Missing Node runtime: {node}")
    catalog={"schemaVersion":1,"current":[],"history":[]}
    ids=set()
    # Archive discovery only opens output/latest.json and immutable published results.
    for path in sorted((base/"History").glob("*/output/latest.json")):
        prior=read(path)
        p=saved_product(path.parent.parent,prior)
        checked(p["id"] not in ids, f"Duplicate archived ID {p['id']}")
        ids.add(p["id"]);catalog["history"].append(p)
    errors=[]
    active=[f for f in sorted(base.glob("*/product.json")) if f.parent.name!="History"]
    with tempfile.TemporaryDirectory(dir=STATE) as td:
        temp=Path(td)
        for f in active:
            folder=f.parent
            pointer=folder/"output/latest.json"
            prior=read(pointer) if pointer.is_file() else None
            try:
                registration=read(f)
                meta=public_meta(registration)
                checked(meta["id"] not in ids,f"Duplicate active/archive review ID {meta['id']}")
                ids.add(meta["id"])
                proposal,n=refresh_product(folder,registration,prior,exe,node,temp)
                public=saved_product(folder,proposal)
                if prior is None or {k:v for k,v in prior.items() if k!="page"}!=proposal:
                    frozen={"schemaVersion":1,"current":[],"history":[public]}
                    page=render(frozen,node,temp).replace(b'const embeddedAssets=',b"if(!location.hash)location.hash='/history';\nconst embeddedAssets=",1)
                    dest=folder/"output/pages"/(sha(page)[:24]+".html")
                    save(dest,page)
                    proposal["page"]=dest.relative_to(folder).as_posix()
                    save(pointer,encoded(proposal))
                catalog["current"].append(public)
                print(f"{folder.name} / {meta['id']}: {n} scored, {len(public['evaluations'])} saved",flush=True)
            except Exception as e:
                errors.append(f"{folder.name} ({f}): {e}")
                if prior or isinstance(e,MonthRunError):
                    public=saved_product(folder,prior) if prior else {**meta,"evaluations":[]}
                    public["lastAttempt"]={"month":getattr(e,"month",None),"state":getattr(e,"state","prediction_failed"),"reason":str(e)}
                    catalog["current"].append(public)
        target=STATE/"Monthly_Monitor.html"
        page=render(catalog,node,temp)
        save(target,page)
    if errors: raise ValueError("\n\n".join(errors))
    return target


def main(args):
    try:
        with refresh_lock(): page=run(args)
    except Exception as exc:
        message=str(exc)
        print(message,file=sys.stderr)
        save(STATE/"monthly-error.txt",message.encode("utf-8"))
        page=STATE/"monthly-failed.html"
        link='<p><a href="Monthly_Monitor.html">마지막 정상 평가 열기</a></p>' if (STATE/"Monthly_Monitor.html").is_file() else ""
        save(page,('<!doctype html><meta charset=utf-8><title>월별 갱신 실패</title><h1>월별 갱신 실패</h1>'+link+
                   '<pre style="white-space:pre-wrap">'+html.escape(message)+'</pre>').encode("utf-8"))
        if not args.no_open: show(page)
        return 1
    if not args.no_open: show(page)
    return 0


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--no-open",action="store_true")
    cli.add_argument("--rscript")
    cli.add_argument("--node")
    sys.exit(main(cli.parse_args()))
