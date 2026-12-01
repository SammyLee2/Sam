"""Select the agreed SAS fields using canonical-to-source aliases."""
import json


def columns(frame, required, mapping, name):
    aliases = mapping or {}
    if not isinstance(aliases, dict) or set(aliases) - set(required):
        raise ValueError(f"{name}: invalid canonical field in mapping")
    source = [aliases.get(k, k).lower() for k in required]
    if len(set(source)) != len(source):
        raise ValueError(f"{name}: repeated source variable in mapping")
    frame.columns = frame.columns.str.lower()
    missing = set(source) - set(frame.columns)
    if not frame.columns.is_unique or missing:
        raise ValueError(f"{name}: duplicate columns or missing SAS variables {sorted(missing)}")
    return frame[source].set_axis(required, axis=1)


def read_mapping(path, key):
    return json.loads(path.read_text(encoding='utf-8-sig')).get(key, {}) if path else {}
