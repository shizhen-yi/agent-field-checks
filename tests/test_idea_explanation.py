import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from decimal import Decimal, localcontext
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "skills" / "idea-gate"
SCRIPT = ROOT / "scripts/check.py"
spec = importlib.util.spec_from_file_location("idea_explanation", SCRIPT)
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)


def pending():
    return gate.load(ROOT / "examples/reply-pending.json")


class ExplanationTests(unittest.TestCase):
    def test_three_possible_snapshots(self):
        for key, decision, counts, needed in [
            ("pending", "pilot", (2, 3), 1),
            ("yes", "pilot", (3, 4), 0),
            ("no", "stop", (2, 4), None),
        ]:
            data = gate.load(ROOT / ("examples/reply-" + key + ".json"))
            result = gate.check(data, explain=True)
            explanation = result.pop("explanation")
            self.assertEqual(result, gate.check(data))
            self.assertEqual(result["decision"], decision)
            m = result["metrics"]
            self.assertEqual((m["used"], m["decided"]), counts)
            self.assertEqual(m["people"], 4)
            self.assertEqual(m["high_interest"], 4)
            self.assertEqual(m["cost"], 14)
            self.assertEqual(explanation["if_all_reply"]["additional_uses_for_pilot"], needed)
            self.assertEqual(result["superseded"], [1] if key == "pending" else [1, 4])

    def test_last_observation_wins_out_of_order(self):
        data = pending()
        data["observations"].reverse()
        e = gate.check(data, explain=True)["explanation"]
        self.assertEqual(e["current_ids"], {"used": [2, 5], "not_used": [3], "unclear": [4]})
        self.assertEqual(e["if_all_reply"], dict(pending=1, none_used_decision="stop",
                         all_used_decision="pilot", additional_uses_for_pilot=1))
        self.assertEqual(e["checks"]["uncertainty"], dict(pending=1, maximum=1, passed=True))

    def test_no_denominator_is_not_a_zero_rate(self):
        data = pending()
        for row in data["observations"]:
            row["behavior"] = "unclear"
        r = gate.check(data, explain=True)
        self.assertIsNone(r["metrics"]["success_rate"])
        self.assertEqual(r["decision"], "unclear")
        self.assertEqual(r["explanation"]["checks"]["usage"],
                         {"minimum": None, "used": 0, "passed": None})
        self.assertEqual(r["explanation"]["if_all_reply"]["additional_uses_for_pilot"], 3)

    def test_too_few_people_even_if_everyone_replies(self):
        data = pending()
        data["gate"]["min_samples"] = 5
        e = gate.check(data, explain=True)["explanation"]
        self.assertFalse(e["checks"]["sample"]["passed"])
        self.assertIsNone(e["if_all_reply"]["additional_uses_for_pilot"])
        self.assertEqual(e["if_all_reply"]["all_used_decision"], "unclear")

    def test_budget_precedes_missing_samples(self):
        data = pending()
        data["gate"].update(min_samples=5, max_cost=Decimal("13.999999999"))
        r = gate.check(data, explain=True)
        self.assertEqual(r["decision"], "stop")
        e = r["explanation"]
        self.assertEqual(e["checks"]["cost"]["over_by"], "0.000000001")
        self.assertFalse(e["checks"]["cost"]["passed"])
        self.assertFalse(e["checks"]["sample"]["passed"])
        self.assertEqual(e["if_all_reply"]["all_used_decision"], "stop")
        self.assertIsNone(e["if_all_reply"]["additional_uses_for_pilot"])

    def test_integer_cutoffs_near_two_thirds(self):
        data = pending()
        for rate, minimum in [("0.666666666", 2), ("0.666666667", 3)]:
            data["gate"].update(min_success_rate=Decimal(rate), max_unclear=Decimal("0.249999999"))
            with localcontext() as ctx:
                ctx.prec = 4
                e = gate.check(data, explain=True)["explanation"]
            self.assertEqual(e["checks"]["usage"]["minimum"], minimum)
            self.assertEqual(e["checks"]["uncertainty"]["maximum"], 0)

    def test_no_new_uses_needed_if_remaining_people_pass(self):
        data = pending()
        data["gate"].update(min_success_rate=Decimal("0.5"), max_unclear=0)
        r = gate.check(data, explain=True)
        self.assertEqual(r["decision"], "unclear")
        self.assertEqual(r["explanation"]["if_all_reply"]["additional_uses_for_pilot"], 0)

    def test_large_fractional_totals_survive_cli_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp, "values.json")
            data = json.loads((ROOT / "examples/reply-pending.json").read_bytes())
            for row, cost in zip(data["observations"], [0, 10**12, 0, 0, 1e-9]):
                row["cost"] = cost
            data["gate"]["max_cost"] = 10**12
            data["observations"][0]["evidence"] = ["private text"]
            data["idea"] = "private project"
            source.write_text(json.dumps(data), encoding="utf-8")
            for flags in [[], ["--explain"]]:
                out = subprocess.check_output([sys.executable, "-IB", str(SCRIPT), *flags, str(source)])
                result = json.loads(out, parse_float=Decimal)
                self.assertNotIn(b"private", out)
                self.assertNotIn(b"person", out)
                self.assertEqual(result["decision"], "stop")
                self.assertEqual(result["metrics"]["cost"], Decimal("1000000000000.000000001"))
                self.assertEqual(result["exact_amounts"]["cost"], "1000000000000.000000001")
                self.assertIn("max_cost", result["exact_amounts"])

    def test_fractional_cap_remains_exact(self):
        data = pending()
        data["gate"]["max_cost"] = Decimal("999999999999.999999999")
        data["observations"][1]["cost"] = 10**12
        report = gate.check(data, explain=True)
        json.dumps(report)
        self.assertEqual(report["exact_amounts"]["max_cost"], "999999999999.999999999")
        self.assertEqual(report["explanation"]["checks"]["cost"]["over_by"], "11.000000001")

    def test_invalid_input_stays_private(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp, "private.json")
            source.write_text('{"private":"example","private":"again"}', encoding="utf-8")
            for args in [["--explain", str(source)], ["--explain"], ["--other", str(source)]]:
                proc = subprocess.run([sys.executable, "-IB", str(SCRIPT), *args], capture_output=True)
                self.assertEqual(proc.returncode, 2)
                self.assertFalse(proc.stdout)
                self.assertNotIn(b"private", proc.stderr)


if __name__ == "__main__":
    unittest.main()
