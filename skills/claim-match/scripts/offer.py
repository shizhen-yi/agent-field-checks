#!/usr/bin/env python3
"""Check structured claims against dated facts for one offer. No network or model."""

import json
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

AXES = ("sku", "offer", "market")


def unique_keys(pairs):
    row = {}
    for key, value in pairs:
        if key in row:
            raise ValueError("duplicate JSON key")
        row[key] = value
    return row


def require_fields(row, keys, where):
    if not isinstance(row, dict) or set(row) != set(keys):
        raise ValueError(f"{where} expects {', '.join(keys)}")


def strings(row, keys, where):
    require_fields(row, keys, where)
    for key in keys:
        value = row[key]
        if (not isinstance(value, str) or not value or value != value.strip()
                or not value.isprintable()):
            raise ValueError(f"{where}.{key} must be nonblank, trimmed printable text")


def day(value, where):
    try:
        result = date.fromisoformat(value)
        if result.isoformat() == value:
            return result
    except ValueError:
        pass
    raise ValueError(f"{where} must be a calendar date in YYYY-MM-DD form")


def rows(data, name, keys):
    items = data[name]
    if not isinstance(items, list):
        raise ValueError(f"{name} must be an array")
    ids = set()
    for i, row in enumerate(items):
        where = f"{name}[{i}]"
        strings(row, keys, where)
        if row["id"] in ids:
            raise ValueError(f"{where}.id repeats an earlier ID")
        ids.add(row["id"])
        yield where, row


def review(data):
    require_fields(data, ("target", "claims", "records"), "input")
    target = data["target"]
    strings(target, (*AXES, "as_of"), "target")
    when = day(target["as_of"], "target.as_of")
    active = defaultdict(list)
    excluded = []
    keys = ("id", *AXES, "start", "end", "field", "value")
    for where, row in rows(data, "records", keys):
        start = day(row["start"], where + ".start")
        end = day(row["end"], where + ".end")
        if start > end:
            raise ValueError(f"{where}.end precedes start")
        mismatch = [k for k in AXES if row[k] != target[k]]
        if not start <= when <= end:
            mismatch.append("date")
        if mismatch:
            excluded.append({"id": row["id"], "mismatch": mismatch})
        else:
            active[row["field"]].append(row)

    # Resolve each field once. Never let source order settle a dispute.
    fields = {}
    for field, group in active.items():
        fields[field] = ([r["id"] for r in group], sorted({r["value"] for r in group}))

    claims = []
    for _, claim in rows(data, "claims", ("id", "field", "value")):
        evidence, values = fields.get(claim["field"], ([], []))
        if not values:
            verdict, reason = "hold", "no applicable record"
        elif len(values) > 1:
            verdict, reason = "hold", "applicable records disagree"
        elif values[0] == claim["value"]:
            verdict, reason = "keep", "exact match"
        else:
            verdict, reason = "remove", "different recorded value"
        claims.append(dict(claim, verdict=verdict, reason=reason,
                           evidence=evidence, recorded=values))
    if not claims:
        raise ValueError("claims must contain at least one claim")
    return {"target": target, "claims": claims, "excluded": excluded}


def main(args):
    if len(args) != 1:
        print("usage: offer.py INPUT.json", file=sys.stderr)
        return 2
    try:
        raw = Path(args[0]).read_text(encoding="utf-8")
        result = review(json.loads(raw, object_pairs_hook=unique_keys))
    except (OSError, UnicodeError, RecursionError):
        print("expected a readable UTF-8 JSON file", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"invalid offer input: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, separators=(",", ":")))
    return int(any(row["verdict"] != "keep" for row in result["claims"]))


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
