#!/usr/bin/env python3
"""Compare bottle counts, volume and retailer grouping in a local CSV worksheet."""

import csv
import io
import json
import re
import sys
from pathlib import Path


SOURCE = ("packs", "bottles_per_pack", "ml_per_bottle")
LISTING = ("listed_bottles", "listed_each_ml", "listed_total_ml", "multipack")
COLUMNS = ("sku", "source", "kind") + SOURCE + ("source_total_ml",) + LISTING
RANK = {"ready": 0, "review": 1, "reject": 2}
MAX_ROWS = 5000


def count(value, column):
    if value == "":
        return None
    if column == "multipack" and value == "omit":
        return value
    digits = 5 if column in SOURCE else 15
    if len(value) > digits or not re.fullmatch("[1-9][0-9]*", value):
        raise ValueError("use whole positive counts or leave unknown values blank")
    return int(value)


def read_rows(path):
    """Validate the complete sheet before emitting any report."""
    result = []
    seen = set()
    with Path(path).open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        if tuple(next(reader, ())) != COLUMNS:
            raise ValueError("expected the template header, in order")
        for cells in reader:
            if len(result) >= MAX_ROWS or len(cells) != len(COLUMNS):
                raise ValueError("check row count and row width")
            row = dict(zip(COLUMNS, cells))
            for key in ("sku", "source"):
                value = row[key]
                if key == "source" and value == "":
                    continue
                if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", value):
                    raise ValueError("use short letter or number IDs")
            if row["sku"] in seen or row["kind"] not in ("uniform", "mixed", ""):
                raise ValueError("check unique SKUs and kind")
            seen.add(row["sku"])
            for key in COLUMNS[3:]:
                row[key] = count(row[key], key)
            result.append(row)
    if not result:
        raise ValueError("the worksheet is empty")
    return result


def worst(rows):
    return max((r["decision"] for r in rows), key=RANK.get)


def derive(row):
    if row["kind"] == "mixed":
        return None, "mixed_products"
    if not row["source"] or not row["kind"] or any(row[k] is None for k in SOURCE):
        return None, "missing_evidence"
    packs = row["packs"]
    bottles = packs * row["bottles_per_pack"]
    each = row["ml_per_bottle"]
    total = bottles * each
    if row["source_total_ml"] not in (None, total):
        return None, "source_total_conflict"
    # Count the identical retail units grouped by the seller, including when
    # each unit already contains multiple bottles from the manufacturer.
    return (bottles, each, total, packs if packs > 1 else "omit"), "compared"


def check_row(row):
    expected, reason = derive(row)
    checks = []
    for i, field in enumerate(LISTING):
        target = expected[i] if expected is not None else None
        listed = row[field]
        status = "review"
        if target is not None and listed is not None:
            status = "ready" if target == listed else "reject"
        checks.append(dict(field=field, listed=listed, expected=target, decision=status))
    return dict(sku=row["sku"], source=row["source"], reason=reason,
                decision=worst(checks), checks=checks)


def check(rows):
    results = [check_row(row) for row in rows]
    return {"decision": worst(results), "rows": results}


def report_csv(report):
    """One record per check. All text comes from constrained IDs or constants."""
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(("sku", "source", "reason", "field", "listed", "expected", "decision"))
    for row in report["rows"]:
        for check in row["checks"]:
            writer.writerow((row["sku"], row["source"], row["reason"], check["field"],
                             check["listed"], check["expected"], check["decision"]))
    return output.getvalue()


QUESTIONS = {
    "source": "Which source record supports this offer?",
    "kind": "Are all products identical?",
    "packs": "How many manufacturer sale units does the shop offer together?",
    "bottles_per_pack": "How many bottles are in one manufacturer sale unit?",
    "ml_per_bottle": "How many mL does each bottle hold?",
}
FOLLOW_UP = COLUMNS[:7]


def question(row):
    """Ask about the source alone. A draft blank is a different task."""
    _, reason = derive(row)
    if reason == "compared":
        return None
    if reason == "mixed_products":
        ask = "Can you supply a separate record for each product?"
    elif reason == "source_total_conflict":
        ask = "Which total or factor needs correction on the source record?"
    else:
        ask = " ".join(text for key, text in QUESTIONS.items()
                       if row[key] in ("", None))
    return [row[key] for key in FOLLOW_UP] + [reason, ask]


def follow_up_csv(rows):
    """Preserve entered source cells, never draft values or implied quantities."""
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(FOLLOW_UP + ("reason", "ask"))
    count = 0
    for row in rows:
        item = question(row)
        if item:
            writer.writerow(item)
            count += 1
    return output.getvalue(), count


def main(args):
    mode = args[0] if len(args) == 2 else None
    if len(args) != 1 and mode not in ("--report", "--follow-up"):
        print("usage: multipack.py [--report | --follow-up] INPUT.csv", file=sys.stderr)
        return 2
    try:
        rows = read_rows(args[-1])
    except (ValueError, OSError, csv.Error):
        print("Invalid worksheet. Check the header, IDs, row widths and quantities.", file=sys.stderr)
        return 2
    if mode == "--follow-up":
        body, count = follow_up_csv(rows)
        status = int(count > 0)
    else:
        report = check(rows)
        body = report_csv(report) if mode == "--report" else json.dumps(report, indent=2) + "\n"
        status = int(report["decision"] != "ready")
    sys.stdout.buffer.write(body.encode("utf-8"))
    return status


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
