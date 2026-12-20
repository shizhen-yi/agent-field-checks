"""Focused CLI tests for the source-only follow-up worksheet."""
import csv
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "skills" / "claim-match"
FILE = ROOT / "scripts" / "multipack.py"
COLUMNS = ("sku", "source", "kind", "packs", "bottles_per_pack",
           "ml_per_bottle", "source_total_ml", "listed_bottles",
           "listed_each_ml", "listed_total_ml", "multipack")


def row(**changes):
    values = dict(sku="SKU1", source="record-A", kind="uniform", packs=2,
                  bottles_per_pack=3, ml_per_bottle=10, source_total_ml=None,
                  listed_bottles=999, listed_each_ml=999,
                  listed_total_ml=999, multipack=999)
    values.update(changes)
    return values


def csv_for(*rows):
    out = io.StringIO(newline="")
    writer = csv.DictWriter(out, fieldnames=COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue().encode("utf-8")


class FollowUpTests(unittest.TestCase):
    def cli(self, raw, *options):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "worksheet.csv")
            path.write_bytes(raw)
            return subprocess.run([sys.executable, "-B", str(FILE),
                                   *options, str(path)], capture_output=True,
                                  timeout=10)

    def test_follow_up_distinguishes_missing_source_from_missing_draft(self):
        proc = self.cli(csv_for(row(source=""), row(sku="DRAFT", listed_bottles="")),
                        "--follow-up")
        self.assertEqual(proc.returncode, 1)
        rows = list(csv.DictReader(io.StringIO(proc.stdout.decode())))
        self.assertEqual([r["sku"] for r in rows], ["SKU1"])
        self.assertEqual(rows[0]["reason"], "missing_evidence")
        self.assertIn("Which source record", rows[0]["ask"])
        self.assertNotIn("999", proc.stdout.decode())

    def test_multiple_questions_are_explicit_and_ordered(self):
        proc = self.cli(csv_for(row(source="", kind="", packs="",
                                   bottles_per_pack="", ml_per_bottle="")),
                        "--follow-up")
        self.assertEqual(proc.returncode, 1)
        item = next(csv.DictReader(io.StringIO(proc.stdout.decode())))
        self.assertEqual(item["ask"],
                         "Which source record supports this offer? Are all products identical? "
                         "How many manufacturer sale units does the shop offer together? "
                         "How many bottles are in one manufacturer sale unit? "
                         "How many mL does each bottle hold?")

    def test_original_source_cells_are_retained_without_draft_or_inference(self):
        proc = self.cli(csv_for(row(source="", source_total_ml=None),
                                row(sku="KNOWN", source="source.raw_1",
                                    kind="uniform", packs="",
                                    bottles_per_pack=3, ml_per_bottle=10,
                                    source_total_ml=60)), "--follow-up")
        self.assertEqual(proc.returncode, 1)
        rows = list(csv.DictReader(io.StringIO(proc.stdout.decode())))
        self.assertEqual(rows[0]["source_total_ml"], "")
        self.assertEqual(rows[0]["packs"], "2")
        self.assertEqual(rows[1]["source"], "source.raw_1")
        self.assertEqual(rows[1]["source_total_ml"], "60")
        self.assertNotIn("listed_bottles", rows[0])
        self.assertNotIn("999", proc.stdout.decode())

    def test_mixed_and_conflicting_totals_have_distinct_questions(self):
        proc = self.cli(csv_for(row(kind="mixed"),
                                row(sku="CONFLICT", source_total_ml=61)),
                        "--follow-up")
        self.assertEqual(proc.returncode, 1)
        rows = list(csv.DictReader(io.StringIO(proc.stdout.decode())))
        self.assertEqual(rows[0]["reason"], "mixed_products")
        self.assertEqual(rows[0]["ask"],
                         "Can you supply a separate record for each product?")
        self.assertEqual(rows[1]["reason"], "source_total_conflict")
        self.assertEqual(rows[1]["ask"],
                         "Which total or factor needs correction on the source record?")

    def test_empty_follow_up_is_header_only_and_successful(self):
        proc = self.cli(csv_for(row()), "--follow-up")
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(proc.stdout.decode(),
                         "sku,source,kind,packs,bottles_per_pack,ml_per_bottle,source_total_ml,reason,ask\n")

    def test_malformed_input_emits_nothing(self):
        raw = csv_for(row()) + b"bad,row\n"
        proc = self.cli(raw, "--follow-up")
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(proc.stdout, b"")

    def test_follow_up_does_not_change_json_or_report(self):
        raw = csv_for(row(source=""), row(sku="OK", source="record-B",
                                           source_total_ml=60),
                      row(sku="CONFLICT", source="record-C",
                          source_total_ml=61))
        before_json = self.cli(raw).stdout
        before_report = self.cli(raw, "--report").stdout
        follow = self.cli(raw, "--follow-up")
        self.assertEqual(follow.returncode, 1)
        self.assertEqual(self.cli(raw).stdout, before_json)
        self.assertEqual(self.cli(raw, "--report").stdout, before_report)
        self.assertEqual(json.loads(before_json)["rows"][0]["reason"],
                         "missing_evidence")
        self.assertIn(b"source_total_conflict", before_report)


if __name__ == "__main__":
    unittest.main()
