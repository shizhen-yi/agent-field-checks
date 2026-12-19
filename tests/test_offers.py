"""The same sellable SKU can have different contents by offer, place and day."""

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).parents[1] / "skills" / "claim-match"
SCRIPT = ROOT / "scripts" / "offer.py"
EXAMPLE = ROOT / "examples" / "offer.json"
spec = importlib.util.spec_from_file_location("offer", SCRIPT)
offer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(offer)


class OfferTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(EXAMPLE.read_text(encoding="utf-8"))

    def test_worked_example(self):
        result = offer.review(self.data)
        self.assertEqual(result["target"], self.data["target"])
        self.assertEqual(
            [(c["id"], c["verdict"], c["evidence"]) for c in result["claims"]],
            [("size", "keep", ["SPEC-1"]), ("lid", "remove", ["PACK-1"]),
             ("strap", "hold", ["BOX-1", "BOX-2"])],
        )
        self.assertEqual(result["excluded"], [
            {"id": "PACK-2", "mismatch": ["market"]},
            {"id": "PACK-3", "mismatch": ["offer"]},
            {"id": "PACK-4", "mismatch": ["date"]},
        ])

    def test_switch_one_dimension_never_borrows_other_fields(self):
        for axis, value, source in [
            ("market", "CA", "PACK-2"), ("offer", "gift", "PACK-3"),
            ("as_of", "2026-06-30", "PACK-4"),
        ]:
            with self.subTest(axis=axis):
                data = dict(self.data, target=dict(self.data["target"], **{axis: value}))
                size, lid, strap = offer.review(data)["claims"]
                self.assertEqual((lid["verdict"], lid["evidence"]), ("keep", [source]))
                self.assertEqual([size["verdict"], strap["verdict"]], ["hold", "hold"])

    def test_conflict_holds_every_value_in_either_order(self):
        for value in ("included", "excluded", "optional"):
            self.data["claims"][2]["value"] = value
            for _ in range(2):
                self.data["records"].reverse()
                result = offer.review(self.data)["claims"][2]
                self.assertEqual(result["verdict"], "hold")
                self.assertEqual(result["recorded"], ["excluded", "included"])
                self.assertCountEqual(result["evidence"], ["BOX-1", "BOX-2"])

    def test_agreement_preserves_both_sources(self):
        self.data["records"][-1]["value"] = "included"
        result = offer.review(self.data)["claims"][2]
        self.assertEqual(result["verdict"], "keep")
        self.assertEqual(result["evidence"], ["BOX-1", "BOX-2"])

    def test_absence_never_proves_exclusion(self):
        self.data.update(records=[], claims=[dict(id="封条", field="seal", value="none")])
        result, = offer.review(self.data)["claims"]
        self.assertEqual((result["verdict"], result["evidence"]), ("hold", []))

    def test_sku_field_and_exact_strings_matter(self):
        for key, value in [("sku", "mug-12"), ("field", "capacity_L")]:
            row = dict(self.data["records"][0], **{key: value})
            result = offer.review(dict(self.data, records=[row]))["claims"][0]
            self.assertEqual(result["verdict"], "hold")
        self.data["claims"][0]["value"] = "0450"
        self.assertEqual(offer.review(self.data)["claims"][0]["verdict"], "remove")

    def test_all_records_validated_even_when_out_of_scope(self):
        for key, value in [
            ("market", " CA"), ("id", "PACK-1"), ("value", True),
            ("end", "2026-06-30"), ("start", "2026-02-29"), ("sku", "A\nB"),
            ("end", "20261231"), ("start", "2026-W27-3"), ("extra", "text"),
        ]:
            bad = dict(self.data["records"][2], **{key: value})
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                offer.review(dict(self.data, records=[self.data["records"][1], bad]))

    def test_no_empty_or_duplicate_claims(self):
        for claims in ([], None, [self.data["claims"][0]] * 2):
            with self.assertRaises(ValueError):
                offer.review(dict(self.data, claims=claims))

    def test_exit_status_and_duplicate_json_keys(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "input.json")
            raw = EXAMPLE.read_bytes()
            for body, expected in [
                (raw, 1),
                (json.dumps(dict(self.data, claims=self.data["claims"][:1])).encode(), 0),
                (raw.replace(b'"JP"', b'"JP", "market":"JP"', 1), 2),
                (b"\xff", 2),
            ]:
                path.write_bytes(body)
                proc = subprocess.run([sys.executable, "-I", "-B", str(SCRIPT), str(path)],
                                      capture_output=True, timeout=15)
                self.assertEqual(proc.returncode, expected)
                if expected == 2:
                    self.assertFalse(proc.stdout)
                    self.assertTrue(proc.stderr)
                else:
                    self.assertFalse(proc.stderr)
                    self.assertEqual(json.loads(proc.stdout), offer.review(json.loads(body)))


if __name__ == "__main__":
    unittest.main()
