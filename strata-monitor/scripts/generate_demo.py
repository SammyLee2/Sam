"""Rebuild the synthetic snapshot. Run from any directory with Python 3."""
from pathlib import Path
import json
import random
from import_sas_detail import COLUMNS

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "dist" / "data"
OUT.mkdir(parents=True, exist_ok=True)
rng = random.Random(3219)
baseline = [f"{year}-Q{q}" for year in (2023, 2024) for q in range(1, 5)]
quarters = [f"{year}-Q{q}" for year in (2025, 2026) for q in range(1, 5) if (year, q) <= (2026, 3)]
nodes = [
    ("liability", None, "Liability", "shield", "Active"),
    ("gl", "liability", "General Liability", "layers", "Active"),
    ("stl", "gl", "SCL", "layers", "Active"),
    ("ppl", "gl", "PPL", "layers", "Active"),
    ("employer", "gl", "Employer Risk", "layers", "Active"),
    ("cmv", None, "Commercial Motor Vehicle", "truck", "Planned"),
    ("fleet", "cmv", "Fleet", "truck", "Planned"),
    ("non-fleet", "cmv", "Non-Fleet", "truck", "Planned"),
    ("property", None, "Property", "building", "Planned"),
    ("commercial-property", "property", "Commercial Property", "building", "Planned"),
]
config = {
    "schemaVersion": 1, "snapshotId": "illustrative-2026-Q3-v1",
    "factFile": "observations.json", "pairedFile": "paired.json", "valuationDate": "2026-09-30",
    "currency": "NZD", "source": "Synthetic data", "quarters": quarters,
    "basis": "Accident quarter, illustrative ultimate claim counts and trended ultimate loss on a common cost basis. Severity is conditional on the observed claim count.",
    "rules": {"watchDeviation": .05, "actionDeviation": .15, "watchPSI": .10, "actionPSI": .25,
              "minExpectedClaims": 50, "minSeverityClaims": 50, "psiSmoothing": .5},
    "nodes": [dict(id=i, parent=p, name=n, icon=icon, state=s) for i,p,n,icon,s in nodes],
    "models": []
}
# Frequencies are claims per policy-year. Severity is NZD per claim.
bases = {"stl": (.046, 21500, 8000), "ppl": (.058, 28700, 6500), "employer": (.033, 18300, 4500)}
paths = {
    "stl": ([.98, 1.01, .99, 1.02, 1.04, 1.02, 1.03], [1.01, 1.04, 1.02, 1.08, 1.12, 1.15, 1.19]),
    "ppl": ([.99, 1.02, 1.01, 1.03, 1.06, 1.05, 1.08], [1.02, 1.04, 1.01, 1.05, 1.07, 1.06, 1.09]),
    "employer": ([1.02, 1.01, .98, 1.0, 1.01, .99, 1.01], [.99, 1.03, 1.01, 1.02, .98, 1.02, 1.01])
}
rows = []
paired = []
for line,(freq,sev,volume) in bases.items():
    for kind in ("frequency","severity"):
        base = freq if kind == "frequency" else sev
        model_id = f"{line}-{kind}-2025"
        config["models"].append({
            "id":model_id,"node":line,"kind":kind,"release":"2025.1","effective":"2025-Q1","through":"2026-Q4",
            "baseline":baseline, "scoreUpperBounds":[round(base * (.55 + i * .10), 6) for i in range(9)],
            "scoreUnit":"claims per policy-year" if kind == "frequency" else "NZD per claim"
        })
    for period in baseline + quarters:
        is_training = period in baseline
        t = (baseline if is_training else quarters).index(period)
        fr, sr = [1.0,1.0] if is_training else [p[t] for p in paths[line]]
        for d in range(10):
            mix = 1 if is_training else 1 + (d-4.5)*(.035 if line != "ppl" else .115) * (t+1)/7
            exposure = round(volume * (1 + .025*t) * (.9 if is_training else 1) * mix / 10, 2)
            score_f = freq * (.50 + d*.10)
            expected_count = round(exposure * score_f, 5)
            actual_count = round(expected_count * fr * (1+rng.uniform(-.045,.045)))
            # Columns hold additive totals at the stated model/bucket grain.
            rows.append([f"{line}-frequency-2025",period,d+1,exposure,actual_count,expected_count])
            # Independent severity scoring: reverse frequency score order in this
            # synthetic example. This keeps the two model populations reconciled.
            sd = 9-d
            severity_score = sev * (.50 + sd*.10)
            expected_loss = round(actual_count * severity_score,2)
            actual_loss = round(expected_loss * sr * (1+rng.uniform(-.04,.04)),2)
            rows.append([f"{line}-severity-2025",period,sd+1,actual_count,actual_loss,expected_loss])
            # Keep both frozen rankings on the same exposure. The conditional
            # severity denominator differs from the full-exposure loss forecast.
            paired.append([f"{line}-frequency-2025", f"{line}-severity-2025", period,
                           d+1, sd+1, exposure, actual_count, expected_count, actual_loss,
                           expected_loss, round(expected_count * severity_score, 2)])
(OUT / "paired.json").write_text(json.dumps({
    "schemaVersion": 1, "snapshotId": config["snapshotId"], "columns": COLUMNS, "rows": paired
}, separators=(",", ":")) + "\n")
(OUT / "registry.json").write_text(json.dumps(config,indent=2)+"\n")
facts = {"schemaVersion":1,"snapshotId":config["snapshotId"],"columns":["modelId","quarter","bucket","weight","actual","expected"],"rows":rows}
(OUT / "observations.json").write_text(json.dumps(facts,separators=(",",":"))+"\n")
print(f"Generated {len(config['models'])} model versions and {len(rows)} bucket observations.")
