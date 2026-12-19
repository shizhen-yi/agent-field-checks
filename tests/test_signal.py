import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).parents[1]
SKILL = ROOT / "skills" / "signal-panel"
spec = importlib.util.spec_from_file_location(
    "signal_check", SKILL / "scripts" / "check.py"
)
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


def fixture(name):
    return json.loads((SKILL / "examples" / name).read_text(encoding="utf-8"))


class SignalPanelTests(unittest.TestCase):
    def test_consumed_and_reconnected_press_ids_stay_invalid(self):
        for kind in ("confirm", "reconnect"):
            data = fixture("ready.json")
            press, end = data["events"][-2:]
            if kind == "reconnect":
                end["kind"] = "reconnect"
                del end["press_id"]
            data["events"].append(dict(press, seq=end["seq"] + 1, at=end["at"] + 1))
            result = checker.check(data)
            self.assertFalse(result["events"][-1]["accepted"])
            self.assertFalse(result["final"]["AG00"]["held"])
            self.assertEqual(result["decision"], "recovery_required")

    def test_expired_hold_clears_during_other_slot_redraw(self):
        data = fixture("other.json")
        data["events"][-1] = {"seq": 3, "kind": "redraw", "slot": "AG05", "at": 200}
        result = checker.check(data)
        self.assertFalse(result["final"]["AG02"]["held"])
        self.assertEqual(result["evidence"]["issues"][0]["type"], "press_expired")

    def test_demo_recovery(self):
        result = checker.check(fixture("demo.json"))
        self.assertEqual(result["decision"], "recovery_required")
        self.assertTrue(result["evidence"]["simulated_only"])
        self.assertTrue(result["final"]["AG00"]["online"])
        self.assertTrue(
            any(
                item["type"] == "heartbeat_timeout"
                for item in result["evidence"]["issues"]
            )
        )

    def test_ready_state(self):
        result = checker.check(fixture("ready.json"))
        self.assertEqual(result["decision"], "ready")
        self.assertFalse(result["evidence"]["hardware_connected"])

    def test_expired_confirmation_state(self):
        result = checker.check(fixture("other.json"))
        self.assertEqual(result["decision"], "confirmation_expired")
        self.assertEqual(len(result["evidence"]["expired_confirmations"]), 1)
        self.assertTrue(result["evidence"]["no_auto_resend"])

    def test_all_six_final_slots_exist(self):
        result = checker.check(fixture("ready.json"))
        self.assertEqual(list(result["final"]), list(checker.SLOTS))

    def test_event_evidence_has_reason(self):
        result = checker.check(fixture("demo.json"))
        self.assertTrue(
            all("accepted" in item and "reason" in item for item in result["events"])
        )

    def test_reconnect_cancels_hold(self):
        data = fixture("ready.json")
        data["events"] = [
            {"seq": 1, "kind": "heartbeat", "slot": "AG00", "at": 0},
            {
                "seq": 2,
                "kind": "press_start",
                "slot": "AG00",
                "at": 1,
                "press_id": "x",
                "expires_at": 20,
            },
            {"seq": 3, "kind": "reconnect", "slot": "AG00", "at": 2},
        ]
        result = checker.check(data)
        self.assertFalse(result["final"]["AG00"]["held"])
        self.assertIn("no automatic resend", result["events"][2]["reason"])

    def test_touch_failure_cancels_hold(self):
        data = fixture("ready.json")
        data["events"] = [
            {"seq": 1, "kind": "heartbeat", "slot": "AG00", "at": 0},
            {
                "seq": 2,
                "kind": "press_start",
                "slot": "AG00",
                "at": 1,
                "press_id": "x",
                "expires_at": 20,
            },
            {"seq": 3, "kind": "touch_read", "slot": "AG00", "at": 2, "ok": False},
        ]
        result = checker.check(data)
        self.assertFalse(result["final"]["AG00"]["held"])
        self.assertEqual(result["decision"], "recovery_required")

    def test_valid_confirmation_consumes_hold(self):
        data = fixture("ready.json")
        data["events"] = [
            {"seq": 1, "kind": "heartbeat", "slot": "AG00", "at": 0},
            {
                "seq": 2,
                "kind": "press_start",
                "slot": "AG00",
                "at": 1,
                "press_id": "x",
                "expires_at": 20,
            },
            {"seq": 3, "kind": "confirm", "slot": "AG00", "at": 2, "press_id": "x"},
        ]
        result = checker.check(data)
        self.assertTrue(result["events"][2]["accepted"])
        self.assertFalse(result["final"]["AG00"]["held"])

    def test_implicit_timeout_rejects_old_confirmation(self):
        data = fixture("ready.json")
        data["events"] = [
            {"seq": 1, "kind": "heartbeat", "slot": "AG00", "at": 0},
            {
                "seq": 2,
                "kind": "press_start",
                "slot": "AG00",
                "at": 1,
                "press_id": "old",
                "expires_at": 100,
            },
            {"seq": 3, "kind": "redraw", "slot": "AG01", "at": 1000},
            {
                "seq": 4,
                "kind": "confirm",
                "slot": "AG00",
                "at": 1001,
                "press_id": "old",
            },
        ]
        result = checker.check(data)
        self.assertFalse(result["events"][-1]["accepted"])
        self.assertNotEqual(result["decision"], "ready")

    def test_expiry_boundary_is_rejected(self):
        data = fixture("ready.json")
        data["events"] = [
            {"seq": 1, "kind": "heartbeat", "slot": "AG00", "at": 0},
            {
                "seq": 2,
                "kind": "press_start",
                "slot": "AG00",
                "at": 1,
                "press_id": "edge",
                "expires_at": 10,
            },
            {"seq": 3, "kind": "confirm", "slot": "AG00", "at": 10, "press_id": "edge"},
        ]
        result = checker.check(data)
        self.assertFalse(result["events"][-1]["accepted"])
        self.assertEqual(result["decision"], "confirmation_expired")

    def test_snapshot_shape_matches_final(self):
        result = checker.check(fixture("ready.json"))
        self.assertEqual(set(result["events"][-1]["snapshot"]), set(result["final"]))
        self.assertEqual(result["events"][-1]["snapshot"], result["final"])

    def test_custom_labels_are_allowed(self):
        data = fixture("ready.json")
        data["slots"][0]["label"] = "指挥屏"
        self.assertEqual(checker.check(data)["decision"], "ready")

    def test_duplicate_key_and_nonfinite_json_rejected(self):
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8") as handle:
            handle.write('{"timeout_ms":1,"timeout_ms":2}')
            handle.flush()
            with self.assertRaises(ValueError):
                checker.load(handle.name)
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8") as handle:
            handle.write('{"timeout_ms":NaN}')
            handle.flush()
            with self.assertRaises(ValueError):
                checker.load(handle.name)

    def test_timeout_requires_elapsed_deadline(self):
        data = fixture("ready.json")
        data["events"] = [
            {"seq": 1, "kind": "heartbeat", "slot": "AG00", "at": 0},
            {"seq": 2, "kind": "heartbeat_timeout", "slot": "AG00", "at": 10},
        ]
        with self.assertRaises(ValueError):
            checker.check(data)

    def test_duplicate_sequence_rejected(self):
        data = fixture("ready.json")
        data["events"][1]["seq"] = data["events"][0]["seq"]
        with self.assertRaises(ValueError):
            checker.check(data)

    def test_non_chronological_events_rejected(self):
        data = fixture("ready.json")
        data["events"][1]["at"] = -1
        with self.assertRaises(ValueError):
            checker.check(data)

    def test_unknown_slot_rejected(self):
        data = fixture("ready.json")
        data["events"][0]["slot"] = "AG99"
        with self.assertRaises(ValueError):
            checker.check(data)

    def test_wrong_slot_order_rejected(self):
        data = fixture("ready.json")
        data["slots"] = list(reversed(data["slots"]))
        with self.assertRaises(ValueError):
            checker.check(data)

    def test_extra_event_field_rejected(self):
        data = fixture("ready.json")
        data["events"][0]["extra"] = True
        with self.assertRaises(ValueError):
            checker.check(data)

    def test_cli_bad_input_nonzero(self):
        result = subprocess.run(
            [
                sys.executable,
                str(SKILL / "scripts" / "check.py"),
                str(SKILL / "examples" / "missing.json"),
            ],
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()
