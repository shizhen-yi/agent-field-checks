"""Counts for a shared title must hold for each offer on the same basis."""

import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1] / "skills" / "claim-match"
SCRIPT = ROOT / "scripts" / "pack.py"
SAMPLE = ROOT / "examples" / "pack.json"
spec = importlib.util.spec_from_file_location("pack_check", SCRIPT)
pack = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pack)


class PackTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(SAMPLE.read_text(encoding="utf-8"))
        self.small, self.large = self.data["offers"]
        self.tips, self.bag, self.palette = self.data["claims"]

    def check(self, *claims):
        return pack.check(dict(self.data, claims=list(claims)))

    def test_shared_examples(self):
        report = pack.check(self.data)
        self.assertEqual(report["decision"], "reject")
        self.assertEqual([c["decision"] for c in report["claims"]], ["ready", "ready", "reject"])
        tip_rows = report["claims"][0]["offers"]
        self.assertEqual([r["required"] for r in tip_rows], [2, 10])
        self.assertEqual([r["observed"] for r in tip_rows], [2, 10])

    def test_one_pouch_per_pack_is_not_one_per_pen(self):
        self.assertEqual(self.check(self.bag)["decision"], "ready")
        self.assertEqual(self.check(dict(self.bag, basis="unit"))["decision"], "reject")

    def test_nine_tips_for_five_pens_does_not_round_up(self):
        self.large["contents"]["tip"] = 9
        self.large["total"] = 16
        result = self.check(self.tips)
        self.assertEqual(result["decision"], "reject")
        self.assertEqual(result["claims"][0]["offers"][1]["observed"], 9)

    def test_incomplete_list_cannot_rule_out_a_palette(self):
        self.small["complete"] = False
        result = self.check(self.palette)
        self.assertEqual(result["decision"], "review")
        self.assertIsNone(result["claims"][0]["offers"][0]["observed"])
        self.assertEqual(self.check(self.tips)["decision"], "ready")

    def test_exact_zero_and_missing_are_different(self):
        absent = dict(self.palette, item="battery", count=0)
        self.assertEqual(self.check(absent)["decision"], "ready")
        self.small["complete"] = False
        self.assertEqual(self.check(absent)["decision"], "review")
        self.small["contents"]["battery"] = 0
        self.assertEqual(self.check(absent)["decision"], "ready")

    def test_inconsistent_total_is_not_reliable_evidence(self):
        self.small["total"] = 5
        report = self.check(self.palette)
        self.assertEqual(report["decision"], "review")
        self.assertEqual(report["total_conflicts"], [
            {"offer": "Starter", "listed": 4, "declared": 5}
        ])
        self.small.update(complete=False, total=3)
        self.assertEqual(self.check(self.bag)["decision"], "review")

    def test_known_contradiction_wins_over_an_unknown(self):
        self.small["complete"] = False
        self.large["contents"]["palette"] = 2
        self.large["total"] = 18
        result = self.check(self.palette)
        self.assertEqual(result["decision"], "reject")
        self.assertEqual([r["decision"] for r in result["claims"][0]["offers"]],
                         ["review", "reject"])

    def test_same_name_different_case_is_not_silently_merged(self):
        self.assertEqual(self.check(dict(self.bag, item="Pouch"))["decision"], "reject")

    def test_invalid_records(self):
        for change in (dict(units=True), dict(complete=0), dict(contents={"tip": 2.0}),
                       dict(contents={"tip": -2}), dict(total=True), dict(id="Set"),
                       dict(id=" "), dict(units=0), dict(photo="not a packing list")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                pack.check(dict(self.data, offers=[dict(self.small, **change), self.large]))
        for change in (dict(basis="tray"), dict(count=None), dict(count=False),
                       dict(count=-1), dict(id=self.bag["id"])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.check(dict(self.tips, **change), self.bag)

    def test_cli_rejects_duplicate_keys_and_omits_private_input(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "private.json"
            raw = SAMPLE.read_bytes().replace(b'"tip": 2', b'"tip": 9, "tip": 2')
            path.write_bytes(raw)
            process = subprocess.run([sys.executable, "-I", str(SCRIPT), str(path)],
                                     capture_output=True)
            self.assertEqual((process.returncode, process.stdout), (2, b""))
            self.assertIn(b"Invalid packing list", process.stderr)
            self.assertNotIn(b"private.json", process.stderr)
            self.assertEqual(path.read_bytes(), raw)
