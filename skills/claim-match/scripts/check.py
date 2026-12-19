#!/usr/bin/env python3
"""Audit fictional product claims without reading image pixels."""

import json
import re
import sys
from pathlib import Path


_DIGITS = re.compile(r"\d+")
_CAPACITY = re.compile(r"([1-9][0-9]{0,8})(?:[ \t]+(ml|mL)|[ \t]*(毫升))")


def fail(message="invalid claim input"):
    raise ValueError(message)


def text(value):
    if not isinstance(value, str) or not value or value != value.strip():
        fail()
    return value


def unique(value, seen):
    value = text(value)
    if value in seen:
        fail()
    seen.add(value)
    return value


def load(path):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                fail()
            result[key] = value
        return result

    with Path(path).open(encoding="utf-8") as stream:
        return json.load(
            stream, object_pairs_hook=pairs, parse_constant=lambda _: fail()
        )


def validate(data):
    if not isinstance(data, dict) or set(data) != {"products", "claims", "images"}:
        fail()
    if (
        any(not isinstance(v, list) for v in data.values())
        or not data["products"]
        or not data["claims"]
    ):
        fail()
    products = {}
    for row in data["products"]:
        if not isinstance(row, dict) or set(row) != {"sku", "attributes"}:
            fail()
        sku = unique(row["sku"], set(products))
        attrs = row["attributes"]
        if not isinstance(attrs, dict) or not attrs:
            fail()
        for key, value in attrs.items():
            text(key)
            text(value)
        products[sku] = attrs
    images = {}
    for row in data["images"]:
        if not isinstance(row, dict) or set(row) != {
            "id",
            "sku",
            "visible",
            "packaging",
        }:
            fail()
        image_id = unique(row["id"], set(images))
        sku = text(row["sku"])
        for key in ("visible", "packaging"):
            if not isinstance(row[key], list) or any(not text(x) for x in row[key]):
                fail()
        images[image_id] = row
    claims = []
    claim_ids = set()
    for row in data["claims"]:
        if not isinstance(row, dict) or set(row) != {
            "id",
            "sku",
            "field",
            "value",
            "text",
            "lang",
        }:
            fail()
        claim = dict(row)
        claim["id"] = unique(claim["id"], claim_ids)
        for key in ("sku", "field", "value", "text"):
            claim[key] = text(claim[key])
        if claim["lang"] not in ("en", "zh"):
            fail()
        claims.append(claim)
    return products, images, claims


def check(data):
    products, images, claims = validate(data)
    results = []
    for claim in claims:
        attrs = products.get(claim["sku"])
        evidence = []
        if attrs is None:
            status, reason = "contradicted", "unknown SKU"
        elif claim["field"] not in attrs:
            status, reason = "unverified", "SKU has no source field"
        elif attrs[claim["field"]] != claim["value"]:
            status, reason = "contradicted", "value differs from SKU source"
        else:
            status, reason = "supported", "exact SKU match"
            image_rows = [row for row in images.values() if row["sku"] == claim["sku"]]
            field = claim["field"]
            expected_label = claim["value"]
            channel = {"accessory": "visible", "packaging": "packaging"}.get(field)
            if field == "lid" and expected_label == "included":
                channel, expected_label = "packaging", "lid"
            if channel:
                matches = [
                    row["id"] for row in image_rows if expected_label in row[channel]
                ]
                evidence.extend(matches)
                if not matches:
                    status, reason = (
                        "unverified",
                        f"missing same-SKU {channel} annotation",
                    )
                else:
                    reason = f"exact SKU and {channel} annotation match"
        if attrs is not None and claim["field"] in attrs:
            evidence.insert(0, "sku:" + claim["sku"])
        results.append(
            {
                "id": claim["id"],
                "sku": claim["sku"],
                "field": claim["field"],
                "claimed": claim["value"],
                "recorded": None if attrs is None else attrs.get(claim["field"]),
                "status": status,
                "evidence": evidence,
                "reason": reason,
            }
        )
    decision = (
        "reject"
        if any(row["status"] == "contradicted" for row in results)
        else "review"
        if any(row["status"] == "unverified" for row in results)
        else "ready"
    )
    return {"decision": decision, "claims": results}


def _wording(claim, structured):
    """Compare one literal with one supported field. Never certify a title."""
    if claim["field"] != "capacity_ml":
        return "not_checked", None, "outside the capacity_ml check"
    if structured["status"] != "supported":
        return "manual_review", None, "structured claim is not supported"
    if not re.fullmatch(r"[1-9][0-9]{0,8}", claim["value"]):
        return "manual_review", None, "expected a positive integer of at most nine digits"

    title = claim["text"]
    number = _DIGITS.search(title)
    if not number or _DIGITS.search(title, number.end()):
        return "manual_review", None, "expected one number"
    prefix = title[:number.start()]
    if re.search(r"[A-Za-z_]$|[+\-−–—﹣－＋./／~～]\s*$", prefix):
        return "manual_review", None, "check the sign or number boundary"
    literal = _CAPACITY.match(title, number.start())
    if not literal:
        return "manual_review", None, "expected an integer with ml, mL or 毫升"
    tail = title[literal.end():]
    if re.match(r"[A-Za-z_]|[/／%‰⁄×*·^]|[-−–—]", tail) or re.match(
        r"\s*(?:[/／⁄%‰×*·^]|per\b|每)", tail, re.I
    ):
        return "manual_review", None, "check for a compound unit"
    value, en, zh = literal.groups()
    if value != claim["value"]:
        return "manual_review", None, "number differs from capacity_ml"
    return "surface_match", {"value": int(value), "unit": en or zh}, "capacity literal matches"


def review_copy(data):
    """Add a separate reading of the copy without changing the field decision."""
    result = check(data)
    rows = []
    for claim, structured in zip(data["claims"], result["claims"]):
        status, observed, reason = _wording(claim, structured)
        rows.append({
            "id": claim["id"],
            "field": claim["field"],
            "status": status,
            "observed": observed,
            "reason": reason,
        })
    result["wording_review"] = rows
    return result


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if len(args) == 2 and args[0] == "--review-copy":
        path = args[1]
        reviewer = review_copy
    elif len(args) == 1:
        path = args[0]
        reviewer = check
    else:
        print("usage: check.py [--review-copy] INPUT.json", file=sys.stderr)
        return 2
    try:
        result = reviewer(load(path))
        print(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
        return 0
    except (OSError, ValueError, TypeError, json.JSONDecodeError, RecursionError):
        print("invalid claim input", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
