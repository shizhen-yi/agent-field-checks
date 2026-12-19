#!/usr/bin/env python3
"""Evaluate a fictional idea pilot using fixed, deduplicated gates."""

import json
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path


def fail():
    raise ValueError("invalid idea gate input")


def txt(value):
    if not isinstance(value, str) or not value or value != value.strip():
        fail()
    return value


def load(path):
    def pairs(items):
        out = {}
        for key, value in items:
            if key in out:
                fail()
            out[key] = value
        return out

    with Path(path).open(encoding="utf-8") as stream:
        return json.load(
            stream,
            object_pairs_hook=pairs,
            parse_float=Decimal,
            parse_constant=lambda _: fail(),
        )


def number(value, lower=0.0, upper=None):
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        fail()
    try:
        result = Decimal(str(value))
        if not result.is_finite() or result > 10**12 or result.as_tuple().exponent < -9:
            fail()
    except (InvalidOperation, OverflowError, ValueError):
        fail()
    if (
        result < Decimal(str(lower))
        or upper is not None
        and result > Decimal(str(upper))
    ):
        fail()
    return result


def json_number(value):
    """Render Decimal without reintroducing binary-float addition errors."""
    if value == value.to_integral_value():
        return int(value)
    return float(format(value, "f"))


def validate(data):
    if not isinstance(data, dict) or set(data) != {"idea", "gate", "observations"}:
        fail()
    idea = txt(data["idea"])
    gate = data["gate"]
    if not isinstance(gate, dict) or set(gate) != {
        "min_samples",
        "min_success_rate",
        "max_cost",
        "max_unclear",
    }:
        fail()
    if (
        isinstance(gate["min_samples"], bool)
        or not isinstance(gate["min_samples"], int)
        or gate["min_samples"] < 1
    ):
        fail()
    gate = {
        "min_samples": gate["min_samples"],
        "min_success_rate": number(gate["min_success_rate"], 0, 1),
        "max_cost": number(gate["max_cost"]),
        "max_unclear": number(gate["max_unclear"], 0, 1),
    }
    if not isinstance(data["observations"], list) or not data["observations"]:
        fail()
    observations = []
    seen = set()
    for row in data["observations"]:
        if not isinstance(row, dict) or set(row) != {
            "id",
            "person",
            "interest",
            "behavior",
            "cost",
            "evidence",
        }:
            fail()
        if (
            isinstance(row["id"], bool)
            or not isinstance(row["id"], int)
            or row["id"] < 1
            or row["id"] in seen
        ):
            fail()
        seen.add(row["id"])
        person = txt(row["person"])
        if row["interest"] not in {"high", "low", "unclear"} or row["behavior"] not in {
            "used",
            "not_used",
            "unclear",
        }:
            fail()
        cost = number(row["cost"])
        evidence = row["evidence"]
        if (
            not isinstance(evidence, list)
            or not evidence
            or any(not isinstance(x, str) or not x.strip() for x in evidence)
        ):
            fail()
        observations.append(
            {
                "id": row["id"],
                "person": person,
                "interest": row["interest"],
                "behavior": row["behavior"],
                "cost": cost,
                "evidence": list(evidence),
            }
        )
    # Cost is a rolling per-person snapshot, never a new single-event charge.
    # A later snapshot may stay flat or increase, but may not go backwards.
    by_person = {}
    for row in sorted(observations, key=lambda item: item["id"]):
        history = by_person.setdefault(row["person"], [])
        if history and row["cost"] < history[-1]["cost"]:
            fail()
        history.append(row)
    return idea, gate, observations


def check(data):
    idea, gate, observations = validate(data)
    current = {}
    for row in observations:
        if row["person"] not in current or row["id"] > current[row["person"]]["id"]:
            current[row["person"]] = row
    rows = sorted(current.values(), key=lambda row: row["id"])
    used = sum(row["behavior"] == "used" for row in rows)
    not_used = sum(row["behavior"] == "not_used" for row in rows)
    unclear = sum(row["behavior"] == "unclear" for row in rows)
    decided = used + not_used
    cost = sum((row["cost"] for row in rows), Decimal(0))
    rate = used / decided if decided else None
    unclear_rate = unclear / len(rows) if rows else 1.0
    if cost > gate["max_cost"]:
        decision = "stop"
        reason = "current cost exceeds the cap"
    elif decided < gate["min_samples"] or unclear > gate["max_unclear"] * len(rows):
        decision = "unclear"
        reason = "sample is too small or too uncertain"
    elif used >= gate["min_success_rate"] * decided:
        decision = "pilot"
        reason = "behavior rate meets the precommitted gate"
    else:
        decision = "stop"
        reason = "behavior rate is below the precommitted gate"
    current_ids = {row["id"] for row in rows}
    superseded = sorted(
        row["id"] for row in observations if row["id"] not in current_ids
    )
    return {
        "decision": decision,
        "recommendation": reason,
        "metrics": {
            "people": len(rows),
            "high_interest": sum(r["interest"] == "high" for r in rows),
            "decided": decided,
            "used": used,
            "not_used": not_used,
            "unclear": unclear,
            "success_rate": rate,
            "unclear_rate": unclear_rate,
            "cost": json_number(cost),
            "min_samples": gate["min_samples"],
            "min_success_rate": json_number(gate["min_success_rate"]),
            "max_cost": json_number(gate["max_cost"]),
            "max_unclear": json_number(gate["max_unclear"]),
        },
        "evidence": [row["id"] for row in rows],
        "superseded": superseded,
    }


def main():
    if len(sys.argv) != 2:
        print("usage: check.py INPUT.json", file=sys.stderr)
        return 2
    try:
        print(
            json.dumps(
                check(load(sys.argv[1])), ensure_ascii=False, separators=(",", ":")
            )
        )
        return 0
    except (OSError, ValueError, TypeError, json.JSONDecodeError, RecursionError):
        print("invalid idea gate input", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
