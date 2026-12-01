"""Validate a monitoring release and build its read-only dashboard JSON (Python 3.9+)."""
import argparse
import calendar
import csv
import json
import os
import re
import sys
import tempfile
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MEASURES = ("exposure", "predicted_claims", "actual_claims", "predicted_loss",
            "predicted_loss_on_actual_claims", "actual_loss")
METRICS = ("frequency", "severity", "loss")
REGISTRY = ("version_id", "model_id", "version", "portfolio_id", "component", "build_date",
            "training_start", "training_end", "next_review_date", "effective_from", "effective_to")
STATUS_RANK = {"healthy": 0, "insufficient_data": 1, "watch": 2, "action_needed": 3}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def identifier(value):
    check(isinstance(value, str) and re.fullmatch(r"[a-z0-9][a-z0-9-]*", value), f"Invalid ID: {value!r}")
    return value


def unique_fields(pairs):
    result = {}
    for key, value in pairs:
        check(key not in result, f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_fields, parse_float=Decimal)


def read_csv(path, columns, optional=()):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        check(sorted(reader.fieldnames or []) == sorted(columns), f"{path}: expected {', '.join(columns)}")
        rows = list(reader)
    for line, row in enumerate(rows, 2):
        check(None not in row and all(v is not None and v.strip() == v and (v or k in optional)
              for k, v in row.items()), f"{path}:{line}: incomplete row or extra whitespace")
    return rows


def number(value):
    result = Decimal(str(value))
    check(result.is_finite() and result >= 0, f"Expected a non-negative finite number, got {value}")
    return result


def parse_date(value):
    result = date.fromisoformat(value)
    check(result.isoformat() == value, f"Expected YYYY-MM-DD, got {value}")
    return result


def at_development(end, months):
    index = end.year * 12 + end.month - 1 + months
    year, month = index // 12, index % 12 + 1
    return date(year, month, calendar.monthrange(year, month)[1])


def validate_catalog(catalog):
    check(catalog["schema_version"] == 1, "Unsupported catalog version")
    nodes = {identifier(n["id"]): n for n in catalog["nodes"]}
    check(len(nodes) == len(catalog["nodes"]), "Duplicate hierarchy node")
    parents = {n["parent"] for n in nodes.values() if n["parent"] is not None}
    check(set(catalog["portfolios"]) == nodes.keys() - parents, "Every leaf must have one portfolio configuration")
    sectors = {}
    for key, node in nodes.items():
        check(node["name"], f"{key}: missing display name")
        seen = {key}
        while node["parent"] is not None:
            parent = node["parent"]
            check(parent in nodes and parent not in seen, f"{key}: missing parent or hierarchy cycle")
            seen.add(parent)
            node = nodes[parent]
        sectors[key] = node["id"]
    for key, basis in catalog["bases"].items():
        check(basis["cohort"] == "accident quarter" and isinstance(basis["development_months"], int)
              and basis["development_months"] >= 0, f"{key}: unsupported cohort or development age")
        check(all(basis[f] for f in ("currency", "exposure_unit", "claim_basis", "loss_basis")), f"{key}: incomplete basis")
    for key, profile in catalog["threshold_profiles"].items():
        for metric in METRICS:
            band = profile[metric]
            lo, hlo, hhi, hi = (number(band[k]) for k in ("watch_low", "healthy_low", "healthy_high", "watch_high"))
            check(lo <= hlo <= 1 <= hhi <= hi and number(band["min_count"]) >= 0, f"{key}/{metric}: invalid thresholds")
    for key, p in catalog["portfolios"].items():
        identifier(key)
        check(p["state"] in ("planned", "live"), f"{key}: invalid portfolio state")
        if p["state"] == "live":
            check(p["basis_id"] in catalog["bases"] and p["threshold_profile"] in catalog["threshold_profiles"],
                  f"{key}: unknown basis or threshold profile")
            check(p["refresh_cadence"] and p["segment_dimension"] and p["segments"], f"{key}: incomplete configuration")
            for seg, label in p["segments"].items():
                check(identifier(seg) != "all" and label, f"{key}: invalid segment")
    return sectors


def load_registry(catalog, config_dir):
    models = {}
    stable_ids = {}
    labels = set()
    for row in read_csv(config_dir / "model_registry.csv", REGISTRY, optional=("effective_to",)):
        key = identifier(row["version_id"])
        model = identifier(row["model_id"])
        identity = row["portfolio_id"], row["component"]
        check(key not in models and (model, row["version"]) not in labels, f"Duplicate model version: {key}")
        check(identity == stable_ids.setdefault(model, identity), f"{key}: model_id changed portfolio or component")
        check(identity[0] in catalog["portfolios"] and identity[1] in ("frequency", "severity"), f"{key}: invalid model scope")
        start, end, built, review = (parse_date(row[k]) for k in ("training_start", "training_end", "build_date", "next_review_date"))
        check(start <= end <= built < review, f"{key}: invalid training, build or review date")
        effective = parse_date(row["effective_from"])
        check(built <= effective and (not row["effective_to"] or effective <= parse_date(row["effective_to"])),
              f"{key}: invalid effective window")
        models[key] = row
        labels.add((model, row["version"]))
    return models


def read_snapshot(pair, kind, catalog, models, released):
    key = identifier(pair["baseline_snapshot" if kind == "baseline" else "latest_snapshot"])
    folder = ROOT / "snapshots" / pair["set_id"] / key
    meta = read_json(folder / "manifest.json")
    p = catalog["portfolios"][pair["portfolio_id"]]
    expected = {k: pair[k] for k in ("set_id", "frequency_version_id", "severity_version_id")}
    expected.update(snapshot_id=key, kind=kind, basis_id=p["basis_id"])
    check(all(meta[k] == v for k, v in expected.items()), f"{folder}: wrong snapshot, version or measurement basis")
    start, end, valued, extracted = (parse_date(meta[k]) for k in ("period_start", "period_end", "valuation_date", "extracted_on"))
    check(start <= end <= valued <= extracted <= released, f"{folder}: invalid period, valuation, extract or release date")
    check(start.month in (1, 4, 7, 10) and start.day == 1 and end.month in (3, 6, 9, 12)
          and end == at_development(end, 0), f"{folder}: expected complete accident quarters")
    check(valued == at_development(end, catalog["bases"][p["basis_id"]]["development_months"]),
          f"{folder}: valuation does not match development basis")
    built = max(parse_date(models[pair[m + "_version_id"]]["build_date"]) for m in ("frequency", "severity"))
    check(built <= extracted and (kind == "baseline" or built <= start), f"{folder}: scoring or monitoring predates the build")
    if kind == "monitoring":
        for m in ("frequency", "severity"):
            version = models[pair[m + "_version_id"]]
            check(version["effective_from"] <= meta["period_start"] and
                  (not version["effective_to"] or meta["period_end"] <= version["effective_to"]),
                  f"{folder}: monitoring period outside {m} version window")
    check(meta["source_ref"] and set(meta["control_totals"]) == set(MEASURES), f"{folder}: missing source controls")
    segments = {}
    for row in read_csv(folder / "segment_totals.csv", ("segment_id", *MEASURES)):
        seg = row["segment_id"]
        check(seg in p["segments"] and seg not in segments, f"{folder}: duplicate or unknown segment {seg}")
        v = {k: number(row[k]) for k in MEASURES}
        check(v["actual_claims"] == int(v["actual_claims"]), f"{folder}/{seg}: fractional actual claim count")
        check(v["actual_claims"] or (v["actual_loss"] == 0 and v["predicted_loss_on_actual_claims"] == 0),
              f"{folder}/{seg}: observed-claim amounts without claims")
        check(v["predicted_claims"] or v["predicted_loss"] == 0, f"{folder}/{seg}: forecast loss without expected claims")
        check(v["exposure"] or all(n == 0 for n in v.values()), f"{folder}/{seg}: nonempty zero-exposure cell")
        segments[seg] = v
    check(set(segments) == set(p["segments"]), f"{folder}: missing segments")
    totals = {k: sum(row[k] for row in segments.values()) for k in MEASURES}
    check(all(totals[k] == number(meta["control_totals"][k]) for k in MEASURES), f"{folder}: source control mismatch")
    return meta, {**segments, "all": totals}


def ratio(a, b):
    return a / b if b else None


def status(ae, volume, band):
    if ae is None or volume < band["min_count"]:
        return "insufficient_data"
    if band["healthy_low"] <= ae <= band["healthy_high"]:
        return "healthy"
    if band["watch_low"] <= ae <= band["watch_high"]:
        return "watch"
    return "action_needed"


def performance(v, profile):
    n, expected, observed = v["actual_claims"], v["predicted_claims"], v["actual_loss"]
    pred_cond = v["predicted_loss_on_actual_claims"]
    result = {**v, "predicted_frequency": ratio(expected, v["exposure"]), "actual_frequency": ratio(n, v["exposure"]),
              "predicted_severity": ratio(pred_cond, n), "actual_severity": ratio(observed, n)}
    for metric, ae, volume in (("frequency", ratio(n, expected), expected),
                               ("severity", ratio(observed, pred_cond), n),
                               ("loss", ratio(observed, v["predicted_loss"]), expected)):
        result[metric + "_ae"] = ae
        result[metric + "_status"] = status(ae, volume, profile[metric])
    return result


def build(release_id):
    release = read_json(ROOT / "releases" / (identifier(release_id) + ".json"))
    check(release["schema_version"] == 1 and release["release_id"] == release_id, "Invalid release ID or version")
    config_dir = ROOT / "config" / identifier(release["config_revision"])
    catalog = read_json(config_dir / "catalog.json")
    sectors = validate_catalog(catalog)
    models = load_registry(catalog, config_dir)
    released = parse_date(release["released_on"])
    snapshots, slices, summaries = [], [], []
    primary = Counter()
    signals = defaultdict(list)
    dates = defaultdict(list)
    seen = set()
    actuals = {}
    for pair in release["model_sets"]:
        key, portfolio = identifier(pair["set_id"]), pair["portfolio_id"]
        p = catalog["portfolios"][portfolio]
        check(key not in seen and p["state"] == "live" and pair["role"] in ("primary", "challenger"), f"{key}: invalid set or role")
        seen.add(key)
        for m in ("frequency", "severity"):
            version = models[pair[m + "_version_id"]]
            check(version["portfolio_id"] == portfolio and version["component"] == m, f"{key}: incompatible {m} version")
        baseline_end = None
        for kind in ("baseline", "monitoring"):
            meta, segments = read_snapshot(pair, kind, catalog, models, released)
            if kind == "baseline":
                baseline_end = meta["period_end"]
            else:
                check(baseline_end < meta["period_start"], f"{key}: baseline overlaps monitoring")
                cohort = (portfolio, meta["basis_id"], meta["period_start"], meta["period_end"], meta["valuation_date"])
                observed = {s: (v["exposure"], v["actual_claims"], v["actual_loss"]) for s, v in segments.items()}
                check(actuals.setdefault(cohort, observed) == observed, f"{key}: actuals differ between parallel scores")
            snapshots.append(meta)
            for seg, values in segments.items():
                metrics = performance(values, catalog["threshold_profiles"][p["threshold_profile"]])
                slices.append(dict(set_id=key, snapshot_id=meta["snapshot_id"], segment_id=seg, **metrics))
                if kind == "monitoring" and seg == "all" and pair["role"] == "primary":
                    primary[portfolio] += 1
                    dates[sectors[portfolio]].append(meta["period_end"])
                    signals[sectors[portfolio]].extend((metrics[m + "_status"], key, m) for m in METRICS)
    for portfolio, p in catalog["portfolios"].items():
        check(primary[portfolio] == (1 if p["state"] == "live" else 0), f"{portfolio}: expected one primary per live portfolio")
    for sector in (n["id"] for n in catalog["nodes"] if n["parent"] is None):
        entries = [p for k, p in catalog["portfolios"].items() if sectors[k] == sector]
        events = signals[sector]
        worst = max((s for s, _, _ in events), key=STATUS_RANK.get, default="planned")
        summaries.append(dict(sector_id=sector, status=worst, live_portfolios=sum(p["state"] == "live" for p in entries),
                              planned_portfolios=sum(p["state"] == "planned" for p in entries),
                              oldest_period_end=min(dates[sector], default=None), newest_period_end=max(dates[sector], default=None),
                              drivers=[dict(set_id=k, metric=m) for s, k, m in events if s == worst],
                              unassessed_metrics=sum(s == "insufficient_data" for s, _, _ in events)))
    return {**release, "catalog": catalog, "model_registry": list(models.values()), "snapshots": snapshots,
            "model_performance_slices": slices, "sector_summary": summaries}


def publish_local(path, data):
    # An existing release is immutable. A same-content retry is safe.
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        name = tmp.name
    try:
        Path(name).write_bytes(data)
        try:
            os.link(name, path)
        except FileExistsError:
            check(path.read_bytes() == data, f"{path}: existing release differs. Use a new release ID.")
    finally:
        os.unlink(name)


def json_number(value):
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    raise TypeError(f"Unsupported value: {value!r}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release_id")
    parser.add_argument("--out", type=Path, default=ROOT / "published", help="Local output root")
    args = parser.parse_args()
    try:
        bundle = build(args.release_id)
        data = json.dumps(bundle, default=json_number, allow_nan=False, ensure_ascii=False, indent=2) + "\n"
        target = args.out / args.release_id / "dashboard.json"
        publish_local(target, data.encode())
        print(f"Validated {len(bundle['model_performance_slices'])} slices. Wrote {target}")
    except (KeyError, ValueError, OSError, InvalidOperation, TypeError) as exc:
        sys.exit(f"Release rejected: {exc}")
