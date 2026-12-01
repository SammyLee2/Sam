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


def saved_product(folder, pointer):
    book={**pointer["product"], "evaluations":[]}
    for month, ref in sorted(pointer["months"].items()):
        record=read(relative_file(folder,ref["record"]))
        if record["month"]!=month or record["signature"]!=ref["signature"]:
            raise ValueError(f"{month}: inconsistent published record")
        if "registry" not in record and "metricResults" in record:
            book["evaluations"].append(record)
            continue
        reg=relative_file(folder,record["registry"])
        registry=read(reg)
        book["evaluations"].append(dict(record,registry=registry,
            facts=read(relative_file(reg.parent,registry["factFile"])),
            paired=read(relative_file(reg.parent,registry["pairedFile"]))))
    return book


def read_release(folder):
    pointer = folder / "output/latest.json"
    if pointer.is_file():
        return saved_product(folder, read(pointer))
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
        folders = (sorted(x.parent.parent for x in parent.glob("*/output/latest.json")) if shelf=="history"
                   else sorted(x.parent for x in parent.glob("*/product.json") if x.parent != root / "History"))
        releases = [read_release(folder) for folder in folders]
        if len({p["id"] for p in releases}) != len(releases):
            raise ValueError(f"Duplicate release ID on the {shelf} shelf")
        result[shelf] = releases
    return result
