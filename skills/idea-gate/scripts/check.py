#!/usr/bin/env python3
"""Evaluate a fictional idea pilot using fixed, deduplicated gates."""

import json
import sys
from decimal import Decimal, InvalidOperation, ROUND_CEILING, ROUND_FLOOR, localcontext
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
    return float(value)


def encode(value):
    """Keep decimal tokens exact when a binary float would change a reported amount."""
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, dict) and "exact_amounts" in value:
        amounts = {k: Decimal(v) for k, v in value["exact_amounts"].items()}
        value = dict(value, metrics=dict(value["metrics"], **amounts))
    if isinstance(value, dict):
        return "{" + ",".join(json.dumps(k) + ":" + encode(v) for k, v in value.items()) + "}"
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def amount(value):
    if not value:
        return "0"
    text = format(value, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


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


def decide(gate, cost, people, decided, used):
    if cost > gate["max_cost"]:
        return "stop", "current cost exceeds the cap"
    if decided < gate["min_samples"] or people - decided > gate["max_unclear"] * people:
        return "unclear", "sample is too small or too uncertain"
    if used >= gate["min_success_rate"] * decided:
        return "pilot", "behavior rate meets the precommitted gate"
    return "stop", "behavior rate is below the precommitted gate"


def explain_gate(gate, rows, cost, used, decided):
    people = len(rows)
    pending = people - decided

    def required(n):
        return int((gate["min_success_rate"] * n).to_integral_value(rounding=ROUND_CEILING))

    max_pending = int((gate["max_unclear"] * people).to_integral_value(rounding=ROUND_FLOOR))
    minimum = required(decided) if decided else None
    # Resolve the same pending people without adding participants or changing costs.
    none_used, _ = decide(gate, cost, people, people, used)
    all_used, _ = decide(gate, cost, people, people, used + pending)
    needed = max(0, required(people) - used) if all_used == "pilot" else None
    return {
        "current_ids": {
            behavior: [r["id"] for r in rows if r["behavior"] == behavior]
            for behavior in ("used", "not_used", "unclear")
        },
        "checks": {
            "cost": {"total": amount(cost), "limit": amount(gate["max_cost"]),
                     "over_by": amount(max(Decimal(0), cost - gate["max_cost"])),
                     "passed": cost <= gate["max_cost"]},
            "sample": {"decided": decided, "minimum": gate["min_samples"],
                       "passed": decided >= gate["min_samples"]},
            "uncertainty": {"pending": pending, "maximum": max_pending,
                            "passed": pending <= max_pending},
            "usage": {"used": used, "minimum": minimum,
                      "passed": used >= minimum if decided else None},
        },
        "if_all_reply": {
            "pending": pending,
            "none_used_decision": none_used,
            "all_used_decision": all_used,
            "additional_uses_for_pilot": needed,
        },
    }


def check(data, *, explain=False):
    _, gate, observations = validate(data)
    # Allow 13 integer and 9 decimal places per person, plus room for the sum.
    with localcontext() as ctx:
        ctx.prec = max(28, 22 + len(str(len(observations))))
        return evaluate(gate, observations, explain)


def evaluate(gate, observations, explain):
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
    decision, reason = decide(gate, cost, len(rows), decided, used)
    current_ids = {row["id"] for row in rows}
    superseded = sorted(
        row["id"] for row in observations if row["id"] not in current_ids
    )
    result = {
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
    if (Decimal(str(result["metrics"]["cost"])) != cost
            or Decimal(str(result["metrics"]["max_cost"])) != gate["max_cost"]):
        # Consumers that read all JSON numbers as floats can use these strings.
        result["exact_amounts"] = {"cost": amount(cost), "max_cost": amount(gate["max_cost"])}
    if explain:
        result["explanation"] = explain_gate(gate, rows, cost, used, decided)
    return result


def main():
    args = sys.argv[1:]
    explain = len(args) == 2 and args[0] == "--explain"
    if not explain and (len(args) != 1 or args[0] == "--explain"):
        print("usage: check.py [--explain] INPUT.json", file=sys.stderr)
        return 2
    try:
        print(encode(check(load(args[-1]), explain=explain)))
        return 0
    except (OSError, ValueError, TypeError, RecursionError):
        print("invalid idea gate input", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
