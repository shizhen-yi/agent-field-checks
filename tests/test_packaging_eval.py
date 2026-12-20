import csv
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


APP = Path(__file__).resolve().parents[1]
PACKAGING = APP / "eval" / "packaging"
SCORE = PACKAGING / "score.py"


def load_score():
    import importlib.util

    spec = importlib.util.spec_from_file_location("packaging_score", SCORE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class PackagingEvaluationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.score = load_score()
        cls.cases = cls.score.load_cases()

    def write_text(self, name, text):
        path = Path(self.tmp.name) / name
        with path.open("w", encoding="utf-8", newline="") as stream:
            stream.write(text)
        return path

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_complete_32_input_set_has_no_labels(self):
        self.assertEqual(len(self.cases), 32)
        with (PACKAGING / "runs" / "direct.csv").open(
                encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(len(rows), 32)
        source_text = (PACKAGING / "cases.jsonl").read_text(encoding="utf-8")
        self.assertFalse(any(label in source_text for label in self.score.LABELS))
        self.assertEqual(set(row["id"] for row in rows), set(self.cases))

    def test_pairs_link_all_ids_and_include_two_invariant_pairs(self):
        pairs = self.score.load_csv(PACKAGING / "pairs.csv", ("left", "right"))
        self.assertEqual(len(pairs), 16)
        self.assertEqual(sorted(x for pair in pairs for x in pair), sorted(self.cases))
        self.assertEqual(len({x for pair in pairs for x in pair}), 32)
        labels = self.score.submission(PACKAGING / "answers.csv", self.cases)
        self.assertEqual(sum(labels[a] == labels[b] for a, b in pairs), 2)
        for a, b in pairs:
            self.assertEqual(self.cases[a]["draft"], self.cases[b]["draft"])
            self.assertNotEqual(self.cases[a]["evidence"], self.cases[b]["evidence"])

    def test_full_source_worksheet_reproduces_key(self):
        raw = self.score.load_csv(PACKAGING / "reference.csv", self.score.SHEET)
        facts = {row[0]: (row[2], *(int(v) if v else None for v in row[3:7])) for row in raw}
        sheet = self.score.worksheet(self.cases, facts)
        self.assertEqual(self.score.encode_csv(self.score.SHEET, [r.values() for r in sheet]),
                         (PACKAGING / "reference.csv").read_text(encoding="utf-8"))
        self.assertEqual(self.score.checked(sheet),
                         self.score.submission(PACKAGING / "answers.csv", self.cases))
        self.assertEqual(self.score.compare_sources(sheet)["exact_rows"], 32)

    def test_unsafe_approvals_and_incomplete_facts_are_distinct(self):
        a = self.score.submission(PACKAGING / "runs/direct.csv", self.cases)
        b = self.score.submission(PACKAGING / "runs/extracted.csv", self.cases, facts=True)
        self.assertEqual(self.score.compare(a, self.cases)["unsafe_approvals"], ["Q311"])
        derived = self.score.checked(self.score.worksheet(self.cases, b))
        self.assertEqual(self.score.compare(derived, self.cases)["unsafe_approvals"], [])
        self.assertEqual(self.score.compare(derived, self.cases)["exact_pairs"], 16)

    def test_reject_noncanonical_facts(self):
        raw = (PACKAGING / "runs/extracted.csv").read_text(encoding="utf-8")
        for value in ["=3", "02", "+3", "0", "100000", "٠", "3.0", " "]:
            with self.subTest(value=value):
                f = self.write_text("bad.csv", raw.replace("uniform,1,", "uniform," + value + ",", 1))
                with self.assertRaises(ValueError):
                    self.score.submission(f, self.cases, facts=True)

    def test_key_and_reference_match_real_claim_match(self):
        facts_path = PACKAGING / "runs" / "extracted.csv"
        facts = self.score.submission(facts_path, self.cases, facts=True)
        rows = self.score.worksheet(self.cases, facts)
        checked = self.score.checked(rows)
        answers = self.score.submission(PACKAGING / "answers.csv", self.cases)
        self.assertEqual(checked, answers)
        source_report = self.score.compare_sources(rows)
        self.assertEqual(source_report["cells"], 160)
        self.assertEqual(source_report["known_cells"], 127)
        self.assertEqual(source_report["matches"], 158)
        self.assertEqual(set(source_report["errors"]), {"Q568", "Q817"})

    def test_cli_json_statuses_for_direct_and_fact_runs(self):
        direct = subprocess.run(
            [sys.executable, str(SCORE), str(PACKAGING / "runs" / "direct.csv")],
            text=True, capture_output=True, check=False)
        extracted = subprocess.run(
            [sys.executable, str(SCORE), str(PACKAGING / "runs" / "extracted.csv"), "--facts"],
            text=True, capture_output=True, check=False)
        self.assertEqual(direct.returncode, 1)
        self.assertEqual(extracted.returncode, 1)
        direct_json = json.loads(direct.stdout)
        extracted_json = json.loads(extracted.stdout)
        self.assertEqual((direct_json["rows"], direct_json["pairs"]), (32, 16))
        self.assertEqual(direct_json["exact_pairs"], 14)
        self.assertEqual(extracted_json["sources"]["cells"], 160)
        self.assertTrue(extracted_json["sources"]["errors"])

    def test_bad_inputs_are_rejected(self):
        valid = (PACKAGING / "runs" / "direct.csv").read_text(encoding="utf-8")
        cases = {
            "duplicate.csv": valid.replace("Q568,review", "Q894,review", 1),
            "unknown.csv": valid.replace("Q568,review", "NOPE,review", 1),
            "missing.csv": "\n".join(valid.splitlines()[:-1]) + "\n",
            "short.csv": "id,bottles,each_ml,total_ml,multipack\nQ894,ready,ready\n",
            "wrong.csv": "id,bottles,each_ml,total_ml,multipack\nQ894,ready,ready,ready,maybe\n",
        }
        for name, content in cases.items():
            with self.subTest(name=name):
                path = self.write_text(name, content)
                with self.assertRaises(ValueError):
                    self.score.submission(path, self.cases)
                proc = subprocess.run([sys.executable, str(SCORE), str(path)],
                                      text=True, capture_output=True, check=False)
                self.assertEqual(proc.returncode, 2)
                self.assertIn("Invalid input.", proc.stderr)

    def test_claim_match_edge_cases_and_derivative_outputs(self):
        facts = self.score.submission(PACKAGING / "runs" / "extracted.csv", self.cases, facts=True)
        rows = self.score.worksheet(self.cases, facts)
        report = self.score.checked(rows)
        self.assertEqual(report["Q894"], ("ready", "ready", "ready", "reject"))
        self.assertEqual(report["Q568"], ("review",) * 4)
        self.assertEqual(report["Q320"], ("review",) * 4)
        self.assertEqual(report["Q634"], ("review",) * 4)
        self.assertEqual(report["Q987"], ("reject", "ready", "reject", "reject"))
        worksheet = subprocess.run(
            [sys.executable, str(SCORE), str(PACKAGING / "runs" / "extracted.csv"),
             "--facts", "--worksheet"], text=True, capture_output=True, check=False)
        labels = subprocess.run(
            [sys.executable, str(SCORE), str(PACKAGING / "runs" / "extracted.csv"),
             "--facts", "--labels"], text=True, capture_output=True, check=False)
        self.assertEqual(worksheet.returncode, 0)
        self.assertEqual(labels.returncode, 0)
        self.assertEqual(next(csv.reader(io.StringIO(worksheet.stdout))), list(self.score.SHEET))
        label_rows = list(csv.DictReader(io.StringIO(labels.stdout)))
        self.assertEqual(len(label_rows), 32)
        self.assertEqual(label_rows[0]["id"], "Q894")


if __name__ == "__main__":
    unittest.main()
