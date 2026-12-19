import importlib.util
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).parents[1] / "skills/restore-drill"
spec = importlib.util.spec_from_file_location(
    "restore_check", ROOT / "scripts/check.py"
)
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)


class RestoreTests(unittest.TestCase):
    def load(self, name):
        return check.check(ROOT / "examples" / name)

    def test_manifest_green_but_dependency_missing_is_repair(self):
        result = self.load("demo.json")
        self.assertEqual(result["decision"], "repair")
        self.assertEqual(result["manifest"]["missing"], [])
        self.assertEqual(
            result["dependencies"]["missing"], ["export:project/assets/cover.txt"]
        )
        self.assertEqual(result["entrypoints"]["missing"], ["project/assets/cover.txt"])
        self.assertEqual(result["runnable"], [])

    def test_ready_has_declared_runnable_entrypoint(self):
        result = self.load("ready.json")
        self.assertEqual(result["decision"], "ready")
        self.assertEqual(result["runnable"], ["export"])
        self.assertEqual(result["manifest"]["restored"], 3)

    def test_portable_names_keep_forward_slashes_and_internal_spaces(self):
        for value in ("项目/导出 2.json", "résumé/notes.md", "資料/チェック.txt"):
            self.assertEqual(str(check.relpath(value)), value)

    def test_invalid_components_do_not_become_valid_with_unicode(self):
        for value in (
            "目录/../项目",
            "文档/COM1.txt",
            "项目/con .json",
            "资料/文件.",
            "a\\u0085b",
            "文件/ 说明",
            "项目/文件\\\\其他",
            "a\\ud800b",
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                check.relpath(value)

    def test_unicode_relative_paths_are_supported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workspace = root / "工作区/项目"
            workspace.mkdir(parents=True)
            payload = workspace / "导出.json"
            payload.write_text('{"ok":true}\n', encoding="utf-8")
            inventory = {
                "files": [
                    {
                        "path": "项目/导出.json",
                        "sha256": check.digest(payload),
                        "size": payload.stat().st_size,
                    }
                ],
                "dependencies": [{"name": "导出", "requires": ["项目/导出.json"]}],
                "versions": [{"path": "项目/导出.json", "version": "1.0.0"}],
            }
            (root / "清单.json").write_text(
                json.dumps(inventory, ensure_ascii=False), encoding="utf-8"
            )
            spec_path = root / "检查.json"
            spec_path.write_text(
                json.dumps(
                    {
                        "workspace": "工作区",
                        "manifest": "清单.json",
                        "entrypoints": [
                            {
                                "name": "导出",
                                "path": "项目/导出.json",
                                "requires": ["项目/导出.json"],
                            }
                        ],
                        "rebuildable": [],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            result = check.check(spec_path)
            self.assertEqual(result["decision"], "ready")
            self.assertEqual(result["runnable"], ["导出"])

    def test_version_conflict_is_blocked(self):
        result = self.load("other.json")
        self.assertEqual(result["decision"], "blocked")
        self.assertEqual(result["conflicts"], ["project/export.json"])

    def test_hash_mismatch_is_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            spec_path = Path(tmp) / "case.json"
            root = Path(tmp) / "workspace/project"
            root.mkdir(parents=True)
            (root / "x.txt").write_text("new", encoding="utf-8")
            (Path(tmp) / "inventory.json").write_text(
                json.dumps(
                    {
                        "files": [
                            {"path": "project/x.txt", "sha256": "0" * 64, "size": 3}
                        ],
                        "dependencies": [],
                        "versions": [],
                    }
                ),
                encoding="utf-8",
            )
            spec_path.write_text(
                json.dumps(
                    {
                        "workspace": "workspace",
                        "manifest": "inventory.json",
                        "entrypoints": [{"name": "x", "path": "x.txt", "requires": []}],
                        "rebuildable": [],
                    }
                ),
                encoding="utf-8",
            )
            self.assertEqual(check.check(spec_path)["decision"], "blocked")

    def test_entrypoint_requires_are_checked_without_manifest_dependency(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workspace = root / "workspace/project"
            workspace.mkdir(parents=True)
            (workspace / "export.json").write_text("{}", encoding="utf-8")
            (root / "inventory.json").write_text(
                json.dumps(
                    {
                        "files": [
                            {
                                "path": "project/export.json",
                                "sha256": check.digest(workspace / "export.json"),
                                "size": 2,
                            }
                        ],
                        "dependencies": [],
                        "versions": [],
                    }
                ),
                encoding="utf-8",
            )
            p = root / "case.json"
            p.write_text(
                json.dumps(
                    {
                        "workspace": "workspace",
                        "manifest": "inventory.json",
                        "entrypoints": [
                            {
                                "name": "export",
                                "path": "project/export.json",
                                "requires": ["project/assets/not-there.txt"],
                            }
                        ],
                        "rebuildable": [],
                    }
                ),
                encoding="utf-8",
            )
            result = check.check(p)
            self.assertEqual(result["decision"], "repair")
            self.assertEqual(result["dependencies"]["missing"], [])
            self.assertEqual(
                result["entrypoints"]["missing"], ["project/assets/not-there.txt"]
            )
            self.assertEqual(result["runnable"], [])

    def test_read_only_export_fails_demo_and_succeeds_ready(self):
        for name, expected in (("demo.json", "repair"), ("ready.json", "ready")):
            spec_path = ROOT / "examples" / name
            result = check.check(spec_path)
            self.assertEqual(result["decision"], expected)
            spec_data = check.load_json(spec_path)
            workspace = spec_path.parent / spec_data["workspace"]
            config = check.load_json(workspace / "project/config.json")
            export_bytes = (workspace / config["entry"]).read_bytes()
            if expected == "repair":
                with self.assertRaises(FileNotFoundError):
                    (workspace / config["asset"]).read_bytes()
                self.assertIn(config["asset"], result["entrypoints"]["missing"])
                continue
            asset_bytes = (workspace / config["asset"]).read_bytes()
            output = io.BytesIO()
            with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
                archive.writestr(config["entry"], export_bytes)
                archive.writestr(config["asset"], asset_bytes)
            with zipfile.ZipFile(io.BytesIO(output.getvalue())) as archive:
                self.assertEqual(
                    set(archive.namelist()),
                    {"project/export.json", "project/assets/cover.txt"},
                )
                self.assertEqual(archive.read(config["entry"]), export_bytes)
                self.assertEqual(archive.read(config["asset"]), asset_bytes)

    def test_duplicate_entry_names_and_blank_version_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workspace = root / "workspace/project"
            workspace.mkdir(parents=True)
            (workspace / "export.json").write_text("{}", encoding="utf-8")
            digest = check.digest(workspace / "export.json")
            (root / "inventory.json").write_text(
                json.dumps(
                    {
                        "files": [
                            {"path": "project/export.json", "sha256": digest, "size": 2}
                        ],
                        "dependencies": [],
                        "versions": [{"path": "project/export.json", "version": " "}],
                    }
                ),
                encoding="utf-8",
            )
            p = root / "case.json"
            base = {
                "workspace": "workspace",
                "manifest": "inventory.json",
                "entrypoints": [
                    {"name": "export", "path": "project/export.json", "requires": []},
                    {"name": "export", "path": "project/export.json", "requires": []},
                ],
                "rebuildable": [],
            }
            p.write_text(json.dumps(base), encoding="utf-8")
            with self.assertRaises(ValueError):
                check.check(p)
            base["entrypoints"] = [
                {"name": "export", "path": "project/export.json", "requires": []}
            ]
            p.write_text(json.dumps(base), encoding="utf-8")
            with self.assertRaises(ValueError):
                check.check(p)

    def test_rebuildable_is_reported_without_being_runnable(self):
        result = self.load("demo.json")
        self.assertEqual(result["rebuildable"], ["project/assets/cover.txt"])
        self.assertNotIn("project/assets/cover.txt", result["runnable"])

    def test_absolute_path_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "bad.json"
            p.write_text(
                json.dumps(
                    {
                        "workspace": "/tmp",
                        "manifest": "inventory.json",
                        "entrypoints": [{"name": "x", "path": "x.txt", "requires": []}],
                        "rebuildable": [],
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                check.check(p)

    def test_parent_path_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "bad.json"
            p.write_text(
                json.dumps(
                    {
                        "workspace": "workspace",
                        "manifest": "../inventory.json",
                        "entrypoints": [{"name": "x", "path": "x.txt", "requires": []}],
                        "rebuildable": [],
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                check.check(p)

    def test_dot_and_repeated_separator_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "workspace").mkdir()
            (root / "inventory.json").write_text(
                json.dumps({"files": [], "dependencies": [], "versions": []}),
                encoding="utf-8",
            )
            for bad in (".", "project//export.json", "project/./export.json"):
                p = root / "bad.json"
                p.write_text(
                    json.dumps(
                        {
                            "workspace": "workspace",
                            "manifest": bad,
                            "entrypoints": [
                                {"name": "x", "path": "x.txt", "requires": []}
                            ],
                            "rebuildable": [],
                        }
                    ),
                    encoding="utf-8",
                )
                with self.assertRaises(ValueError):
                    check.check(p)

    def test_intermediate_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "outside").mkdir()
            (root / "link").symlink_to(root / "outside", target_is_directory=True)
            p = root / "bad.json"
            p.write_text(
                json.dumps(
                    {
                        "workspace": "link/workspace",
                        "manifest": "inventory.json",
                        "entrypoints": [{"name": "x", "path": "x.txt", "requires": []}],
                        "rebuildable": [],
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                check.check(p)

    def test_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "workspace").mkdir()
            (root / "outside").mkdir()
            (root / "workspace" / "link").symlink_to(
                root / "outside", target_is_directory=True
            )
            (root / "inventory.json").write_text(
                json.dumps({"files": [], "dependencies": [], "versions": []}),
                encoding="utf-8",
            )
            p = root / "bad.json"
            p.write_text(
                json.dumps(
                    {
                        "workspace": "workspace",
                        "manifest": "inventory.json",
                        "entrypoints": [
                            {"name": "x", "path": "link/a", "requires": []}
                        ],
                        "rebuildable": [],
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                check.check(p)

    def test_duplicate_file_rows_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "workspace").mkdir()
            (root / "inventory.json").write_text(
                json.dumps(
                    {
                        "files": [
                            {"path": "x", "sha256": "0" * 64, "size": 0},
                            {"path": "x", "sha256": "0" * 64, "size": 0},
                        ],
                        "dependencies": [],
                        "versions": [],
                    }
                ),
                encoding="utf-8",
            )
            p = root / "case.json"
            p.write_text(
                json.dumps(
                    {
                        "workspace": "workspace",
                        "manifest": "inventory.json",
                        "entrypoints": [{"name": "x", "path": "x.txt", "requires": []}],
                        "rebuildable": [],
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                check.check(p)

    def test_bool_size_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "workspace").mkdir()
            (root / "inventory.json").write_text(
                json.dumps(
                    {
                        "files": [{"path": "x", "sha256": "0" * 64, "size": True}],
                        "dependencies": [],
                        "versions": [],
                    }
                ),
                encoding="utf-8",
            )
            p = root / "case.json"
            p.write_text(
                json.dumps(
                    {
                        "workspace": "workspace",
                        "manifest": "inventory.json",
                        "entrypoints": [{"name": "x", "path": "x.txt", "requires": []}],
                        "rebuildable": [],
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                check.check(p)

    def test_no_execution_or_private_echo(self):
        result = self.load("demo.json")
        text = json.dumps(result)
        self.assertNotIn(str(ROOT), text)
        self.assertNotIn("workspace", text)

    def test_nonempty_manifest_count(self):
        result = self.load("ready.json")
        self.assertGreater(result["manifest"]["checked"], 0)

    def test_empty_manifest_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "workspace").mkdir()
            (root / "inventory.json").write_text(
                json.dumps({"files": [], "dependencies": [], "versions": []}),
                encoding="utf-8",
            )
            p = root / "case.json"
            p.write_text(
                json.dumps(
                    {
                        "workspace": "workspace",
                        "manifest": "inventory.json",
                        "entrypoints": [{"name": "x", "path": "x.txt", "requires": []}],
                        "rebuildable": [],
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                check.check(p)


if __name__ == "__main__":
    unittest.main()
