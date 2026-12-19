import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).parents[1] / "skills/restore-drill"
CHECKER = ROOT / "scripts/check.py"
spec = importlib.util.spec_from_file_location("restore_explain", CHECKER)
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)


class RestoreExplainTests(unittest.TestCase):
    def cli(self, path, explain=False):
        args = [sys.executable, str(CHECKER)]
        if explain:
            args.append("--explain")
        args.append(str(path))
        return subprocess.run(
            args, text=True, capture_output=True, check=False, timeout=12
        )

    def make_case(self, manifest, spec=None):
        tmp = tempfile.TemporaryDirectory()
        root = Path(tmp.name)
        workspace = root / "workspace/project"
        workspace.mkdir(parents=True)
        payload = workspace / "export.json"
        payload.write_text("{}", encoding="utf-8")
        if spec is None:
            spec = {
                "workspace": "workspace",
                "manifest": "inventory.json",
                "entrypoints": [
                    {"name": "export", "path": "project/export.json", "requires": []}
                ],
                "rebuildable": [],
            }
        (root / "case.json").write_text(json.dumps(spec), encoding="utf-8")
        (root / "inventory.json").write_text(manifest, encoding="utf-8") if isinstance(
            manifest, str
        ) else (root / "inventory.json").write_text(
            json.dumps(manifest), encoding="utf-8"
        )
        return tmp, root / "case.json"

    def valid_manifest(self):
        data = b"{}"
        return {
            "files": [
                {
                    "path": "project/export.json",
                    "sha256": hashlib.sha256(data).hexdigest(),
                    "size": 2,
                }
            ],
            "dependencies": [],
            "versions": [],
        }

    def test_explain_ready_adds_only_safe_guidance(self):
        result = self.cli(ROOT / "examples/ready.json", explain=True)
        self.assertEqual(result.returncode, 0)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["decision"], "ready")
        self.assertEqual(
            payload["explain"],
            [
                {
                    "status": "ok",
                    "message": "declared files and entrypoint checks passed",
                }
            ],
        )
        self.assertEqual(result.stderr, "")

    def test_explain_repair_names_fields_without_echoing_paths(self):
        result = self.cli(ROOT / "examples/demo.json", explain=True)
        self.assertEqual(result.returncode, 0)
        payload = json.loads(result.stdout)
        fields = {item["field"] for item in payload["explain"]}
        self.assertEqual(fields, {"manifest.dependencies", "input.entrypoints"})
        self.assertTrue(
            all("cover.txt" not in json.dumps(item) for item in payload["explain"])
        )

    def test_explain_missing_field_is_structured_and_default_stays_generic(self):
        tmp, path = self.make_case(
            {
                "files": [{"path": "project/export.json", "size": 2}],
                "dependencies": [],
                "versions": [],
            }
        )
        with tmp:
            explained = self.cli(path, explain=True)
            self.assertEqual(explained.returncode, 2)
            error = json.loads(explained.stderr)
            self.assertEqual(error["field"], "manifest.files[0].sha256")
            self.assertEqual(error["problem"], "is missing")
            self.assertNotIn("traceback", explained.stderr.lower())
            plain = self.cli(path)
            self.assertEqual(plain.returncode, 2)
            self.assertEqual(plain.stderr.strip(), "invalid restore receipt")

    def test_explain_empty_and_wrong_type_are_actionable(self):
        for manifest, field, problem in (
            (
                {"files": [], "dependencies": [], "versions": []},
                "manifest.files",
                "must not be empty",
            ),
            (
                {"files": {}, "dependencies": [], "versions": []},
                "manifest.files",
                "must be an array",
            ),
        ):
            tmp, path = self.make_case(manifest)
            with tmp:
                result = self.cli(path, explain=True)
                self.assertEqual(result.returncode, 2)
                error = json.loads(result.stderr)
                self.assertEqual(error["field"], field)
                self.assertEqual(error["problem"], problem)

    def test_explain_wrong_hash_type_does_not_leak_typeerror(self):
        manifest = self.valid_manifest()
        manifest["files"][0]["sha256"] = 123
        tmp, path = self.make_case(manifest)
        with tmp:
            result = self.cli(path, explain=True)
            self.assertEqual(result.returncode, 2)
            error = json.loads(result.stderr)
            self.assertEqual(error["field"], "manifest.files[0].sha256")
            self.assertEqual(error["problem"], "is not a SHA-256 digest")
            self.assertNotIn("TypeError", result.stderr)

    def test_explain_duplicate_key_and_path_error(self):
        tmp, path = self.make_case(
            '{"files":[],"files":[],"dependencies":[],"versions":[]}'
        )
        with tmp:
            result = self.cli(path, explain=True)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(
                json.loads(result.stderr)["problem"], "contains a duplicate key"
            )

        bad_spec = {
            "workspace": "workspace",
            "manifest": "../inventory.json",
            "entrypoints": [],
            "rebuildable": [],
        }
        tmp, path = self.make_case(self.valid_manifest(), bad_spec)
        with tmp:
            result = self.cli(path, explain=True)
            self.assertEqual(result.returncode, 2)
            error = json.loads(result.stderr)
            self.assertEqual(error["field"], "input.manifest")
            self.assertNotIn("../inventory.json", result.stderr)

    def test_explain_invalid_manifest_path_has_no_traceback(self):
        tmp, path = self.make_case(
            self.valid_manifest(),
            {
                "workspace": "workspace",
                "manifest": "missing.json",
                "entrypoints": [],
                "rebuildable": [],
            },
        )
        with tmp:
            result = self.cli(path, explain=True)
            self.assertEqual(result.returncode, 2)
            error = json.loads(result.stderr)
            self.assertEqual(error["field"], "input.manifest")
            self.assertEqual(error["problem"], "cannot be read")
            self.assertNotIn("Traceback", result.stderr)

    def test_distinct_file_row_diagnostics(self):
        for key, bad in (
            ("path", "../NEVER-PRINT"),
            ("sha256", False),
            ("size", True),
            ("size", -1),
        ):
            m = self.valid_manifest()
            m["files"].append(dict(m["files"][0], path="project/two.json"))
            m["files"][1][key] = bad
            tmp, path = self.make_case(m)
            with tmp:
                result = self.cli(path, True)
                self.assertEqual(result.returncode, 2)
                self.assertNotIn("NEVER-PRINT", result.stderr)
                self.assertEqual(
                    json.loads(result.stderr)["field"], "manifest.files[1]." + key
                )

    def test_missing_input_and_invalid_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "NEVER-PRINT.json"
            for data in (None, b"not JSON", b"\xff", b"[" * 2000):
                if data is not None:
                    path.write_bytes(data)
                result = self.cli(path, True)
                self.assertEqual(result.returncode, 2)
                self.assertNotIn("NEVER-PRINT", result.stderr)
                self.assertEqual(json.loads(result.stderr)["field"], "input")
                self.assertEqual(self.cli(path).stderr, "invalid restore receipt\n")

    def test_dangling_symlink_location_is_actionable(self):
        tmp, path = self.make_case(self.valid_manifest())
        with tmp:
            link = path.parent / "workspace" / "project" / "export.json"
            link.unlink()
            try:
                link.symlink_to("NEVER-PRINT")
            except OSError:
                self.skipTest("cannot create symlinks on this host")
            result = self.cli(path, True)
            self.assertEqual(result.returncode, 2)
            self.assertNotIn("NEVER-PRINT", result.stderr)
            self.assertEqual(
                json.loads(result.stderr)["field"], "manifest.files[0].path"
            )

    def test_standard_receipt_keeps_its_shape(self):
        for name in ("demo", "ready", "other"):
            path = ROOT / "examples" / (name + ".json")
            standard = json.loads(self.cli(path).stdout)
            enhanced = json.loads(self.cli(path, True).stdout)
            self.assertTrue(enhanced.pop("explain"))
            self.assertEqual(standard, enhanced)


if __name__ == "__main__":
    unittest.main()
