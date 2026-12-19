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
spec = importlib.util.spec_from_file_location("claim_check_wording", SCRIPT)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def sample(text="Capacity: 450 mL"):
    return {
        "products": [{"sku": "CUP-450", "attributes": {"capacity_ml": "450"}}],
        "claims": [
            {
                "id": "capacity",
                "sku": "CUP-450",
                "field": "capacity_ml",
                "value": "450",
                "text": text,
                "lang": "en",
            }
        ],
        "images": [{"id": "img-1", "sku": "CUP-450", "visible": [], "packaging": []}],
    }


class ClaimWordingTests(unittest.TestCase):
    def test_default_output_is_unchanged(self):
        data = sample()
        self.assertNotIn("wording_review", mod.check(data))

    def test_english_ml_and_mL_are_surface_matches(self):
        for text in ("Capacity: 450 ml", "Capacity: 450 mL"):
            row = mod.review_copy(sample(text))["wording_review"][0]
            self.assertEqual(row["status"], "surface_match")
            self.assertEqual(row["observed"]["value"], 450)

    def test_chinese_millilitre_is_surface_match(self):
        row = mod.review_copy(sample("容量为450毫升"))["wording_review"][0]
        self.assertEqual(row["status"], "surface_match")
        self.assertEqual(row["observed"]["unit"], "毫升")

    def test_wrong_number_is_manual(self):
        row = mod.review_copy(sample("Capacity: 500 ml"))["wording_review"][0]
        self.assertEqual(row["status"], "manual_review")

    def test_wrong_unit_is_manual(self):
        row = mod.review_copy(sample("Capacity: 450 oz"))["wording_review"][0]
        self.assertEqual(row["status"], "manual_review")

    def test_negative_unicode_negative_decimal_and_range_are_manual(self):
        for text in ("Capacity: -450 ml", "Capacity: −450 ml", "Capacity: − 450 ml", "Capacity: 450.0 ml", "Capacity: 450–500 ml"):
            with self.subTest(text=text):
                row = mod.review_copy(sample(text))["wording_review"][0]
                self.assertEqual(row["status"], "manual_review")

    def test_missing_and_multiple_literals_are_manual(self):
        for text in ("Capacity is listed", "450 ml or 500 ml", "450 ml and 500"):
            with self.subTest(text=text):
                row = mod.review_copy(sample(text))["wording_review"][0]
                self.assertEqual(row["status"], "manual_review")

    def test_no_space_is_manual(self):
        row = mod.review_copy(sample("Capacity: 450ml"))["wording_review"][0]
        self.assertEqual(row["status"], "manual_review")

    def test_thousands_separator_is_manual(self):
        row = mod.review_copy(sample("Capacity: 1,450 ml"))["wording_review"][0]
        self.assertEqual(row["status"], "manual_review")

    def test_chinese_surrounding_text_is_allowed(self):
        for text in ("这款容量450毫升适合通勤", "450毫升容量"):
            with self.subTest(text=text):
                row = mod.review_copy(sample(text))["wording_review"][0]
                self.assertEqual(row["status"], "surface_match")

    def test_other_fields_are_not_checked(self):
        data = sample("Includes 450 ml and a straw")
        data["claims"][0].update(field="accessory", value="straw")
        row = mod.review_copy(data)["wording_review"][0]
        self.assertEqual(row["status"], "not_checked")
        self.assertIsNone(row["observed"])

    def test_non_positive_or_decimal_source_is_manual(self):
        for value in ("0", "450.0", "-450"):
            data = sample("Capacity: 450 ml")
            data["products"][0]["attributes"]["capacity_ml"] = value
            data["claims"][0]["value"] = value
            row = mod.review_copy(data)["wording_review"][0]
            self.assertEqual(row["status"], "manual_review")

    def test_decision_does_not_use_wording_result(self):
        data = sample("Capacity: 500 ml")
        result = mod.review_copy(data)
        self.assertEqual(result["decision"], "ready")
        self.assertEqual(result["wording_review"][0]["status"], "manual_review")

    def test_structured_contradiction_cannot_surface_match(self):
        data = sample("Capacity: 450 ml")
        data["products"][0]["attributes"]["capacity_ml"] = "500"
        row = mod.review_copy(data)["wording_review"][0]
        self.assertEqual(row["status"], "manual_review")
        self.assertEqual(row["reason"], "structured claim is not supported")

    def test_cli_review_mode_and_no_text_echo(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json") as f:
            json.dump(sample("Capacity: 450 mL; private SKU note"), f)
            f.flush()
            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "--review-copy", f.name],
                capture_output=True,
                text=True,
            )
        self.assertEqual(proc.returncode, 0)
        output = json.loads(proc.stdout)
        self.assertIn("wording_review", output)
        self.assertNotIn("private SKU note", proc.stdout)

    def test_only_a_standalone_capacity_counts(self):
        for text in (
            "450 ml/kg", "450 mL/day", "450 ml-h", "450 ml / day",
            "450 mL per day", "450毫升／天", "450毫升每小时", "450毫升%",
            "450毫升abc", "A450 mL", "A7 450 mL", ".450 ml", "－450毫升",
        ):
            with self.subTest(text=text):
                row = mod.review_copy(sample(text))["wording_review"][0]
                self.assertEqual(row["status"], "manual_review")
                self.assertIsNone(row["observed"])

    def test_different_capacity_and_two_independent_inputs(self):
        data = sample("容量 325 毫升。")
        data["products"][0]["attributes"]["capacity_ml"] = "325"
        data["claims"][0].update(lang="zh", value="325")
        data["claims"].append(dict(data["claims"][0], id="c2", text="容量 324 毫升。"))
        original = mod.check(data)
        result = mod.review_copy(data)
        self.assertEqual([r["status"] for r in result.pop("wording_review")],
                         ["surface_match", "manual_review"])
        self.assertEqual(result, original)

    def test_large_integer_is_not_coerced(self):
        value = "7" * 6000
        data = sample(value + " ml")
        data["products"][0]["attributes"]["capacity_ml"] = value
        data["claims"][0]["value"] = value
        self.assertEqual(mod.review_copy(data)["wording_review"][0]["status"], "manual_review")

    def test_cli_bad_flag_is_nonzero(self):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--unknown", str(EX / "ready.json")],
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 2)

    def test_cli_malformed_review_input_is_nonzero(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json") as f:
            f.write('{"products":[],"products":[],"claims":[],"images":[]}')
            f.flush()
            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "--review-copy", f.name],
                capture_output=True,
                text=True,
            )
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(proc.stdout, "")


if __name__ == "__main__":
    unittest.main()
