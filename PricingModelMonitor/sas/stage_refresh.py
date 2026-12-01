"""Stage a reconciled SAS snapshot for the existing Strata website."""
import argparse
import errno
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from sas_columns import columns, read_mapping

KEY = ("freq_model", "sev_model", "quarter")
MEASURES = ("exposure", "claims", "expected_claims", "actual_loss",
            "conditional_expected_loss", "expected_loss")
# Absolute reconciliation limits in the units of the source measures.
LIMITS = (Decimal("0.000001"), Decimal(0), Decimal("0.000001"),
          Decimal("0.01"), Decimal("0.01"), Decimal("0.01"))


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def numeric(value):
    n = Decimal(str(value))
    if not n.is_finite() or n < 0:
        raise ValueError(f"Invalid control amount {value!r}")
    return n


def reconcile(paired, controls, registry, encoding, aliases=None):
    import pandas as pd

    expected_columns = (*KEY, "freq_decile", "sev_decile", *MEASURES)
    if tuple(paired["columns"]) != expected_columns:
        raise ValueError("Unexpected paired file schema")
    totals = defaultdict(lambda: [Decimal(0) for _ in MEASURES])
    for row in paired["rows"]:
        t = totals[tuple(row[:3])]
        for i, amount in enumerate(row[5:]):
            t[i] += numeric(amount)

    frame = pd.read_sas(controls, format="sas7bdat", encoding=encoding)
    needed = ["snapshot_id", "valuation_date", *KEY, *MEASURES]
    frame = columns(frame, needed, aliases, str(controls))
    seen = set()
    for snapshot, valued, freq, sev, quarter, *amounts in frame[needed].itertuples(index=False, name=None):
        key = tuple(str(x).strip() for x in (freq, sev, quarter))
        if isinstance(valued, datetime):
            valued = valued.date()
        if isinstance(valued, date):
            valued = valued.isoformat()
        if str(snapshot).strip() != registry["snapshotId"] or str(valued).strip() != registry["valuationDate"]:
            raise ValueError(f"{key}: control snapshot ID or valuation date mismatch")
        if key not in totals or key in seen:
            raise ValueError(f"{key}: unexpected or duplicate control row")
        seen.add(key)
        for name, observed, control, tolerance in zip(MEASURES, totals[key], amounts, LIMITS):
            target = numeric(control)
            if abs(observed - target) > tolerance:
                raise ValueError(f"{key} {name}: extract {observed}, control {target}, tolerance {tolerance}")
    if set(totals) != seen:
        raise ValueError(f"Missing control rows for {sorted(set(totals) - seen)}")
    return len(seen)


def install(stage, target):
    try:
        stage.rename(target)
    except OSError as exc:
        if not target.is_dir() or exc.errno not in (errno.EEXIST, errno.ENOTEMPTY, errno.EACCES):
            raise
        if {p.name for p in target.iterdir()} != {p.name for p in stage.iterdir()} or any(
                digest(p) != digest(target / p.name) for p in stage.iterdir()):
            raise ValueError(f"Snapshot ID {target.name} already has different contents. Use a new snapshot ID.") from exc


def run(args):
    site = args.site.resolve()
    raw, controls, config = (p.resolve() for p in (args.dataset, args.controls, args.registry))
    for p in raw, controls:
        if p.suffix.lower() != ".sas7bdat":
            raise ValueError(f"Expected a native SAS7BDAT input: {p}")
    mapping_file = getattr(args, "mapping", None)
    mapping_args = ["--mapping", str(mapping_file)] if mapping_file else []
    registry = json.loads(config.read_text(encoding="utf-8-sig"))
    snapshot = registry["snapshotId"]
    if not isinstance(snapshot, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", snapshot):
        raise ValueError("snapshotId must be a portable directory name")
    date.fromisoformat(registry["valuationDate"])
    archive = args.archive.resolve()
    if (site / "dist") in (archive, *archive.parents):
        raise ValueError("Use a staging archive outside the served dist directory")
    archive.mkdir(parents=True, exist_ok=True)
    sources = {"dataset": raw, "controls": controls, "registry": config}
    hashes = {key: digest(path) for key, path in sources.items()}
    with tempfile.TemporaryDirectory(dir=archive, prefix=".stage-") as temporary:
        stage = Path(temporary) / "data"
        subprocess.run([sys.executable, "-X", "utf8", str(site / "scripts/import_sas_detail.py"), str(raw),
                        "--registry", str(config), "--output", str(stage), "--encoding", args.encoding, *mapping_args], check=True)
        result = json.loads((stage / "registry.json").read_text(encoding="utf-8"))
        joint = json.loads((stage / result["pairedFile"]).read_text(encoding="utf-8"), parse_float=Decimal)
        count = reconcile(joint, controls, result, args.encoding, read_mapping(mapping_file, "control_columns"))
        subprocess.run([args.node, str(Path(__file__).with_name("check_website.mjs")), str(site), str(stage)], check=True)
        if hashes != {key: digest(path) for key, path in sources.items()}:
            raise ValueError("An input changed during the run. Restage the sealed source files.")
        receipt = {"snapshotId": snapshot, "valuationDate": result["valuationDate"], "sourceSha256": hashes,
                   "pairedCells": len(joint["rows"]), "reconciledPairQuarters": count,
                   "outputSha256": {p.name: digest(p) for p in sorted(stage.iterdir())}}
        (stage / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
        install(stage, archive / snapshot)
    print(f"Staged {snapshot}: {count} reconciled pair-quarters. Archive: {archive / snapshot}")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--site", type=Path, required=True, help="Root of the extracted Strata website source")
    cli.add_argument("--dataset", type=Path, required=True)
    cli.add_argument("--controls", type=Path, required=True)
    cli.add_argument("--registry", type=Path, required=True)
    cli.add_argument("--archive", type=Path, required=True)
    cli.add_argument("--mapping", type=Path)
    cli.add_argument("--encoding", default="utf-8", help="Character encoding for both SAS inputs")
    cli.add_argument("--node", default="node", help="Node executable used to run the website's validators")
    try:
        run(cli.parse_args())
    except (OSError, ValueError, KeyError, TypeError, InvalidOperation, ImportError, subprocess.CalledProcessError) as err:
        sys.exit(f"Refresh rejected: {err}")
