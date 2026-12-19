#!/usr/bin/env python3
"""Validate a minimal cut handoff and rebuild active credits."""

import json
import sys
from pathlib import Path


def fail(message="invalid cut-credits input"):
    raise ValueError(message)


def text(value, name):
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        fail(name)
    return value


def load(path):
    def pairs(items):
        result = dict(items)
        if len(result) != len(items):
            fail("duplicate JSON key")
        return result

    return json.loads(
        Path(path).read_text(encoding="utf-8"),
        object_pairs_hook=pairs,
        parse_constant=lambda _: fail(),
    )


def safe_file(value):
    text(value, "file")
    if (
        ".." in value
        or "/" in value
        or "\\" in value
        or any(ord(c) < 32 for c in value)
    ):
        fail("unsafe file")


def check(data):
    if not isinstance(data, dict) or set(data) not in (
        {"shots", "assets", "selected"},
        {"shots", "assets", "selected", "baseline"},
    ):
        fail()
    if not isinstance(data["assets"], list):
        fail("assets")
    assets = {}
    for asset in data["assets"]:
        if not isinstance(asset, dict) or set(asset) != {
            "id",
            "label",
            "source",
            "credit",
            "reviewed",
        }:
            fail("asset shape")
        aid = text(asset["id"], "asset id")
        if aid in assets or not isinstance(asset["reviewed"], bool):
            fail("duplicate asset or reviewed type")
        for key in ("label", "source", "credit"):
            text(asset[key], key)
        assets[aid] = asset
    if (
        not data["shots"]
        or not isinstance(data["shots"], list)
        or not isinstance(data["selected"], dict)
    ):
        fail("shots or selected")
    selected = data["selected"]
    if any(
        not isinstance(key, str) or not isinstance(value, str)
        for key, value in selected.items()
    ):
        fail("selected map")
    seen_shots = set()
    active_assets = set()
    details = []
    changed = []
    baseline = data.get("baseline")
    if "baseline" in data:
        if not isinstance(baseline, dict) or any(
            not isinstance(key, str) or not isinstance(value, str)
            for key, value in baseline.items()
        ):
            fail("baseline map")
    for shot in data["shots"]:
        if not isinstance(shot, dict) or set(shot) != {"id", "title", "versions"}:
            fail("shot shape")
        sid = text(shot["id"], "shot id")
        if (
            sid in seen_shots
            or sid not in selected
            or not isinstance(shot["versions"], list)
        ):
            fail("shot selection")
        seen_shots.add(sid)
        text(shot["title"], "title")
        versions = {}
        for version in shot["versions"]:
            if not isinstance(version, dict) or set(version) != {
                "id",
                "file",
                "assets",
                "revision",
            }:
                fail("version shape")
            vid = text(version["id"], "version id")
            if vid in versions:
                fail("duplicate version id")
            safe_file(version["file"])
            if (
                not isinstance(version["revision"], int)
                or isinstance(version["revision"], bool)
                or version["revision"] < 1
            ):
                fail("revision")
            if not isinstance(version["assets"], list) or any(
                not isinstance(aid, str) for aid in version["assets"]
            ):
                fail("version assets")
            if len(version["assets"]) != len(set(version["assets"])):
                fail("duplicate version asset")
            for aid in version["assets"]:
                if aid not in assets:
                    fail("dangling asset")
            versions[vid] = version
        chosen = selected[sid]
        if chosen not in versions:
            fail("selected version missing")
        chosen_version = versions[chosen]
        active_assets.update(chosen_version["assets"])
        details.append(
            {
                "shot": sid,
                "version": chosen,
                "file": chosen_version["file"],
                "assets": chosen_version["assets"],
            }
        )
        if baseline is not None and sid in baseline and baseline[sid] != chosen:
            changed.append({"shot": sid, "from": baseline[sid], "to": chosen})
    if seen_shots != set(selected):
        fail("selected shot missing")
    if baseline is not None:
        if set(baseline) != seen_shots:
            fail("baseline shot missing")
        by_shot = {shot["id"]: shot for shot in data["shots"]}
        for sid, version_id in baseline.items():
            if version_id not in {
                version["id"] for version in by_shot[sid]["versions"]
            }:
                fail("baseline version missing")
    previous = set()
    if baseline is not None:
        for shot in data["shots"]:
            for version in shot["versions"]:
                if version["id"] == baseline[shot["id"]]:
                    previous.update(version["assets"])

    def lines(ids):
        return {(assets[key]["source"], assets[key]["credit"]) for key in ids}

    def describe(keys):
        return [{"source": src, "credit": name} for src, name in sorted(keys)]

    delta = (
        None
        if baseline is None
        else {
            "added": describe(lines(active_assets) - lines(previous)),
            "removed": describe(lines(previous) - lines(active_assets)),
            "retained": describe(lines(active_assets) & lines(previous)),
        }
    )
    unreviewed = sorted(aid for aid in active_assets if not assets[aid]["reviewed"])
    credit_map = {}
    for aid in active_assets:
        asset = assets[aid]
        credit_map.setdefault((asset["source"], asset["credit"]), []).append(aid)
    credits = [
        {"source": source, "credit": credit, "assets": sorted(asset_ids)}
        for (source, credit), asset_ids in sorted(credit_map.items())
    ]
    if unreviewed:
        decision = "review_required"
    elif baseline is not None and changed:
        decision = "changes_detected"
    else:
        decision = "ready"
    return {
        "decision": decision,
        "selected": details,
        "changed_shots": changed,
        "active_assets": sorted(active_assets),
        "unreviewed_assets": unreviewed,
        "credits": credits,
        "credit_delta": delta,
    }


def main():
    try:
        if len(sys.argv) != 2:
            fail("one JSON path required")
        result = check(load(sys.argv[1]))
        print(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
        return 0
    except (OSError, ValueError, TypeError, json.JSONDecodeError, RecursionError):
        print("invalid cut-credits input", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
