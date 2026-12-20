#!/usr/bin/env python3
"""Validate a minimal cut handoff and rebuild active credits."""

import json
import sys
import unicodedata
from html import escape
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


# Recognize full field values only. Never normalize the actual credit pairs.
_PENDING = {
    "pending", "tbd", "to be confirmed", "to be determined", "placeholder",
    "未填写", "待补", "待定", "待确认", "待核对", "待核实", "待填写",
}
for _noun in ("source", "credit", "attribution", "license"):
    for _state in ("pending", "tbd", "unknown"):
        _PENDING.add(f"{_noun} {_state}")
        _PENDING.add(f"{_state} {_noun}")
for _noun in ("来源", "署名", "授权"):
    for _state in ("待补", "待定", "待确认", "待核对", "待核实", "待填写"):
        _PENDING.add(_noun + _state)


def review_reasons(asset):
    reasons = [] if asset["reviewed"] else ["not_reviewed"]
    for key in ("source", "credit"):
        normalized = unicodedata.normalize("NFKC", asset[key]).casefold()
        if " ".join(normalized.split()) in _PENDING:
            reasons.append(key + "_placeholder")
    return reasons


def explain_cut(data, assets, pending):
    """Trace two complete cut selections without treating other candidates as uses."""
    current = {}
    previous = {}
    using = {}
    baseline = data.get("baseline")
    for shot in data["shots"]:
        sid = shot["id"]
        versions = {v["id"]: v["assets"] for v in shot["versions"]}
        for selection, index in ((data["selected"], current), (baseline, previous)):
            if selection is None:
                continue
            for aid in versions[selection[sid]]:
                asset = assets[aid]
                pair = asset["source"], asset["credit"]
                # Dicts preserve first use order and deduplicate within each shot.
                index.setdefault(pair, {})[sid] = None
                if index is current:
                    using.setdefault(aid, []).append(sid)

    lines = []
    for source, credit in dict.fromkeys([*current, *previous]):
        pair = source, credit
        if baseline is None:
            state = "current"
        elif pair not in current:
            state = "removed"
        elif pair in previous:
            state = "retained"
        else:
            state = "added"
        lines.append({
            "source": source, "credit": credit, "status": state,
            "current_shots": list(current.get(pair, {})),
            "previous_shots": None if baseline is None else list(previous.get(pair, {})),
        })
    issues = [
        {"asset": aid, "shots": using[aid], "reasons": review_reasons(assets[aid])}
        for aid in pending
    ]
    # A pasted credit must fit on one line. Reject the whole draft on a hold.
    if issues:
        block = "review_required"
    elif not current:
        block = "no_active_credits"
    elif any(unicodedata.category(ch) in {"Cc", "Cs", "Zl", "Zp"}
             for _, name in current for ch in name):
        block = "unsafe_credit_line"
    else:
        block = None
    return {"lines": lines, "issues": issues, "text_blocked_by": block}


def credit_text(result):
    info = result["explanation"]
    if info["text_blocked_by"]:
        return None
    return "".join(line["credit"] + "\n" for line in info["lines"] if line["current_shots"])



def check(data, *, explain=False):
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
    unreviewed = sorted(aid for aid in active_assets if review_reasons(assets[aid]))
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
    result = {
        "decision": decision,
        "selected": details,
        "changed_shots": changed,
        "active_assets": sorted(active_assets),
        "unreviewed_assets": unreviewed,
        "credits": credits,
        "credit_delta": delta,
    }
    if explain:
        result["explanation"] = explain_cut(data, assets, unreviewed)
    return result


def review_body(result, zh=False):
    """Script-free markup shared by printable reports and the fictional examples."""
    def tr(en, cn):
        return cn if zh else en

    info = result["explanation"]
    reason_labels = {
        "not_reviewed": tr("review unchecked", "未勾选复核"),
        "source_placeholder": tr("source still pending", "来源仍待核实"),
        "credit_placeholder": tr("credit still pending", "署名仍待核实"),
    }
    labels = {
        "added": tr("Added", "新增"), "removed": tr("Removed", "移除"),
        "retained": tr("Kept", "保留"), "current": tr("Current", "当前"),
    }
    blocks = {
        "review_required": tr("Check these entries", "请复核以下记录"),
        "no_active_credits": tr("No active credits listed", "没有列出当前署名"),
        "unsafe_credit_line": tr("Check line breaks or control characters", "请检查署名里的换行或控制字符"),
    }
    def shots(ids):
        if ids is None:
            return tr("No baseline", "无基线")
        return " · ".join(f"<bdi>{escape(s)}</bdi>" for s in ids) or "—"

    hold = info["text_blocked_by"]
    heading = blocks[hold] if hold else tr("Draft available", "可导出草稿")
    state = "hold" if hold else "clear"
    parts = [f'<section class="status {state}"><h2>{heading}</h2>']
    for issue in info["issues"]:
        reasons = tr(", ", "、").join(reason_labels[r] for r in issue["reasons"])
        parts.append(f'<p>{shots(issue["shots"])} · <bdi>{escape(issue["asset"])}</bdi> · {reasons}</p>')
    if result["credit_delta"] is None:
        parts.append("<p>" + tr("Current shots only. No baseline supplied.", "未提供基线，仅核对当前镜头。") + "</p>")
    parts.append("</section>")
    parts.append('<table><thead><tr>' + "".join(f'<th scope="col">{t}</th>' for t in (
        tr("Credit / source", "署名 / 来源"), tr("Before", "原版"),
        tr("Now", "现在"), tr("Line", "变化"),
    )) + "</tr></thead><tbody>")
    for line in info["lines"]:
        status = line["status"]
        parts.append(
            f'<tr class="{status}"><th scope="row"><bdi>{escape(line["credit"])}</bdi>'
            f'<small><bdi>{escape(line["source"])}</bdi></small></th>'
            f'<td>{shots(line["previous_shots"])}</td><td>{shots(line["current_shots"])}</td>'
            f'<td>{labels[status]}</td></tr>'
        )
    parts.append("</tbody></table>")
    note = tr("Check the underlying records and permissions before use.",
              "交付前请另行核实记录和素材授权。")
    if hold:
        note = tr("Text export is on hold. ", "暂停导出文字。") + note
    parts.append(f'<p class="note">{note}</p>')
    return "\n".join(parts)


def report(result, zh=False):
    lang, title = ("zh-CN", "片尾署名核对") if zh else ("en", "End credit review")
    style = Path(__file__).with_name("review.css").read_text(encoding="utf-8")
    return f"""<!doctype html>
<html lang="{lang}"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>{title} · Cut Credits</title>
<style>{style}</style>
</head><body><main>
<header>Cut Credits</header>
<h1>{title}</h1>
{review_body(result, zh)}
</main></body></html>
"""


def main():
    try:
        argv = sys.argv[1:]
        options = {"--explain", "--credits", "--review", "--review-zh"}
        if len(argv) == 1 and argv[0] not in options:
            mode, path = None, argv[0]
        elif len(argv) == 2 and argv[0] in options:
            mode, path = argv
        else:
            fail("one JSON path required")
        result = check(load(path), explain=mode is not None)
        if mode == "--credits":
            body = credit_text(result)
            if body is None:
                print(result["explanation"]["text_blocked_by"], file=sys.stderr)
                return 1
        elif mode in ("--review", "--review-zh"):
            body = report(result, zh=mode == "--review-zh")
        else:
            body = json.dumps(result, ensure_ascii=False, separators=(",", ":")) + "\n"
        sys.stdout.buffer.write(body.encode("utf-8"))
        return 0
    except (OSError, ValueError, TypeError, RecursionError):
        print("invalid cut-credits input", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
