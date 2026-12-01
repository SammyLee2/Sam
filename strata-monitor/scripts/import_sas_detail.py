"""Build a browser snapshot from additive SAS monitoring cells.

Input is an offline SAS7BDAT dataset, never hosted. See SAS_DETAIL.md.
"""
import argparse
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import tempfile

COLUMNS = ("freq_model", "sev_model", "quarter", "freq_decile", "sev_decile",
           "exposure", "claims", "expected_claims", "actual_loss",
           "conditional_expected_loss", "expected_loss")
MARGINAL = ["modelId", "quarter", "bucket", "weight", "actual", "expected"]


def build_tables(records, registry):
    models = {m["id"]: m for m in registry["models"]}
    seen, pairs, joint = set(), {}, []
    buckets = defaultdict(lambda: [[0, 0, 0] for _ in range(10)])
    for number, values in enumerate(records, 1):
        try:
            freq, sev, quarter = (v.strip() for v in values[:3])
            fd, sd, exposure, claims, count, loss, conditional, expected = map(float, values[3:])
            f, s = models[freq], models[sev]
            if f["node"] != s["node"] or (f["kind"], s["kind"]) != ("frequency", "severity"):
                raise ValueError("invalid frequency/severity pair")
            if any(quarter not in m["baseline"] and not (
                    quarter in registry["quarters"] and m["effective"] <= quarter <= m["through"]
            ) for m in (f, s)):
                raise ValueError("quarter outside registered model window")
            if not all(d.is_integer() and 1 <= d <= 10 for d in (fd, sd)):
                raise ValueError("invalid decile")
            if not all(math.isfinite(v) and v >= 0 for v in (exposure, claims, count, loss, conditional, expected)):
                raise ValueError("missing, negative, or nonfinite measure")
            if not claims.is_integer() or (not exposure and any((claims, count, loss, conditional, expected))):
                raise ValueError("inconsistent exposure or claim count")
            if not claims and (loss or conditional) or not count and expected:
                raise ValueError("inconsistent loss totals")
            for m, mate in ((freq, sev), (sev, freq)):
                if pairs.setdefault((m, quarter), mate) != mate:
                    raise ValueError("ambiguous model pair within quarter")
            key = (freq, sev, quarter, int(fd), int(sd))
            if key in seen:
                raise ValueError("duplicate paired monitoring cell")
            seen.add(key)
            joint.append([*key, exposure, int(claims), count, loss, conditional, expected])
            for model, decile, totals in ((freq, fd, (exposure, claims, count)),
                                          (sev, sd, (claims, loss, conditional))):
                cell = buckets[(model, quarter)][int(decile) - 1]
                for i, v in enumerate(totals):
                    cell[i] += v
        except (ValueError, KeyError, TypeError, AttributeError, OverflowError) as error:
            raise ValueError(f"Monitoring cell {number}: {error}") from error
    for m in models.values():
        required = set(m["baseline"]) | {q for q in registry["quarters"] if m["effective"] <= q <= m["through"]}
        if any((m["id"], q) not in buckets for q in required):
            raise ValueError(f'Missing model-quarter for {m["id"]}. Supply the complete snapshot.')
    margins = [[model, q, d, *values] for (model, q), cells in sorted(buckets.items())
               for d, values in enumerate(cells, 1)]
    return sorted(joint), margins


def sas_records(path, encoding):
    import pandas as pd
    with pd.read_sas(path, format="sas7bdat", encoding=encoding, chunksize=25000) as reader:
        for chunk in reader:
            chunk.columns = chunk.columns.str.lower()
            missing = set(COLUMNS) - set(chunk.columns)
            if missing:
                raise ValueError(f"Missing SAS variables: {', '.join(sorted(missing))}")
            yield from chunk.loc[:, list(COLUMNS)].itertuples(index=False, name=None)


def encode(obj):
    return (json.dumps(obj, separators=(",", ":"), allow_nan=False) + "\n").encode()


def atomic_write(path, content):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(content)
    Path(tmp.name).replace(path)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("dataset", type=Path)
    cli.add_argument("--registry", required=True, type=Path)
    cli.add_argument("--output", required=True, type=Path)
    cli.add_argument("--encoding", default="utf-8")
    args = cli.parse_args()
    registry = json.loads(args.registry.read_text())
    joint, margins = build_tables(sas_records(args.dataset, args.encoding), registry)
    digest = hashlib.sha256(encode(joint)).hexdigest()[:16]
    reg = dict(registry)
    header = {"snapshotId": reg["snapshotId"], "schemaVersion": 1}
    # File names must also distinguish snapshots with identical observations.
    tag = hashlib.sha256(reg["snapshotId"].encode()).hexdigest()[:8]
    reg["factFile"] = f"observations-{tag}-{digest}.json"
    reg["pairedFile"] = f"paired-{tag}-{digest}.json"
    args.output.mkdir(parents=True, exist_ok=True)
    atomic_write(args.output / reg["factFile"], encode(dict(header, columns=MARGINAL, rows=margins)))
    atomic_write(args.output / reg["pairedFile"], encode(dict(header, columns=COLUMNS, rows=joint)))
    atomic_write(args.output / "registry.json", encode(reg))
    print(f"Exported {len(joint)} paired cells and {len(margins)} model observations.")


if __name__ == "__main__":
    main()
