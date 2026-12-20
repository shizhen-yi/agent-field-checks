"""Offline release checks for a changing end credit roll."""

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "skills" / "cut-credits"
SCRIPT = SKILL / "scripts" / "check.py"
spec = importlib.util.spec_from_file_location("cut_review", SCRIPT)
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


def sample(case="keep"):
    return json.loads((SKILL / "examples" / f"cue-{case}.json").read_bytes())


def run(data, *flags):
    with tempfile.TemporaryDirectory() as root:
        path = Path(root) / "two shots.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        return subprocess.run(
            [sys.executable, "-IB", SCRIPT, *flags, path],
            capture_output=True, timeout=10, cwd=root,
        )


class CreditReviewTests(unittest.TestCase):
    def test_checked_placeholder_stops_a_change(self):
        d = sample("hold")
        self.assertTrue(all(a["reviewed"] for a in d["assets"]))
        r = checker.check(d, explain=True)
        self.assertEqual(r["decision"], "review_required")
        self.assertEqual(r["explanation"]["issues"], [
            {"asset": "photo", "shots": ["S01"], "reasons": ["source_placeholder"]}
        ])
        self.assertEqual(len(r["changed_shots"]), 1)
        self.assertIsNone(checker.credit_text(r))

    def test_no_change_does_not_cancel_a_hold(self):
        d = sample("hold")
        d["baseline"] = d["selected"].copy()
        self.assertEqual(checker.check(d)["decision"], "review_required")
        del d["baseline"]
        self.assertEqual(checker.check(d)["decision"], "review_required")

    def test_tokens_are_whole_fields_and_support_normalized_width(self):
        for token in ["来源待确认", "credit pending", "署名待补", "SOURCE  PENDING",
                      "ＴＢＤ", "source\u00a0pending", "待核实"]:
            d = sample()
            d["assets"][1]["credit"] = token
            result = checker.check(d)
            self.assertEqual(result["unreviewed_assets"], ["cue_tail"], token)
            self.assertNotIn("explanation", result)
        for normal in ["Pending Light Studio", "Pending / J. Vale", "来源待确认工作室"]:
            d["assets"][1]["credit"] = normal
            self.assertEqual(checker.check(d)["unreviewed_assets"], [])

    def test_unselected_and_baseline_only_problems_do_not_block(self):
        d = sample()
        d["assets"][0].update(reviewed=False, source="TBD")
        self.assertEqual(checker.check(d)["unreviewed_assets"], [])
        d["baseline"] = d["selected"].copy()
        self.assertEqual(checker.check(d)["decision"], "ready")

    def test_ignore_duplicate_credit_pairs_but_keep_each_field_problem(self):
        d = sample()
        d["shots"][1]["versions"][0]["assets"].append("cue_open")
        d["assets"][0]["reviewed"] = False
        result = checker.check(d, explain=True)
        self.assertEqual(result["unreviewed_assets"], ["cue_open"])
        self.assertEqual(result["explanation"]["issues"][0]["reasons"], ["not_reviewed"])
        line = result["explanation"]["lines"][1]
        self.assertEqual(line["current_shots"], ["S02"])
        self.assertEqual(line["previous_shots"], ["S01", "S02"])

    def test_same_printed_name_with_two_sources_is_two_records(self):
        d = sample()
        d["assets"][0]["source"] = "Other recording"
        d["shots"][0]["versions"][1]["assets"].append("cue_open")
        result = checker.check(d, explain=True)
        self.assertEqual(checker.credit_text(result).count("Night Bus"), 2)
        self.assertEqual(len(result["credits"]), 4)

    def test_last_use_and_order(self):
        d = sample("drop")
        r = checker.check(d, explain=True)
        row = next(t for t in r["explanation"]["lines"] if t["status"] == "removed")
        self.assertEqual(row["previous_shots"], ["S01", "S02"])
        self.assertEqual(row["current_shots"], [])
        self.assertNotIn("Night Bus", checker.credit_text(r))
        d["shots"].reverse()
        self.assertTrue(checker.credit_text(checker.check(d, explain=True)).startswith("Station sound"))

    def test_no_baseline_means_no_claim_about_history(self):
        d = sample()
        d.pop("baseline")
        r = checker.check(d, explain=True)
        self.assertIsNone(r["credit_delta"])
        for row in r["explanation"]["lines"]:
            self.assertEqual(row["status"], "current")
            self.assertIsNone(row["previous_shots"])

    def test_empty_and_multiline_drafts_fail_closed(self):
        for unsafe in ["one\ntwo", "one\ttwo", "one\u2028two", "one\x00two"]:
            d = sample()
            d["assets"][3]["credit"] = unsafe
            result = run(d, "--credits")
            self.assertEqual((result.returncode, result.stdout, result.stderr.strip()),
                             (1, b"", b"unsafe_credit_line"))
        d["selected"]["S02"] = "S02b"
        for shot in d["shots"]:
            shot["versions"][1]["assets"].clear()
        result = run(d, "--credits")
        self.assertEqual((result.returncode, result.stdout), (1, b""))
        self.assertIn(b"no_active_credits", result.stderr)

    def test_cli_has_no_partial_text_when_an_asset_is_pending(self):
        d = sample("hold")
        d["shots"].reverse()
        r = run(d, "--credits")
        self.assertEqual((r.returncode, r.stdout, r.stderr.strip()), (1, b"", b"review_required"))
        d["assets"][2]["source"] = "档案馆"
        d["assets"][2]["credit"] = "摄影 / 乙"
        r = run(d, "--credits")
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout.decode(), "Night Bus / June Vale\nStation sound / Jo Reed\n摄影 / 乙\n")

    def test_escaped_static_report_omits_filenames_and_titles(self):
        d = sample("hold")
        d["shots"][1]["title"] = "PRIVATE_TITLE"
        d["assets"][1]["credit"] = '</bdi><script>not_markup</script>'
        d["assets"][2]["source"] = '<img src="external">'
        for flag, lang in [("--review", "en"), ("--review-zh", "zh-CN")]:
            r = run(d, flag)
            self.assertEqual(r.returncode, 0)
            page = r.stdout.decode("utf-8")
            self.assertIn(f'lang="{lang}"', page)
            self.assertIn("default-src 'none'", page)
            self.assertIn("&lt;script&gt;", page)
            for raw in ("PRIVATE_TITLE", ".mov", "<script", "<img", "<iframe"):
                self.assertNotIn(raw, page)

    def test_cli_status_and_invalid_input(self):
        d = sample()
        r = run(d, "--explain")
        self.assertEqual(json.loads(r.stdout), checker.check(d, explain=True))
        self.assertEqual(run(d, "--unexpected").returncode, 2)
        del d["selected"]["S01"]
        for flag in ["--explain", "--credits", "--review", "--review-zh"]:
            r = run(d, flag)
            self.assertEqual((r.returncode, r.stdout), (2, b""))
