"""Paired regression checks for the five local CLIs.

These tests run each checker as a subprocess against a temporary JSON receipt.
They intentionally perturb the evidence and assert the resulting
decision plus the evidence that explains it. No project or fixture code is run.
"""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class FieldRegressionTests(unittest.TestCase):
    def run_check(self, skill, sample, mutate=None):
        source = ROOT / "skills" / skill / "examples" / sample
        data = json.loads(source.read_text(encoding="utf-8"))
        if mutate:
            before = self.run_check(skill, sample)
            self.assertEqual(
                before,
                json.loads((ROOT / "docs" / "results.json").read_bytes())[skill][
                    Path(sample).stem
                ],
            )
            mutate(data)
        with tempfile.TemporaryDirectory() as tmp:
            if skill == "restore-drill":
                fixture = Path(tmp) / "examples"
                shutil.copytree(source.parent, fixture)
                path = fixture / "case.json"
            else:
                path = Path(tmp) / "case.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            proc = subprocess.run(
                [
                    sys.executable,
                    "-I",
                    "-B",
                    str(ROOT / "skills" / skill / "scripts" / "check.py"),
                    str(path),
                ],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=False,
                timeout=15,
            )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads(proc.stdout)

    # Claim-match: a SKU mismatch is a hard rejection; missing image evidence is review.
    def test_claim_value_perturbation_rejects(self):
        result = self.run_check(
            "claim-match",
            "ready.json",
            lambda data: data["claims"][0].update({"value": "500"}),
        )
        self.assertEqual(result["decision"], "reject")
        claim = result["claims"][0]
        self.assertEqual(claim["status"], "contradicted")
        self.assertEqual(claim["recorded"], "450")
        self.assertIn("value differs", claim["reason"])

    def test_claim_image_evidence_perturbation_requires_review(self):
        def remove_same_sku_image_evidence(data):
            data["images"][0]["visible"] = ["closed cup"]

        result = self.run_check(
            "claim-match", "ready.json", remove_same_sku_image_evidence
        )
        self.assertEqual(result["decision"], "review")
        claim = result["claims"][1]
        self.assertEqual(claim["status"], "unverified")
        self.assertIn("same-SKU visible", claim["reason"])

    # Cut-credits: active unreviewed media blocks handoff; reverting the shot removes the delta.
    def test_cut_unreviewed_active_asset_requires_review(self):
        result = self.run_check(
            "cut-credits",
            "ready.json",
            lambda data: data["assets"][0].update({"reviewed": False}),
        )
        self.assertEqual(result["decision"], "review_required")
        self.assertEqual(result["unreviewed_assets"], ["a"])
        self.assertEqual(result["active_assets"], ["a"])

    def test_cut_reverting_selected_shot_clears_change_receipt(self):
        result = self.run_check(
            "cut-credits",
            "other.json",
            lambda data: data["selected"].update({"s01": "s01_a"}),
        )
        self.assertEqual(result["decision"], "ready")
        self.assertEqual(result["changed_shots"], [])
        self.assertEqual(result["credit_delta"]["added"], [])

    # Idea-gate: the denominator is decided observations, while uncertainty is a separate gate.
    def test_idea_all_observations_not_used_stops_pilot(self):
        def remove_success_evidence(data):
            for row in data["observations"]:
                row["behavior"] = "not_used"

        result = self.run_check("idea-gate", "ready.json", remove_success_evidence)
        self.assertEqual(result["decision"], "stop")
        self.assertEqual(result["metrics"]["decided"], 4)
        self.assertEqual(result["metrics"]["used"], 0)
        self.assertEqual(result["metrics"]["success_rate"], 0.0)

    def test_idea_unclear_observations_do_not_enter_denominator(self):
        def make_unclear(data):
            for row in data["observations"]:
                row["behavior"] = "unclear"

        result = self.run_check("idea-gate", "ready.json", make_unclear)
        self.assertEqual(result["decision"], "unclear")
        self.assertEqual(result["metrics"]["decided"], 0)
        self.assertEqual(result["metrics"]["unclear"], 4)
        self.assertIsNone(result["metrics"]["success_rate"])

    # Restore-drill: a green file inventory still fails when an entry dependency is absent.
    def test_restore_missing_dependency_is_repair(self):
        result = self.run_check(
            "restore-drill",
            "ready.json",
            lambda data: data["entrypoints"][0]["requires"].append(
                "project/assets/legend.txt"
            ),
        )
        self.assertEqual(result["decision"], "repair")
        self.assertEqual(result["manifest"]["mismatched"], [])
        self.assertEqual(
            result["entrypoints"]["missing"], ["project/assets/legend.txt"]
        )
        self.assertEqual(result["runnable"], [])

    def test_restore_ready_pair_is_runnable(self):
        result = self.run_check(
            "restore-drill",
            "other.json",
            lambda data: data.update(manifest="ready-inventory.json"),
        )
        self.assertEqual(result["decision"], "ready")
        self.assertEqual(result["entrypoints"]["missing"], [])
        self.assertEqual(result["manifest"]["restored"], 3)
        self.assertEqual(result["runnable"], ["export"])

    # Signal-panel: confirmation at the expiry boundary is rejected; touch failure cancels a hold.
    def test_signal_expiry_boundary_is_not_confirmed(self):
        def move_confirmation_to_expiry(data):
            data["timeout_ms"] = 10000
            data["events"][-1]["at"] = data["events"][-2]["expires_at"]

        result = self.run_check(
            "signal-panel", "ready.json", move_confirmation_to_expiry
        )
        self.assertEqual(result["decision"], "confirmation_expired")
        self.assertEqual(len(result["evidence"]["expired_confirmations"]), 1)
        self.assertTrue(result["evidence"]["no_auto_resend"])

    def test_signal_touch_failure_rejects_followup_press(self):
        def inject_touch_failure(data):
            events = data["events"]
            events.insert(
                -2,
                {
                    "seq": 9,
                    "kind": "touch_read",
                    "slot": "AG00",
                    "at": 150,
                    "ok": False,
                },
            )
            events[-2]["seq"] = 10
            events[-1]["seq"] = 11
            events.insert(
                -1,
                {
                    "seq": 10,
                    "kind": "press_start",
                    "slot": "AG00",
                    "at": 200,
                    "press_id": "after-touch-failure",
                    "expires_at": 1000,
                },
            )
            events[-2]["seq"] = 11
            events[-1]["seq"] = 12

        result = self.run_check("signal-panel", "ready.json", inject_touch_failure)
        self.assertEqual(result["decision"], "recovery_required")
        issue_types = {issue["type"] for issue in result["evidence"]["issues"]}
        self.assertIn("touch_read_failed", issue_types)
        self.assertTrue(result["evidence"]["rejected_operation"])


if __name__ == "__main__":
    unittest.main()
