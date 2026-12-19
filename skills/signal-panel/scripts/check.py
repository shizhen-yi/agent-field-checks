#!/usr/bin/env python3
"""Replay a six-slot Agent status panel without touching hardware."""

import json
import sys
from pathlib import Path

SLOTS = ("AG00", "AG01", "AG02", "AG03", "AG04", "AG05")
KINDS = {
    "heartbeat",
    "heartbeat_timeout",
    "touch_read",
    "press_start",
    "reconnect",
    "redraw",
    "confirm",
}


def fail(message="invalid signal-panel input"):
    raise ValueError(message)


def text(value, name):
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        fail(name)
    return value


def integer(value, name):
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        fail(name)
    return value


def no_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            fail("duplicate JSON key")
        result[key] = value
    return result


def reject_constant(value):
    fail("non-finite number")


def load(path):
    return json.loads(
        Path(path).read_text(encoding="utf-8"),
        object_pairs_hook=no_duplicates,
        parse_constant=reject_constant,
    )


def snapshot(states):
    return {
        sid: {
            "online": state["online"],
            "touch_ok": state["touch_ok"],
            "held": state["held"] is not None,
            "redraws": state["redraws"],
        }
        for sid, state in states.items()
    }


def check(data):
    if not isinstance(data, dict) or set(data) != {"slots", "events", "timeout_ms"}:
        fail("top-level shape")
    if not isinstance(data["slots"], list) or len(data["slots"]) != len(SLOTS):
        fail("six slots required")
    slot_ids = []
    for slot in data["slots"]:
        if not isinstance(slot, dict) or set(slot) != {"id", "label"}:
            fail("slot shape")
        sid = text(slot["id"], "slot id")
        text(slot["label"], "slot label")
        if sid in slot_ids or sid not in SLOTS:
            fail("slot ids")
        slot_ids.append(sid)
    if tuple(slot_ids) != SLOTS:
        fail("six ordered slots required")
    timeout = integer(data["timeout_ms"], "timeout_ms")
    if timeout <= 0 or not isinstance(data["events"], list):
        fail("timeout or events")

    states = {
        sid: {
            "online": False,
            "last_heartbeat": None,
            "touch_ok": True,
            "held": None,
            "redraws": 0,
            "retired": set(),
        }
        for sid in SLOTS
    }
    previous_at = -1
    previous_seq = 0
    replay = []
    issues = []
    expired = []
    rejected = False

    for event in data["events"]:
        if not isinstance(event, dict) or not {"seq", "kind", "slot", "at"} <= set(
            event
        ):
            fail("event shape")
        if set(event) - {"seq", "kind", "slot", "at", "ok", "press_id", "expires_at"}:
            fail("unknown event field")
        seq = integer(event["seq"], "sequence")
        if seq <= previous_seq:
            fail("sequence must increase")
        previous_seq = seq
        kind = text(event["kind"], "kind")
        slot = text(event["slot"], "slot")
        if kind not in KINDS or slot not in states:
            fail("kind or slot")
        at = integer(event["at"], "at")
        if at < previous_at:
            fail("events must be chronological")
        previous_at = at
        required = {
            "heartbeat": set(),
            "heartbeat_timeout": set(),
            "touch_read": {"ok"},
            "press_start": {"press_id", "expires_at"},
            "reconnect": set(),
            "redraw": set(),
            "confirm": {"press_id"},
        }[kind]
        if set(event) != {"seq", "kind", "slot", "at"} | required:
            fail("event fields")

        # Advance every slot's clock before handling this event. At the exact
        # deadline, the old connection and held action are already stale.
        for sid, state in states.items():
            if (
                state["online"]
                and not (slot == sid and kind == "heartbeat_timeout")
                and state["last_heartbeat"] is not None
                and at - state["last_heartbeat"] >= timeout
            ):
                state["online"] = False
                if state["held"] is not None:
                    state["retired"].add(state["held"]["press_id"])
                    state["held"] = None
                    issues.append(
                        {
                            "slot": sid,
                            "type": "implicit_timeout_canceled_hold",
                            "at": at,
                        }
                    )
                else:
                    issues.append(
                        {"slot": sid, "type": "implicit_heartbeat_timeout", "at": at}
                    )

            held = state["held"]
            confirming = (
                slot == sid
                and kind == "confirm"
                and held
                and event.get("press_id") == held["press_id"]
            )
            if held and at >= held["expires_at"] and not confirming:
                state["held"] = None
                issues.append({"slot": sid, "type": "press_expired", "at": at})

        state = states[slot]
        accepted = True
        reason = ""
        if kind == "heartbeat":
            state["online"] = True
            state["last_heartbeat"] = at
        elif kind == "heartbeat_timeout":
            if (
                state["last_heartbeat"] is None
                or at - state["last_heartbeat"] < timeout
            ):
                fail("timeout before heartbeat deadline")
            state["online"] = False
            if state["held"] is not None:
                state["retired"].add(state["held"]["press_id"])
                state["held"] = None
            issues.append({"slot": slot, "type": "heartbeat_timeout", "at": at})
            reason = "heartbeat timeout; slot marked offline"
        elif kind == "touch_read":
            if not isinstance(event["ok"], bool):
                fail("touch ok")
            state["touch_ok"] = event["ok"]
            if not event["ok"]:
                if state["held"] is not None:
                    state["retired"].add(state["held"]["press_id"])
                    state["held"] = None
                issues.append({"slot": slot, "type": "touch_read_failed", "at": at})
                reason = "touch read failed; held action canceled"
        elif kind == "press_start":
            press_id = text(event["press_id"], "press_id")
            expires = integer(event["expires_at"], "expires_at")
            if expires <= at:
                fail("press expiry")
            if press_id in state["retired"]:
                accepted = False
                reason = "press rejected: retired press_id cannot be reused"
            elif state["held"] is not None:
                accepted = False
                reason = "another press is active"
            elif not state["online"] or not state["touch_ok"]:
                accepted = False
                reason = "press rejected while slot is offline or touch is unavailable"
            else:
                state["held"] = {"press_id": press_id, "expires_at": expires}
            # Every press identifier is single-use, including denied attempts.
            state["retired"].add(press_id)
        elif kind == "reconnect":
            state["online"] = True
            state["last_heartbeat"] = at
            canceled = state["held"] is not None
            state["held"] = None
            issues.append(
                {
                    "slot": slot,
                    "type": "reconnect_canceled_hold" if canceled else "reconnect",
                    "at": at,
                }
            )
            reason = (
                "reconnect canceled held action" if canceled else "connection restored"
            ) + ", no automatic resend"
        elif kind == "redraw":
            state["redraws"] += 1
            reason = "state redrawn from replayed evidence"
        elif kind == "confirm":
            press_id = text(event["press_id"], "press_id")
            held = state["held"]
            if held is None or held["press_id"] != press_id:
                accepted = False
                reason = "confirmation rejected: no matching active action"
            elif at >= held["expires_at"]:
                accepted = False
                expired.append({"slot": slot, "press_id": press_id, "at": at})
                reason = "confirmation rejected: action expired; not resent"
                state["retired"].add(press_id)
                state["held"] = None
            else:
                state["held"] = None
                reason = "confirmation accepted in simulation"
        if not accepted:
            rejected = True
        replay.append(
            {
                "seq": seq,
                "at": at,
                "kind": kind,
                "slot": slot,
                "accepted": accepted,
                "reason": reason,
                "snapshot": snapshot(states),
            }
        )

    if not replay:
        fail("at least one event required")
    decision = (
        "confirmation_expired"
        if expired
        else ("recovery_required" if issues or rejected else "ready")
    )
    evidence = {
        "issues": issues,
        "expired_confirmations": expired,
        "rejected_operation": rejected,
        "no_auto_resend": True,
        "simulated_only": True,
        "hardware_connected": False,
    }
    return {
        "decision": decision,
        "events": replay,
        "final": snapshot(states),
        "evidence": evidence,
    }


def main():
    try:
        if len(sys.argv) != 2:
            fail("one JSON path required")
        print(
            json.dumps(
                check(load(sys.argv[1])),
                ensure_ascii=False,
                separators=(",", ":"),
                allow_nan=False,
            )
        )
        return 0
    except (OSError, ValueError, TypeError, json.JSONDecodeError, RecursionError):
        print("invalid signal-panel input", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
