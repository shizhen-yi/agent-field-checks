import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).parents[1]
SCRIPT = ROOT / "skills/claim-match/scripts/check.py"
EX = ROOT / "skills/claim-match/examples"
spec = importlib.util.spec_from_file_location("claim_check", SCRIPT)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class ClaimMatchTests(unittest.TestCase):
    def load(self, name):
        return mod.load(EX / name)

    def test_demo_rejects_wrong_variant_and_keeps_valid_claim(self):
        result = mod.check(self.load("demo.json"))
        self.assertEqual(result["decision"], "reject")
        self.assertEqual(
            [x["status"] for x in result["claims"]], ["contradicted", "supported"]
        )
        self.assertEqual(result["claims"][1]["evidence"], ["sku:TRAVEL-450-OPEN"])

    def test_ready_supports_same_sku_accessory_annotation(self):
        result = mod.check(self.load("ready.json"))
        self.assertEqual(result["decision"], "ready")
        self.assertTrue(all(x["status"] == "supported" for x in result["claims"]))

    def test_unknown_field_requires_review(self):
        result = mod.check(self.load("other.json"))
        self.assertEqual(result["decision"], "review")
        self.assertEqual(result["claims"][0]["status"], "unverified")

    def test_accessory_without_human_annotation_requires_review(self):
        data = self.load("ready.json")
        data["images"][0]["visible"] = ["closed cup"]
        data["images"][0]["packaging"] = []
        result = mod.check(data)
        self.assertEqual(result["decision"], "review")
        self.assertEqual(result["claims"][1]["status"], "unverified")

    def test_neighbor_sku_cannot_supply_value(self):
        data = self.load("ready.json")
        data["claims"][0]["sku"] = "TRAVEL-450-OPEN"
        result = mod.check(data)
        self.assertEqual(result["claims"][0]["status"], "contradicted")

    def test_duplicate_claim_id_rejected(self):
        data = self.load("ready.json")
        data["claims"][1]["id"] = data["claims"][0]["id"]
        with self.assertRaises(ValueError):
            mod.check(data)

    def test_duplicate_json_key_rejected(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json") as f:
            f.write('{"products":[],"products":[],"claims":[],"images":[]}')
            f.flush()
            with self.assertRaises(ValueError):
                mod.load(f.name)

    def test_malformed_input_exits_nonzero(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json") as f:
            f.write('{"claims":[]}')
            f.flush()
            proc = subprocess.run(
                [sys.executable, str(SCRIPT), f.name], capture_output=True, text=True
            )
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(proc.stdout, "")

    def test_output_is_json_and_has_no_claim_text(self):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), str(EX / "ready.json")],
            capture_output=True,
            text=True,
            check=True,
        )
        output = json.loads(proc.stdout)
        self.assertEqual(output["decision"], "ready")
        self.assertNotIn("Includes a straw", proc.stdout)

    def test_capacity_preserves_exact_value(self):
        data = self.load("ready.json")
        data["claims"][0]["value"] = "450.0"
        self.assertEqual(mod.check(data)["claims"][0]["status"], "contradicted")

    def test_empty_claims_cannot_pass(self):
        for v in [[], {}, ""]:
            with self.subTest(v=v), self.assertRaises(ValueError):
                mod.check(dict(self.load("ready.json"), claims=v))

    def test_packaging_requires_its_own_evidence(self):
        data = self.load("ready.json")
        data["products"][0]["attributes"]["packaging"] = "straw"
        data["claims"][1]["field"] = "packaging"
        data["images"][0]["packaging"] = []
        self.assertEqual(mod.check(data)["decision"], "review")
        data["images"][0]["packaging"] = ["straw"]
        self.assertEqual(mod.check(data)["decision"], "ready")

    def test_lid_needs_in_box_annotation(self):
        data = self.load("ready.json")
        data["claims"][1].update(field="lid", value="included")
        self.assertEqual(mod.check(data)["decision"], "review")
        data["images"][0]["packaging"] = ["lid"]
        self.assertEqual(mod.check(data)["decision"], "ready")

    def test_no_pixel_claim_is_implied(self):
        data = self.load("ready.json")
        data["claims"][0]["field"] = "waterproof"
        data["claims"][0]["value"] = "yes"
        self.assertEqual(mod.check(data)["decision"], "review")

    def test_image_for_other_sku_does_not_support_accessory(self):
        data = self.load("ready.json")
        data["images"][0]["sku"] = "TRAVEL-450-OPEN"
        self.assertEqual(mod.check(data)["claims"][1]["status"], "unverified")


if __name__ == "__main__":
    unittest.main()
