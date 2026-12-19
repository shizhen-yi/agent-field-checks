import copy
import importlib.util
import json
import subprocess
import tempfile
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).parents[1]
SKILL = ROOT / "skills" / "cut-credits"
spec = importlib.util.spec_from_file_location(
    "cut_credits_check", SKILL / "scripts" / "check.py"
)
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


def fixture(name):
    return json.loads((SKILL / "examples" / name).read_text(encoding="utf-8"))


class CutCreditsTests(unittest.TestCase):
    def test_ready_example(self):
        result = checker.check(fixture("ready.json"))
        self.assertEqual(result["decision"], "ready")
        self.assertEqual(result["unreviewed_assets"], [])

    def test_demo_requires_review_for_new_active_asset(self):
        result = checker.check(fixture("demo.json"))
        self.assertEqual(result["decision"], "review_required")
        self.assertEqual(result["unreviewed_assets"], ["bridge_new"])
        self.assertEqual(
            result["changed_shots"], [{"shot": "s01", "from": "s01_a", "to": "s01_b"}]
        )

    def test_replacement_keeps_shared_music_and_retires_old_still(self):
        result = checker.check(fixture("other.json"))
        self.assertEqual(result["decision"], "changes_detected")
        self.assertEqual(
            result["credit_delta"]["retained"],
            [{"source": "studio score", "credit": "River Score / L. Chen"}],
        )
        self.assertEqual(
            result["credit_delta"]["removed"],
            [{"source": "synthetic frame", "credit": "Synthetic frame"}],
        )
        self.assertEqual(result["credit_delta"]["added"][0]["source"], "studio stills")

    def test_replacement_with_same_credit_line(self):
        data = fixture("other.json")
        data["assets"][2].update(credit="Synthetic frame", source="synthetic frame")
        delta = checker.check(data)["credit_delta"]
        self.assertEqual(delta["added"], [])
        self.assertEqual(delta["removed"], [])
        self.assertEqual(len(delta["retained"]), 2)

    def test_duplicate_selected_key_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "input.json"
            p.write_text('{"selected":{"s":"v1","s":"v2"}}')
            with self.assertRaises(ValueError):
                checker.load(p)

    def test_empty_cut_is_invalid(self):
        with self.assertRaises(ValueError):
            checker.check(dict(shots=[], assets=[], selected={}))

    def test_changed_all_reviewed_is_distinct(self):
        data = fixture("ready.json")
        data["shots"][0]["versions"].append(
            {"id": "v3", "file": "opening-v3.mp4", "assets": ["a"], "revision": 3}
        )
        data["selected"]["s"] = "v3"
        result = checker.check(data)
        self.assertEqual(result["decision"], "changes_detected")

    def test_shared_asset_is_emitted_once_with_both_usage(self):
        data = fixture("ready.json")
        data["shots"].append(copy.deepcopy(data["shots"][0]))
        data["shots"][1]["id"] = "end"
        data["selected"]["end"] = "v"
        data["baseline"]["end"] = "v"
        result = checker.check(data)
        self.assertEqual(result["credits"][0]["assets"], ["a"])

    def test_duplicate_asset_id_rejected(self):
        data = fixture("ready.json")
        data["assets"].append(copy.deepcopy(data["assets"][0]))
        with self.assertRaises(ValueError):
            checker.check(data)

    def test_dangling_asset_rejected(self):
        data = fixture("ready.json")
        data["shots"][0]["versions"][0]["assets"] = ["missing"]
        with self.assertRaises(ValueError):
            checker.check(data)

    def test_duplicate_version_id_rejected(self):
        data = fixture("ready.json")
        data["shots"][0]["versions"].append(
            copy.deepcopy(data["shots"][0]["versions"][0])
        )
        with self.assertRaises(ValueError):
            checker.check(data)

    def test_duplicate_asset_reference_rejected(self):
        data = fixture("ready.json")
        data["shots"][0]["versions"][0]["assets"] = ["a", "a"]
        with self.assertRaises(ValueError):
            checker.check(data)

    def test_selected_version_rejected(self):
        data = fixture("ready.json")
        data["selected"]["s"] = "nope"
        with self.assertRaises(ValueError):
            checker.check(data)

    def test_selected_shot_mismatch_rejected(self):
        data = fixture("ready.json")
        data["selected"]["ghost"] = "v"
        with self.assertRaises(ValueError):
            checker.check(data)

    def test_duplicate_shot_id_rejected(self):
        data = fixture("ready.json")
        data["shots"].append(copy.deepcopy(data["shots"][0]))
        with self.assertRaises(ValueError):
            checker.check(data)

    def test_invalid_reviewed_type_rejected(self):
        data = fixture("ready.json")
        data["assets"][0]["reviewed"] = "yes"
        with self.assertRaises(ValueError):
            checker.check(data)

    def test_unsafe_filename_rejected(self):
        data = fixture("ready.json")
        data["shots"][0]["versions"][0]["file"] = "../opening.mp4"
        with self.assertRaises(ValueError):
            checker.check(data)

    def test_bad_revision_rejected(self):
        data = fixture("ready.json")
        data["shots"][0]["versions"][0]["revision"] = True
        with self.assertRaises(ValueError):
            checker.check(data)

    def test_cli_bad_json_is_nonzero(self):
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
