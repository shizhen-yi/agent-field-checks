#!/usr/bin/env python3
"""Score source retention separately from the downstream listing decisions."""
import argparse
import csv
import json
from pathlib import Path
import runpy
import sys

HERE = Path(__file__).resolve().parent
# Reuse the published CSV schema, parser and checker without modifying the first trial.
grader = runpy.run_path(str(HERE.parent / "packaging" / "score.py"))


def evaluate(path):
    cases = {}
    for line in (HERE / "cases.jsonl").read_text(encoding="utf-8").splitlines():
        case = json.loads(line)
        key = case["id"]
        if key in cases or set(case["draft"]) != set(grader["FIELDS"]):
            raise ValueError("invalid cases")
        cases[key] = case
    if len(cases) != 24:
        raise ValueError("expected 24 cases")
    expected = grader["submission"](HERE / "key.csv", cases, True)
    actual = grader["submission"](path, cases, True)

    def labels(facts):
        return grader["checked"](grader["worksheet"](cases, facts))

    target, predicted = labels(expected), labels(actual)
    errors = {}
    lost = invented = changed = sizes = kept = known = 0
    for key, reference in expected.items():
        answer = actual[key]
        if reference[1:3] == (None, None) and reference[3] is not None:
            sizes += 1
            kept += int(answer[3] == reference[3])
        for name, left, right in zip(grader["FACTS"], reference, answer):
            if name != "kind":
                known += int(left is not None)
            if left == right:
                continue
            errors.setdefault(key, {})[name] = {"expected": left, "actual": right}
            if name != "kind":
                lost += int(right is None)
                invented += int(left is None)
                changed += int(left is not None and right is not None)
    fields = len(cases) * len(grader["FACTS"])
    return {
        "rows": len(cases), "exact_rows": len(cases) - len(errors),
        "cells": fields, "matches": fields - sum(map(len, errors.values())),
        "stated_numbers": known, "lost_numbers": lost,
        "invented_numbers": invented, "changed_numbers": changed,
        "sizes_without_grouping": sizes, "sizes_kept": kept,
        "label_matches": sum(a == b for key in cases for a, b in zip(target[key], predicted[key])),
        "labels": len(cases) * len(grader["FIELDS"]), "errors": errors,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    args = parser.parse_args()
    try:
        result = evaluate(args.file)
    except (OSError, ValueError, UnicodeError, TypeError, KeyError, csv.Error) as exc:
        message = str(exc) if type(exc) is ValueError else "check the original files, path and CSV format"
        print("Invalid input. " + message, file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return int(bool(result["errors"]))


if __name__ == "__main__":
    sys.exit(main())
