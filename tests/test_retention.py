"""The grading path must expose fact loss even if every verdict stays the same."""
import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


BASE = Path(__file__).resolve().parents[1] / "eval" / "retention"


class RetentionTests(unittest.TestCase):
    def score(self, path, status):
        result = subprocess.run([sys.executable, "-IB", BASE / "score.py", path],
                                timeout=12, capture_output=True)
        self.assertEqual(result.returncode, status, result.stderr)
        if status == 2:
            self.assertEqual(result.stdout, b"")
            return
        self.assertFalse(result.stderr)
        return json.loads(result.stdout)

    def test_frozen_runs(self):
        for name in ("run-a.csv", "run-b.csv", "read.csv"):
            result = self.score(BASE / name, 0)
            self.assertEqual((result["exact_rows"], result["matches"], result["label_matches"]),
                             (24, 120, 96))
            self.assertEqual((result["sizes_kept"], result["sizes_without_grouping"]), (8, 8))
            self.assertEqual(result["stated_numbers"], 52)
            self.assertEqual(result["errors"], {})

    def test_loss_hidden_by_held_row(self):
        with tempfile.TemporaryDirectory() as temp:
            file = Path(temp, "new.csv")
            with (BASE / "key.csv").open() as src:
                data = list(csv.reader(src))
            rows = {row[0]: row for row in data[1:]}
            rows["M374"][4] = ""
            rows["M587"][4] = "200"
            rows["M619"][4] = "250"
            with file.open("w", newline="") as f:
                csv.writer(f).writerows(data)
            result = self.score(file, 1)
            self.assertEqual((result["lost_numbers"], result["invented_numbers"],
                              result["changed_numbers"]), (1, 1, 1))
            self.assertEqual((result["label_matches"], result["exact_rows"],
                              result["sizes_kept"]), (96, 21, 6))
            self.assertEqual(result["errors"]["M374"]["each_ml"]["expected"], 70)

    def test_missing_or_repeated_rows(self):
        with tempfile.TemporaryDirectory() as temp:
            file = Path(temp, "new.csv")
            data = (BASE / "run-a.csv").read_text().splitlines()
            for rows in (data[:-1], data + data[1:2]):
                file.write_text("\n".join(rows))
                self.score(file, 2)
