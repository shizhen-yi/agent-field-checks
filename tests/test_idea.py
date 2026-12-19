import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).parents[1]
SCRIPT = ROOT / "skills/idea-gate/scripts/check.py"
EX = ROOT / "skills/idea-gate/examples"
spec = importlib.util.spec_from_file_location("idea_check", SCRIPT)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class IdeaGateTests(unittest.TestCase):
    def load(self, name):
        return mod.load(EX / name)

    def test_demo_high_interest_but_low_behavior_stops(self):
        result = mod.check(self.load("demo.json"))
        self.assertEqual(result["decision"], "stop")
        self.assertEqual(result["metrics"]["people"], 3)
        self.assertEqual(result["metrics"]["used"], 0)

    def test_ready_is_small_pilot(self):
        result = mod.check(self.load("ready.json"))
        self.assertEqual(result["decision"], "pilot")
        self.assertAlmostEqual(result["metrics"]["success_rate"], 1.0)

    def test_other_is_unclear(self):
        result = mod.check(self.load("other.json"))
        self.assertEqual(result["decision"], "unclear")
        self.assertEqual(result["metrics"]["decided"], 1)

    def test_people_are_deduplicated_by_latest_id(self):
        data = self.load("demo.json")
        result = mod.check(data)
        self.assertEqual(result["evidence"], [2, 3, 4])
        self.assertEqual(result["superseded"], [1])

    def test_cost_is_rolling_snapshot_and_cannot_decrease(self):
        data = self.load("ready.json")
        data["observations"].append(
            {
                "id": 5,
                "person": "p1",
                "interest": "high",
                "behavior": "used",
                "cost": 3,
                "evidence": ["revised"],
            }
        )
        with self.assertRaises(ValueError):
            mod.check(data)

    def test_decimal_cost_boundary_is_exact(self):
        data = self.load("ready.json")
        data["gate"]["max_cost"] = 0.3
        for row, cost in zip(data["observations"], (0.1, 0.2, 0, 0)):
            row["cost"] = cost
        self.assertEqual(mod.check(data)["decision"], "pilot")
        self.assertEqual(mod.check(data)["metrics"]["cost"], 0.3)

    def test_decimal_cost_just_over_boundary_stops(self):
        data = self.load("ready.json")
        data["gate"]["max_cost"] = 0.3
        for row, cost in zip(data["observations"], (0.1000001, 0.2, 0, 0)):
            row["cost"] = cost
        self.assertEqual(mod.check(data)["decision"], "stop")

    def test_duplicate_event_id_rejected(self):
        data = self.load("ready.json")
        data["observations"][1]["id"] = 1
        with self.assertRaises(ValueError):
            mod.check(data)

    def test_duplicate_json_key_rejected(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json") as f:
            f.write('{"idea":"x","idea":"y","gate":{},"observations":[]}')
            f.flush()
            with self.assertRaises(ValueError):
                mod.load(f.name)

    def test_cost_cap_stops_even_with_good_rate(self):
        data = self.load("ready.json")
        data["gate"]["max_cost"] = 1
        self.assertEqual(mod.check(data)["decision"], "stop")

    def test_unclear_ratio_is_counted(self):
        data = self.load("ready.json")
        data["gate"]["max_unclear"] = 0
        self.assertEqual(mod.check(data)["decision"], "unclear")
        self.assertEqual(mod.check(data)["metrics"]["unclear"], 1)

    def test_unclear_ratio_at_tenth_is_inclusive(self):
        data = self.load("ready.json")
        data["gate"]["max_unclear"] = 0.1
        data["observations"].extend(
            [
                dict(data["observations"][0], id=n, person=str(n), cost=0)
                for n in range(5, 11)
            ]
        )
        self.assertEqual(mod.check(data)["decision"], "pilot")

    def test_out_of_range_budget_is_rejected(self):
        for value in (10**500, 1e-10, True):
            data = self.load("ready.json")
            data["gate"]["max_cost"] = value
            with self.assertRaises(ValueError):
                mod.check(data)

    def test_interest_does_not_enter_denominator(self):
        data = self.load("ready.json")
        data["observations"][0]["interest"] = "low"
        result = mod.check(data)
        self.assertEqual(result["metrics"]["decided"], 3)
        self.assertEqual(result["metrics"]["used"], 3)

    def test_malformed_input_exits_nonzero(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json") as f:
            f.write('{"idea":"x"}')
            f.flush()
            proc = subprocess.run(
                [sys.executable, str(SCRIPT), f.name], capture_output=True, text=True
            )
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(proc.stdout, "")

    def test_nonfinite_or_overflow_cost_is_rejected(self):
        data = self.load("ready.json")
        data["observations"][0]["cost"] = float("inf")
        with self.assertRaises(ValueError):
            mod.check(data)
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json") as f:
            f.write(
                '{"idea":"x","gate":{"min_samples":1,"min_success_rate":0,"max_cost":1e309,"max_unclear":1},"observations":[{"id":1,"person":"p","interest":"high","behavior":"used","cost":0,"evidence":["x"]}]}'
            )
            f.flush()
            proc = subprocess.run(
                [sys.executable, str(SCRIPT), f.name], capture_output=True, text=True
            )
        self.assertEqual(proc.returncode, 2)

    def test_result_has_traceable_calculation(self):
        result = mod.check(self.load("ready.json"))
        for key in (
            "people",
            "decided",
            "used",
            "not_used",
            "unclear",
            "success_rate",
            "cost",
        ):
            self.assertIn(key, result["metrics"])
        self.assertEqual(result["evidence"], [1, 2, 3, 4])

    def test_output_is_strict_json(self):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), str(EX / "demo.json")],
            capture_output=True,
            text=True,
            check=True,
        )
        output = json.loads(proc.stdout)
        self.assertEqual(output["decision"], "stop")
        self.assertNotIn("opened summary", proc.stdout)


if __name__ == "__main__":
    unittest.main()
