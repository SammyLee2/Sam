"""Read monthly published results from the main product folder and its History shelf."""
import json
import re
from datetime import date
from pathlib import Path


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def relative_file(folder, ref):
    if not isinstance(ref, str) or Path(ref).is_absolute():
        raise ValueError(f"Expected a relative file under {folder}: {ref!r}")
    path = (folder / ref).resolve()
    if not path.is_file() or folder.resolve() not in path.parents:
        raise ValueError(f"Published result file is unavailable: {ref}")
    return path


def read_release(folder):
    product = read(folder / "product.json")
    entry = {key: product[key] for key in ("id", "product", "rateReviewVersion", "coverageId")}
    if not all(isinstance(val, str) and val.strip() for val in entry.values()):
        raise ValueError(f"Invalid product registration in {folder}")
    if not re.fullmatch(r"[\w.-]+", entry["id"]):
        raise ValueError(f"Invalid release ID in {folder}")
    entry["evaluations"] = []
    for file in sorted((folder / "evaluations").glob("*.json")):
        month = file.stem
        if not re.fullmatch(r"\d{4}(0[1-9]|1[0-2])", month):
            raise ValueError(f"Invalid evaluation month in {file}")
        record = read(file)
        e = {k: record[k] for k in ("state", "reason", "quarter", "lossValuationDate", "predictionSummary", "monthly") if k in record}
        e["month"] = month
        if e.get("lossValuationDate") is not None:
            date.fromisoformat(e["lossValuationDate"])
        if e["state"] not in ("ready", "actuals_missing", "prediction_failed"):
            raise ValueError(f"Unknown publication state in {file}")
        if "registry" in record:
            path = relative_file(folder, record["registry"])
            registry = read(path)
            if e.get("quarter") not in registry["quarters"]:
                raise ValueError(f"Unknown published cohort in {file}")
            for field, name in [("facts", "factFile"), ("paired", "pairedFile")]:
                e[field] = read(relative_file(path.parent, registry[name]))
                if e[field]["snapshotId"] != registry["snapshotId"]:
                    raise ValueError(f"Mixed snapshot IDs in {file}")
            e["registry"] = registry
        elif e["state"] == "ready" and "monthly" not in e:
            raise ValueError(f"A successful month must reference its saved registry: {file}")
        entry["evaluations"].append(e)
    return entry


def folder_catalog(root):
    if not root.is_dir():
        raise ValueError(f"Portfolio folder is unavailable: {root}")
    result = {"schemaVersion": 1}
    for shelf, parent in [("current", root), ("history", root / "History")]:
        releases = [read_release(path.parent) for path in sorted(parent.glob("*/product.json"))
                    if path.parent != root / "History"]
        if len({p["id"] for p in releases}) != len(releases):
            raise ValueError(f"Duplicate release ID on the {shelf} shelf")
        result[shelf] = releases
    return result
