"""Monthly score units, evidence and metric-level publication decisions."""
import math

import pandas as pd

METRICS = ("frequency","severity","pure")
REASONS = {
    "PERIOD_UNMATCHED":"Comparable earned exposure or a supported scoring-window adjustment is unavailable.",
    "LOSS_BASIS_HOLD":"Observed and expected loss bases are not comparable.",
    "ACTUAL_MISSING":"The observed claims or losses required for this measure have not arrived.",
    "NO_DENOMINATOR":"The expected denominator is zero.",
    "MODEL_MONTH_MISMATCH":"Frequency and severity have no common prediction for this evaluation month.",
    "LOW_VOLUME":"Claim volume is below the configured credibility minimum.",
    "WATCH":"A/E deviation reached the watch threshold.",
    "ACTION":"A/E deviation reached the action threshold.",
    "HEALTHY":"A/E deviation is within the configured thresholds."
}


def numeric(v, name):
    if v is None or pd.isna(v):
        return None
    if isinstance(v,str) or not math.isfinite(v) or v<0:
        raise ValueError(f"{name}: expected a finite nonnegative numeric SAS field")
    return float(v)


def mapped(row, fields, key):
    column=fields.get(key)
    return row.get(column) if column else None


def flag(row,fields,key):
    if key not in fields:  # Legacy registration declares period-aligned inputs as part of its unit.
        return True
    v=mapped(row,fields,key)
    if v is None or pd.isna(v): return False
    if v in (1,True,"TRUE","true"): return True
    if v in (0,False,"FALSE","false"): return False
    raise ValueError(f"{fields[key]}: expected 0/1 or TRUE/FALSE")


def mult(x,y):
    return None if x is None or y is None else x*y


def div(x,y):
    return x/y if x is not None and y is not None and y>0 else None


def total(xs):
    return None if any(x is None for x in xs) else math.fsum(xs)


def amounts(row,raw,sev,cfg):
    mapping=cfg["actuals"]
    fields=cfg.get("basisFields",{})
    py,n,loss=[numeric(mapped(row,mapping,k),mapping.get(k,k)) for k in ("exposure","claims","loss")]
    if n is not None and (not n.is_integer() or (n==0 and loss not in (None,0))):
        raise ValueError("Expected integer claims and loss consistent with the claim count")
    annual=numeric(mapped(row,fields,"annualExposure"),"annualExposure")
    unit=cfg["models"]["frequency"]["unit"]
    kind=mapped(row,fields,"frequencyKind") if "frequencyKind" in fields else {
        "claims_per_py":"annual_rate","claims_for_exposure":"asof_count","contract_count":"contract_count","asof_count":"asof_count"
    }.get(unit)
    matched=flag(row,fields,"periodMatch")
    if kind=="annual_rate" and unit=="claims_per_py":
        count=mult(raw,py) if matched else None
    elif kind in ("asof_count","contract_count") and unit in ("claims_for_exposure","contract_count","asof_count"):
        share=numeric(mapped(row,fields,"windowFraction"),"windowFraction")
        if share is not None and share>1: raise ValueError("windowFraction must be in [0,1]")
        count=raw if matched else mult(raw,share) if kind=="contract_count" else None
    elif raw is None:
        count=None
    else:
        raise ValueError(f"Unknown or conflicting frequency_kind={kind!r}, registered unit={unit!r}")
    return [py,n,count,loss,mult(n,sev),mult(count,sev)],annual,flag(row,fields,"severityMatch"),kind


def decision(kind,month,valuation,values,reason,rules):
    py,claims,count,loss,conditional,expected=values
    actual,den,weight=(claims,count,py) if kind=="frequency" else (loss,conditional,claims) if kind=="severity" else (loss,expected,py)
    ratio=div(actual,den)
    if not reason:
        if actual is None or den is None: reason="ACTUAL_MISSING"
        elif den==0: reason="NO_DENOMINATOR"
        elif ((kind!="severity" and count<rules["minExpectedClaims"]) or
              (kind!="frequency" and (claims is None or claims<rules["minSeverityClaims"]))): reason="LOW_VOLUME"
        else:
            gap=abs(ratio-1)+1e-12
            reason="ACTION" if gap>=rules["actionDeviation"] else "WATCH" if gap>=rules["watchDeviation"] else "HEALTHY"
    scale=100 if kind=="frequency" else 1
    return dict(month=month,lossValuationDate=valuation,state=reason,reason=REASONS[reason],
                actual=actual,expected=den,actualRate=div(mult(scale,actual),weight),
                expectedRate=div(mult(scale,den),weight),ae=ratio if reason in ("LOW_VOLUME","HEALTHY","WATCH","ACTION") else None)
