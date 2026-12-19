#!/usr/bin/env python3
"""Check shared accessory quantities against one current packing list per offer."""

import json
import sys
from pathlib import Path


def unique(pairs):
    row = dict(pairs)
    if len(row) != len(pairs):
        raise ValueError("duplicate key")
    return row


def label(value):
    if (not isinstance(value, str) or not value or not value.isprintable()
            or value != value.strip()):
        raise ValueError("invalid label")
    return value


def quantity(value, minimum=0):
    if type(value) is not int or value < minimum or value > 10**12:
        raise ValueError("invalid quantity")
    return value


def rows(items, required, optional=()):
    if not isinstance(items, list) or not items:
        raise ValueError("expected a nonempty list")
    seen = set()
    for item in items:
        if not isinstance(item, dict) or not required <= item.keys() <= required.union(optional):
            raise ValueError("invalid fields")
        key = label(item["id"])
        if key in seen:
            raise ValueError("duplicate ID")
        seen.add(key)
        yield item


def validate(data):
    if not isinstance(data, dict) or set(data) != {"offers", "claims"}:
        raise ValueError("expected offers and claims")
    for row in rows(data["offers"], {"id", "units", "complete", "contents"}, {"total"}):
        quantity(row["units"], 1)
        if type(row["complete"]) is not bool or not isinstance(row["contents"], dict):
            raise ValueError("invalid packing list")
        for item, count in row["contents"].items():
            label(item)
            quantity(count)
        if "total" in row:
            quantity(row["total"])
    for claim in rows(data["claims"], {"id", "item", "basis", "count"}):
        label(claim["item"])
        quantity(claim["count"])
        if claim["basis"] not in ("unit", "pack"):
            raise ValueError("invalid basis")


def conflict(row):
    if "total" not in row:
        return False
    listed = row["units"] + sum(row["contents"].values())
    return listed > row["total"] or (row["complete"] and listed != row["total"])


def compare(row, claim, inconsistent):
    expected = claim["count"] * (row["units"] if claim["basis"] == "unit" else 1)
    result = {"offer": row["id"], "required": expected}
    if row["id"] in inconsistent:
        return dict(result, decision="review", reason="total_conflict", observed=None)
    item = claim["item"]
    if item not in row["contents"] and not row["complete"]:
        return dict(result, decision="review", reason="not_listed", observed=None)
    actual = row["contents"].get(item, 0)
    decision = "ready" if actual == expected else "reject"
    reason = "listed" if item in row["contents"] else "absent_from_complete_list"
    return dict(result, decision=decision, reason=reason, observed=actual)


def worst(results):
    order = {"ready": 0, "review": 1, "reject": 2}
    return max((row["decision"] for row in results), key=order.get)


def check(data):
    validate(data)
    offers = data["offers"]
    totals = [
        {"offer": row["id"], "listed": row["units"] + sum(row["contents"].values()),
         "declared": row["total"]}
        for row in offers if conflict(row)
    ]
    inconsistent = {t["offer"] for t in totals}
    results = []
    for claim in data["claims"]:
        comparisons = [compare(row, claim, inconsistent) for row in offers]
        results.append({"id": claim["id"], "decision": worst(comparisons),
                        "offers": comparisons})
    return {"decision": worst(results), "claims": results, "total_conflicts": totals}


def main(args):
    try:
        if len(args) != 1:
            raise ValueError("expected a JSON file")
        data = json.loads(Path(args[0]).read_bytes().decode("utf-8"), object_pairs_hook=unique)
        report = check(data)
    except (OSError, ValueError, RecursionError):
        print("Invalid packing list. Check UTF-8, fields, counts and unique IDs.", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2))
    return int(report["decision"] != "ready")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
