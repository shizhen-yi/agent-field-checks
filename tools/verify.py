"""Audit the standalone packages and replay every worked example offline."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def files(root):
    return {
        p.relative_to(root).as_posix(): p.read_bytes()
        for p in root.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts and p.name != ".DS_Store"
    }


def run(folder, kind):
    result = subprocess.run(
        [
            sys.executable,
            "-I",
            "-B",
            str(folder / "scripts" / "check.py"),
            str(folder / "examples" / (kind + ".json")),
        ],
        capture_output=True,
        timeout=20,
        env=dict(os.environ, PYTHONUTF8="1"),
    )
    if result.returncode or result.stderr:
        raise ValueError(f"Example failed: {folder.name} / {kind}")
    return json.loads(result.stdout)


def verify():
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    expected = json.loads((ROOT / "docs" / "results.json").read_bytes())
    checks = dict(
        line.split("  ")[::-1]
        for line in (ROOT / "packages" / "SHA256SUMS.txt").read_text().splitlines()
    )
    assert {p.name for p in (ROOT / "skills").iterdir() if p.is_dir()} == set(expected)
    assert (
        {s + ".zip" for s in expected}
        == set(checks)
        == {z.name for z in (ROOT / "packages").glob("*.zip")}
    )
    for name, answers in expected.items():
        folder = ROOT / "skills" / name
        source = files(folder)
        assert not any(p.is_symlink() for p in folder.rglob("*"))
        assert {
            "SKILL.md",
            "scripts/check.py",
            "format.md",
            "LICENSE.txt",
            "agents/openai.yaml",
        } <= set(source)
        path = ROOT / "packages" / (name + ".zip")
        assert hashlib.sha256(path.read_bytes()).hexdigest() == checks[path.name]
        assert set(answers) == {"demo", "ready", "other"}
        assert len({v["decision"] for v in answers.values()}) == 3
        with tempfile.TemporaryDirectory() as temp:
            copy = Path(temp) / name
            with zipfile.ZipFile(path) as z:
                assert z.testzip() is None and len(set(z.namelist())) == len(
                    z.namelist()
                )
                assert set(z.namelist()) == set(source) | {"manifest.json"}
                for key, value in source.items():
                    assert z.read(key) == value
                z.extractall(copy)
            before = files(copy)
            for kind, answer in answers.items():
                for location in (folder, copy):
                    assert run(location, kind) == answer, (name, kind)
            assert source == files(folder) and before == files(copy)
        print(f"{name}: source and ZIP match, 3 examples reproduced")


if __name__ == "__main__":
    verify()
