"""A seller's group count and the number of bottles can disagree."""
import csv
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1] / "skills" / "claim-match"
FILE = ROOT / "scripts" / "multipack.py"
SAMPLE = ROOT / "examples" / "multipack.csv"
spec = importlib.util.spec_from_file_location("multipack", FILE)
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)


def twin(**changes):
    data = dict(sku="TWIN", source="card-A", kind="uniform", packs=1,
                bottles_per_pack=2, ml_per_bottle=500, source_total_ml=1000,
                listed_bottles=2, listed_each_ml=500, listed_total_ml=1000,
                multipack="omit")
    return dict(data, **changes)


def csv_for(*rows):
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=tool.COLUMNS)
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue().encode("utf-8")


class GroupingTests(unittest.TestCase):
    def cli(self, raw, report=False):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp, "输入 表.csv")
            f.write_bytes(raw)
            return subprocess.run([sys.executable, "-IB", FILE,
                                   *(["--report"] if report else []), f],
                                  capture_output=True, timeout=10)

    def test_examples(self):
        proc = self.cli(SAMPLE.read_bytes())
        self.assertEqual(proc.returncode, 1)
        self.assertFalse(proc.stderr)
        report = json.loads(proc.stdout)
        self.assertEqual(report["decision"], "reject")
        self.assertEqual([r["decision"] for r in report["rows"]],
                         ["ready", "reject", "ready", "reject", "reject", "review"])

    def test_swap_at_same_total(self):
        row = tool.check_row(twin(listed_bottles=1, listed_each_ml=1000))
        self.assertEqual([c["decision"] for c in row["checks"]],
                         ["reject", "reject", "ready", "ready"])

    def test_shop_groups_two_factory_pairs(self):
        row = tool.check_row(twin(packs=2, ml_per_bottle=250, listed_bottles=4,
                                  listed_each_ml=250, multipack=4))
        self.assertEqual(row["checks"][-1],
                         dict(field="multipack", expected=2, listed=4, decision="reject"))

    def test_omit_and_missing_are_distinct(self):
        for listing, status in [("omit", "ready"), (None, "review"), (1, "reject")]:
            self.assertEqual(tool.check_row(twin(multipack=listing))["decision"], status)

    def test_retailer_pair_is_not_the_factory_pair(self):
        shop = twin(sku="SHOP", packs=2, bottles_per_pack=1, multipack=2)
        rows = tool.check([shop, twin(multipack=2)])["rows"]
        self.assertEqual([r["decision"] for r in rows], ["ready", "reject"])

    def test_optional_total(self):
        self.assertEqual(tool.check_row(twin(source_total_ml=None))["decision"], "ready")

    def test_missing_or_contradictory_evidence_does_not_suggest_a_fix(self):
        for change in [dict(kind="mixed"), dict(kind=""), dict(source=""),
                       dict(packs=None), dict(bottles_per_pack=None),
                       dict(ml_per_bottle=None), dict(source_total_ml=500)]:
            row = tool.check_row(twin(**change, listed_bottles=7))
            self.assertEqual(row["decision"], "review")
            self.assertTrue(all(c["expected"] is None for c in row["checks"]))

    def test_review_remains_visible_under_reject(self):
        row = tool.check_row(twin(listed_total_ml=None, listed_each_ml=125))
        self.assertEqual(row["decision"], "reject")
        self.assertEqual(row["checks"][2]["decision"], "review")

    def test_utf8_bom_and_csv_report(self):
        raw = b"\xef\xbb\xbf" + csv_for(twin())
        proc = self.cli(raw, report=True)
        self.assertEqual(proc.returncode, 0)
        result = list(csv.DictReader(io.StringIO(proc.stdout.decode())))
        self.assertEqual(len(result), 4)
        self.assertEqual(result[3]["expected"], "omit")
        self.assertEqual(result[0]["sku"], "TWIN")

    def test_large_integer_product_is_exact(self):
        row = twin(packs=99999, bottles_per_pack=99999, ml_per_bottle=99999,
                   source_total_ml=None, listed_bottles=99999**2,
                   listed_each_ml=99999, listed_total_ml=99999**3, multipack=99999)
        proc = self.cli(csv_for(row))
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(json.loads(proc.stdout)["rows"][0]["checks"][2]["expected"],
                         999970000299999)

    def test_invalid_sheets_never_emit_partial_results(self):
        samples = [b"", b"\xff", csv_for(), csv_for(twin(), twin()),
                   csv_for(twin()) + b"truncated,row\n",
                   csv_for(twin()).replace(b"kind", b"packs")]
        for k, vals in [("sku", ["=CMD", "x\nz", " sales", "@owner", ""]),
                        ("kind", ["bundle"]), ("source", ["-formula"]),
                        ("packs", ["00", "0", "02", "-1", "1e2", "1.0", "100000"]),
                        ("multipack", ["none", "4.5"]),
                        ("listed_total_ml", ["1000000000000000"])]:
            for value in vals:
                row = twin(sku="Other")
                row[k] = value
                samples.append(csv_for(twin(), row))
        for raw in samples:
            proc = self.cli(raw, report=True)
            self.assertEqual(proc.returncode, 2)
            self.assertFalse(proc.stdout)
            self.assertNotIn(b"formula", proc.stderr)

    def test_rejects_excess_rows(self):
        proc = self.cli(csv_for(*(twin(sku="R" + str(i)) for i in range(5001))))
        self.assertEqual(proc.returncode, 2)
        self.assertFalse(proc.stdout)


if __name__ == "__main__":
    unittest.main()
